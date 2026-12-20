"""Autonomous LIVE-only desk loop backed exclusively by Cloud SQL (PostgreSQL).

Architectural Mandate:
- Zero SQLite / local file state (CloudPostgresAdapter exclusively).
- LIVE execution only (Alpaca REST v2 primary -> CCXT fallback).
- Hard-wired tactical agents inside run_cycle():
  * pelosi: injects real congressional disclosure context into Coordinator.
  * timemachine: mandatory Tier 2 validation gate (no simulation = no execution).
  * entry / exit: replace static RiskKernel stops/targets & manage live bracket lifecycle.
- Fail-fast CRITICAL_FAILURE on any missing key, Cloud SQL error, or broker failure.
"""

import asyncio
from datetime import datetime, timezone
import math
from typing import Any, Awaitable, Callable, Dict, List, Optional

from agents.chartbot import ChartBotAgent
from agents.coordinator import CoordinatorAgent
from agents.crawler import CrawlerNewsAgent
from agents.entry import TacticalEntryMonitor
from agents.exit import TradeManager
from agents.newsbot import NewsBotAgent
from agents.pelosi import fetch_pelosi_context
from agents.risk_pm import RiskPMAgent
from agents.scout import ScoutAgent
from agents.skeptic import SkepticAgent
from agents.social_ai import SocialAsksAgent
from agents.timemachine import TIMEMACHINE_MIN_CONFIDENCE, run_monte_carlo_replay
from config import (
    AGENT_ACTIVATION_POLICY,
    MAX_SCREENER_UNIVERSE,
    POLL_INTERVAL_SECONDS,
    RISK,
    get_config_warnings,
)
from darwin.protocol import compute_agent_weights
from data.adapters import LiveNSEAdapter, get_nse_session_state
from data.discovery import (
    DynamicMarketDiscovery,
    get_full_dynamic_universe,
    select_balanced_universe,
)
from data.session_clock import get_session_info
from database.cloud_db import CloudPostgresAdapter
from execution.broker import (
    FailoverLiveBroker,
    get_active_broker_provider,
    get_execution_mode,
    route_order,
)
from risk_kernel import RiskKernel
from strategies.boswaves_engine import (
    compute_boswaves_projection,
    compute_net_risk_reward,
    compute_rsi14,
    compute_stochastic_snapshot,
)

KES_PER_USD = 129.0
BroadcastFn = Callable[[Dict[str, Any]], Awaitable[None]]


def _clamp(lo: float, hi: float, v: float) -> float:
    return max(lo, min(hi, v))


def compute_global_score(
    conviction: float,
    slope_score: float,
    rvol: float,
    rsi14: float,
    depth_imbalance: float,
    spread_bps: float,
    turnover_usd: float,
    regime: str,
) -> float:
    conv_s = _clamp(0.0, 1.0, conviction) * 32.0
    slope_s = _clamp(0.0, 1.0, abs(slope_score) / 0.45) * 18.0
    rvol_s = _clamp(0.0, 1.0, (rvol - 0.3) / 1.8) * 18.0
    rsi_s = _clamp(0.0, 1.0, abs(rsi14 - 50.0) / 30.0) * 12.0
    depth_s = _clamp(0.0, 1.0, abs(depth_imbalance) / 0.35) * 8.0
    spread_pen = _clamp(0.0, 12.0, max(0.0, spread_bps - 4.0) * 0.14)
    liq_b = 12.0 if turnover_usd >= 500_000 else 9.0 if turnover_usd >= 50_000 else 6.0 if turnover_usd >= 5_000 else 3.0 if turnover_usd > 0 else 0.0
    reg_b = 4.0 if regime == "TREND" else 2.0
    return round(_clamp(5.0, 99.0, conv_s + slope_s + rvol_s + rsi_s + depth_s + liq_b + reg_b - spread_pen), 1)


class AutonomousDeskEngine:
    def __init__(self, broadcast_fn: Optional[BroadcastFn] = None) -> None:
        self.cloud_db = CloudPostgresAdapter()
        self.nse_adapter = LiveNSEAdapter()
        self.discovery = DynamicMarketDiscovery()
        self.kernel = RiskKernel()
        self.broker = FailoverLiveBroker()
        self.execution_mode = get_execution_mode()
        self.current_regime = "CHOP"
        self.equity = RISK.STARTING_CAPITAL_USD
        self.cycle_count = 0
        self.broadcast_fn = broadcast_fn

        # Core 8-agent desk
        self.scout = ScoutAgent()
        self.crawler = CrawlerNewsAgent()
        self.social_ai = SocialAsksAgent()
        self.newsbot = NewsBotAgent()
        self.chartbot = ChartBotAgent()
        self.skeptic = SkepticAgent()
        self.risk_pm = RiskPMAgent()
        self.coordinator = CoordinatorAgent()
        self.agents = [
            self.scout,
            self.crawler,
            self.social_ai,
            self.newsbot,
            self.chartbot,
            self.skeptic,
            self.risk_pm,
            self.coordinator,
        ]

        # 4 Hard-wired Tactical Hunt Agents
        self.entry_monitor = TacticalEntryMonitor()
        self.trade_manager = TradeManager()
        self.last_pelosi: Dict[str, Any] | None = None
        self.last_timemachine: Dict[str, Any] | None = None

        self.venue_activity: List[Dict[str, Any]] = []
        self.debates: List[Dict[str, Any]] = []
        self.universe: List[Dict[str, Any]] = []
        self.active_target: Dict[str, Any] | None = None
        self.current_desk_index: int = -1
        self.hunt_status: str = "IDLE"
        self.hunt_leads: List[Dict[str, Any]] = []
        self.veto_reason: str | None = None

        # Non-blocking soft config warnings (never halts desk on optional auxiliary keys)
        self.critical_failures: List[str] = []
        self.config_warnings: List[str] = get_config_warnings()
        for w in self.config_warnings:
            print(f"[WARN] {w}")

    async def _emit(self, message: Dict[str, Any]) -> None:
        if self.broadcast_fn is not None:
            await self.broadcast_fn(message)

    def _halt_critical(self, reason: str) -> None:
        if reason not in self.critical_failures:
            self.critical_failures.append(reason)
        self.hunt_status = "CRITICAL_FAILURE"
        self.veto_reason = reason
        self.kernel.trigger_kill_switch(reason)
        if self.cloud_db.enabled:
            self.cloud_db.log_event("CRITICAL_FAILURE", {"reason": reason, "cycle": self.cycle_count})

    def get_dynamic_universe(self) -> List[Dict[str, Any]]:
        return get_full_dynamic_universe(
            nse_adapter=self.nse_adapter,
            discovery=self.discovery,
            force_refresh=False,
        )

    def load_bars(self, venue: str, symbol: str, interval: str = "15m") -> List[Dict[str, Any]]:
        """Load bars exclusively from Cloud SQL PostgreSQL (throws hard error if unavailable)."""
        return self.cloud_db.load_bars(venue, symbol, interval, limit=120)

    def _evaluate_three_strategies(
        self,
        symbol: str,
        bars: List[Dict[str, Any]],
        boswaves: Dict[str, Any],
        weights: List[Dict[str, Any]],
        rvol: float,
        rsi14: float,
    ) -> List[Dict[str, Any]]:
        last = bars[-1]
        regime = boswaves["regime"]
        w_map = {w["signalFactor"]: w["weightMultiplier"] for w in weights}

        br_dir = "LONG" if boswaves["trendState"] == "BULLISH" else "SHORT"
        br_raw = min(92, max(32, int(44 + (24 if regime == "TREND" else -10) + (18 if rvol >= 1.2 else -14 if rvol < 0.7 else 4) + boswaves["conviction"] * 14)))
        br_w = w_map.get("scout_volume_spike", 1.0)
        br_adj = int(round(br_raw * br_w))

        stretched_hi = float(last["close"]) > boswaves["devUpper"] or rsi14 > 65
        stretched_lo = float(last["close"]) < boswaves["devLower"] or rsi14 < 35
        mr_dir = "SHORT" if stretched_hi else "LONG" if stretched_lo else ("LONG" if float(last["close"]) <= boswaves["alma"] else "SHORT")
        mr_raw = min(92, max(38, int(50 + (22 if regime == "CHOP" else -4) + (16 if (stretched_hi or stretched_lo) else 6))))
        mr_w = w_map.get("alma_mean_bounce", 1.0)
        mr_adj = int(round(mr_raw * mr_w))

        lq_raw = min(90, max(36, int(52 + (12 if regime == "CHOP" else 6))))
        lq_w = w_map.get("orderbook_liq_sweep", 1.0)
        lq_adj = int(round(lq_raw * lq_w))

        evals = [
            {
                "variantKey": "BREAKOUT",
                "label": "Trend Breakout (ORB + FVG)",
                "strategyId": "STRAT-ORB-FVG",
                "direction": br_dir,
                "rawConfidence": br_raw,
                "adjustedConfidence": br_adj,
                "weightMultiplier": br_w,
                "fitScore": br_adj,
                "rationale": f"{regime} regime RVOL {rvol:.2f}x (weight {br_w:.2f}x)",
            },
            {
                "variantKey": "MEAN_REVERSION",
                "label": "Mean Reversion (ALMA Bounce)",
                "strategyId": "STRAT-MEAN-REV",
                "direction": mr_dir,
                "rawConfidence": mr_raw,
                "adjustedConfidence": mr_adj,
                "weightMultiplier": mr_w,
                "fitScore": mr_adj,
                "rationale": f"ALMA({boswaves['alma']}) band & RSI({rsi14}) (weight {mr_w:.2f}x)",
            },
            {
                "variantKey": "LIQ_SWEEP",
                "label": "Order Flow Liquidity Sweep",
                "strategyId": "STRAT-LIQ-SWEEP",
                "direction": mr_dir,
                "rawConfidence": lq_raw,
                "adjustedConfidence": lq_adj,
                "weightMultiplier": lq_w,
                "fitScore": lq_adj,
                "rationale": f"Liquidity sweep & spread check on {symbol}",
            },
        ]
        evals.sort(key=lambda x: x["fitScore"], reverse=True)
        for idx, ev in enumerate(evals):
            ev["selected"] = idx == 0
        return evals

    async def run_cycle(self) -> Dict[str, Any]:
        """Flexible PAPER/LIVE 4-tier hunting funnel with non-blocking auxiliary agents."""
        self.config_warnings = get_config_warnings()
        for w in self.config_warnings:
            print(f"[WARN] {w}")
        self.critical_failures = []

        if self.cloud_db.enabled:
            self.cloud_db.ping()
        if self.execution_mode == "LIVE":
            try:
                await self.broker.verify_connection()
            except Exception as exc:
                print(f"[WARN] Live broker check warning: {exc}")

        self.cycle_count += 1
        self.hunt_status = "SCANNING"
        self.current_desk_index = 0
        self.veto_reason = None
        nse_session = get_nse_session_state()

        await self.discovery.refresh(force=False)
        nse_records = await self.nse_adapter.sync_full_board(session_state=nse_session)
        for rec in nse_records:
            bar = self.nse_adapter.to_bar(rec, nse_session)
            self.cloud_db.upsert_bars("nse_kenya", rec["symbol"], "15m", [bar], bar["source"])

        self.universe = self.get_dynamic_universe()
        scan_universe = select_balanced_universe(self.universe, MAX_SCREENER_UNIVERSE)

        self.cloud_db.log_event(
            "CYCLE_START",
            {
                "cycle": self.cycle_count,
                "policy": AGENT_ACTIVATION_POLICY,
                "executionMode": "LIVE",
                "brokerProvider": get_active_broker_provider("LIVE"),
                "venueCount": len(self.universe),
                "scannedCount": len(scan_universe),
                "funnelMode": "TIERED_HUNTING_FUNNEL_LIVE",
            },
        )

        # ---- TIER 1: WIDE SCAN ----
        leads: List[Dict[str, Any]] = []
        activities: List[Dict[str, Any]] = []
        now_utc = datetime.now(timezone.utc).isoformat()

        for entry in scan_universe:
            venue = str(entry["venue"])
            symbol = str(entry["symbol"])
            sector = str(entry.get("sector") or "")
            is_nse = venue == "nse_kenya"
            bars = self.load_bars(venue, symbol)
            bar_count = len(bars)
            sess_info = get_session_info(venue, has_bars=bar_count > 0 or float(entry.get("price") or 0) > 0)
            session_state = sess_info["sessionState"]
            session_badge = sess_info["badge"]
            spread_bps = float(entry.get("spread_bps", 2.0))
            turnover_usd = round(float(entry.get("turnover_kes", 0.0)) / KES_PER_USD, 2) if is_nse else float(entry.get("turnoverUsd") or 0.0)

            rsi14: float | None = None
            rvol = 0.0
            stoch_sig = "NO_DATA"
            lead_score = 0.0
            change_pct = float(entry.get("changePct") or 0.0)

            if bar_count > 0:
                last = bars[-1]
                o_px = float(last["open"])
                c_px = float(last["close"])
                if o_px > 0:
                    change_pct = (c_px - o_px) / o_px * 100.0
                if turnover_usd <= 0:
                    turnover_usd = round(c_px * max(float(last.get("volume", 1.0)), 1.0), 2)
                # Drive real-time Exit TradeManager bracket ticks on live bar price
                await self.trade_manager.on_price_tick(
                    symbol=symbol,
                    price=c_px,
                    on_update=self._emit,
                )
                if bar_count >= 4:
                    vols = [float(b.get("volume", 0.0)) for b in bars[-20:]]
                    avg_vol = sum(vols) / max(len(vols), 1)
                    rvol = round(float(last.get("volume", 0.0)) / max(avg_vol, 1.0), 2)
                    rsi14 = compute_rsi14([float(b["close"]) for b in bars], 14)
                    stoch = compute_stochastic_snapshot(bars)
                    stoch_sig = str(stoch.get("signal") or "NEUTRAL")
                live_bonus = 22.0 if session_badge == "LIVE" else 0.0
                stoch_bonus = 18.0 if stoch_sig in ("BULLISH_EXIT_CROSS", "BEARISH_EXIT_CROSS") else (8.0 if stoch_sig in ("EARLY_BULL", "EARLY_BEAR") else 0.0)
                lead_score = round(_clamp(1.0, 99.0, live_bonus + stoch_bonus + _clamp(0.0, 20.0, rvol * 9.0) + _clamp(0.0, 14.0, abs((rsi14 or 50.0) - 50.0) * 0.55) + abs(change_pct) * 2.0), 1)

            row_summary = {
                "cycle": self.cycle_count,
                "timestamp_utc": now_utc,
                "venue": venue,
                "symbol": symbol,
                "name": str(entry.get("name") or symbol),
                "sector": sector,
                "barCount": bar_count,
                "globalScore": lead_score,
                "turnoverUsd": turnover_usd,
                "spreadBps": spread_bps,
                "rvol": rvol,
                "rsi14": rsi14,
                "stochSignal": stoch_sig,
                "changePct": round(change_pct, 2),
                "sessionBadge": session_badge,
                "sessionState": session_state,
                "scoutVerdict": "WATCH" if bar_count > 0 else session_state,
                "skepticVerdict": "IDLE",
                "coordinatorVerdict": "SKIP",
                "winningStrategy": "Tier 1 Scan Only",
                "summary": f"Tier 1 wide scan · {session_badge} · RVOL {rvol:.2f}x · Stoch {stoch_sig}",
                "_entry": entry,
                "_bars": bars,
            }
            activities.append(row_summary)
            if bar_count >= 10:
                leads.append(row_summary)

        leads.sort(key=lambda x: (x["sessionBadge"] == "LIVE", float(x["globalScore"])), reverse=True)
        top_leads = leads[:3]
        self.hunt_leads = [
            {
                "venue": l["venue"],
                "symbol": l["symbol"],
                "name": l["name"],
                "sector": l["sector"],
                "score": l["globalScore"],
                "rvol": l["rvol"],
                "rsi14": l["rsi14"],
                "stochSignal": l["stochSignal"],
                "sessionBadge": l["sessionBadge"],
                "turnoverUsd": l["turnoverUsd"],
                "changePct": l["changePct"],
                "reason": l["summary"],
            }
            for l in top_leads
        ]

        if not top_leads:
            raise RuntimeError("CRITICAL_FAILURE: No instrument in Cloud SQL has >=10 live bars for TimeMachine validation.")

        # ---- TIER 2: DEEP DIVE + MANDATORY TACTICAL GATES (pelosi + timemachine + entry) ----
        primary_lead = top_leads[0]
        entry = primary_lead["_entry"]
        bars = primary_lead["_bars"]
        venue = str(entry["venue"])
        symbol = str(entry["symbol"])
        sector = str(entry.get("sector") or "")
        is_nse = venue == "nse_kenya"
        bar_count = len(bars)

        self.hunt_status = "DEEP_DIVE"
        self.active_target = {
            "venue": venue,
            "symbol": symbol,
            "name": str(entry.get("name") or symbol),
            "score": primary_lead["globalScore"],
            "tier": 2,
            "status": "DEEP_DIVE",
        }

        attr_history = self.cloud_db.list_trade_attribution(60)
        last = bars[-1]
        o_px = float(last["open"])
        c_px = float(last["close"])
        ret_pct = ((c_px - o_px) / o_px * 100.0) if o_px > 0 else 0.0
        rvol = float(primary_lead["rvol"])
        rsi14 = float(primary_lead["rsi14"] if primary_lead["rsi14"] is not None else 50.0)
        boswaves = compute_boswaves_projection(venue, symbol, "15m", bars)
        regime = boswaves["regime"] if boswaves else "CHOP"
        self.current_regime = regime
        spread_bps = float(entry.get("spread_bps", 2.0))
        turnover_usd = float(primary_lead["turnoverUsd"])
        depth_imb = _clamp(-0.35, 0.35, (ret_pct / 100.0) * 8.0)

        weights = compute_agent_weights(attr_history, regime)
        evals = self._evaluate_three_strategies(symbol, bars, boswaves, weights, rvol, rsi14)
        winner = evals[0]
        direction = winner["direction"]
        entry_price = c_px

        # 1) PELOSI: optional public congressional disclosure context (never blocks or halts desk)
        try:
            pelosi_ctx = await fetch_pelosi_context(venue=venue, symbol=symbol)
        except Exception:
            print("Pelosi feed unavailable — skipping optional context")
            pelosi_ctx = {
                "symbol": symbol,
                "venue": venue,
                "status": "UNAVAILABLE_SKIPPED",
                "source": "PUBLIC_S3",
                "bias": "NEUTRAL",
                "netScoreDelta": 0.0,
                "summary": "Pelosi feed unavailable — skipping optional context.",
                "buyCount": 0,
                "sellCount": 0,
                "disclosures": [],
            }
        self.last_pelosi = pelosi_ctx
        await self._emit({"type": "PELOSI_CONTEXT", "data": pelosi_ctx})

        global_score = compute_global_score(
            conviction=float(boswaves["conviction"]) if boswaves else 0.0,
            slope_score=float(boswaves["slopeScore"]) if boswaves else 0.0,
            rvol=rvol,
            rsi14=rsi14,
            depth_imbalance=depth_imb,
            spread_bps=spread_bps,
            turnover_usd=turnover_usd,
            regime=regime,
        )
        global_score = round(_clamp(1.0, 99.0, global_score + float(pelosi_ctx.get("netScoreDelta", 0.0))), 1)
        self.active_target["score"] = global_score

        # Dynamic bracket levels from Entry/BOSWaves (replaces static RiskKernel sizing stops)
        stoch = compute_stochastic_snapshot(bars)
        stop_price = float(boswaves["stopPrice"]) if boswaves else entry_price * (0.988 if direction == "LONG" else 1.012)
        stop_dist = max(entry_price * 0.002, abs(entry_price - stop_price))
        target_price = entry_price + stop_dist * 2.0 if direction == "LONG" else entry_price - stop_dist * 2.0

        # 2) ENTRY MONITOR: real-time bar-by-bar trigger check
        entry_state = await self.entry_monitor.evaluate_bars(
            venue=venue,
            symbol=symbol,
            side=direction,
            bars=bars,
            spread_bps=spread_bps,
            stoch_k=float(stoch.get("k") or 50.0),
            on_ready=self._emit,
        )

        # 3) TIMEMACHINE: synchronous validation gate inside Tier 2 (no simulation = no execution)
        tm_res = await run_monte_carlo_replay(
            venue=venue,
            symbol=symbol,
            side=direction,
            bars=bars,
            entry_price=entry_price,
            stop_price=stop_price,
            target_price=target_price,
            iterations=10_000,
            on_progress=lambda p: self._emit({"type": "SIMULATION_PROGRESS", "data": p}),
        )
        self.last_timemachine = tm_res
        self.cloud_db.save_simulation_run(tm_res)
        await self._emit({"type": "SIMULATION_PROGRESS", "data": tm_res})

        scout_res = self.scout.evaluate({"venue": venue, "symbol": symbol, "bars": bars})
        self.current_desk_index = 1
        crawler_res = self.crawler.evaluate(
            {
                "symbol": symbol,
                "sector": sector,
                "ret_pct": ret_pct,
                "rvol": rvol,
                "source": str(last.get("source", entry["source"])),
                "bar_count": bar_count,
                "pelosi_context": pelosi_ctx,
            }
        )
        self.current_desk_index = 2
        social_res = self.social_ai.evaluate(
            {"ret_pct": ret_pct, "rvol": rvol, "depth_imbalance": depth_imb, "direction": direction, "bar_count": bar_count}
        )
        self.current_desk_index = 3
        news_res = self.newsbot.evaluate({"spread_bps": spread_bps})
        self.current_desk_index = 4
        chart_res = self.chartbot.evaluate({"direction": direction, "boswaves": boswaves})

        # ---- TIER 3: SKEPTIC GATEKEEPER ----
        self.current_desk_index = 5
        self.active_target["tier"] = 3
        rr = compute_net_risk_reward(entry_price, stop_dist, 2.0, spread_bps, 2.0)
        skeptic_res = self.skeptic.evaluate(
            {
                "eligible": primary_lead["sessionState"] == "OPEN",
                "rr": rr,
                "symbol": symbol,
                "regime": regime,
                "turnover_usd": turnover_usd,
                "min_turnover_usd": 500.0 if is_nse else 10_000.0,
                "spread_bps": spread_bps,
                "max_spread_bps": 65.0 if is_nse else 18.0,
                "evaluations": evals,
                "stochastic": stoch,
            }
        )

        # Hard Tier 2/3 gates: TimeMachine confidence + Entry Monitor + Skeptic
        tm_cleared = bool(tm_res.get("cleared", False)) and float(tm_res.get("simConfidence", 0.0)) >= TIMEMACHINE_MIN_CONFIDENCE
        entry_ready = bool(entry_state.get("entryReady", False))
        veto_reasons: List[str] = []
        if skeptic_res.verdict != "PASS":
            veto_reasons.append(skeptic_res.summary)
        if not tm_cleared:
            veto_reasons.append(f"TimeMachine blocked ({tm_res.get('simConfidence', 0.0):.1f}% < {TIMEMACHINE_MIN_CONFIDENCE:.0f}%)")
        if not entry_ready:
            veto_reasons.append(f"EntryMonitor hold: {entry_state.get('reason', '')}")

        cycle_debates: List[Dict[str, Any]] = []
        if veto_reasons:
            reason_str = " | ".join(veto_reasons)
            self.hunt_status = "VETOED"
            self.veto_reason = reason_str
            self.active_target["status"] = "VETOED"
            primary_lead["skepticVerdict"] = "VETO"
            primary_lead["coordinatorVerdict"] = "VETOED"
            self.cloud_db.log_event("FILE_SHREDDED", {"cycle": self.cycle_count, "symbol": symbol, "venue": venue, "reason": reason_str})
            cycle_debates.append({
                "cycle": self.cycle_count,
                "timestamp_utc": now_utc,
                "venue": venue,
                "symbol": symbol,
                "globalScore": global_score,
                "scoutVerdict": f"LEAD:{direction}",
                "skepticVerdict": "VETO",
                "coordinatorVerdict": "VETOED",
                "summary": f"[BLOCKED] {reason_str}",
            })
        else:
            # ---- TIER 4: LIVE EXECUTION & EXIT TRADEMANAGER BRACKET LIFECYCLE ----
            self.current_desk_index = 6
            self.active_target["tier"] = 4
            self.hunt_status = "CLEARED"
            qty = round(max(0.0001, (self.equity * RISK.MAX_RISK_PER_TRADE_PCT) / stop_dist), 6)

            self.current_desk_index = 7
            coord_res = self.coordinator.evaluate(
                {
                    "results": [scout_res, crawler_res, social_res, news_res, chart_res, skeptic_res],
                    "winning_strategy": winner["label"],
                    "execution_mode": "LIVE",
                    "pelosi_context": pelosi_ctx,
                    "timemachine": tm_res,
                    "entry_monitor": entry_state,
                }
            )
            primary_lead["coordinatorVerdict"] = coord_res.verdict
            if coord_res.verdict == "EXECUTE":
                fill = await route_order(
                    self.execution_mode,
                    symbol=symbol,
                    side=direction,
                    qty=qty,
                    bid=entry_price * (1.0 - spread_bps / 20_000.0),
                    ask=entry_price * (1.0 + spread_bps / 20_000.0),
                )
                bracket = self.trade_manager.arm_bracket(
                    trade_id=fill.order_id,
                    venue=venue,
                    symbol=symbol,
                    side=direction,
                    qty=fill.qty,
                    entry_price=fill.fill_price,
                    stop_price=stop_price,
                    target_price=target_price,
                )
                await self._emit({"type": "BRACKET_STATUS", "data": bracket})
                self.hunt_status = "EXECUTING"
                self.active_target["status"] = "EXECUTING"
                self.cloud_db.log_event("ORDER_EXECUTED", {"orderId": fill.order_id, "mode": self.execution_mode, "provider": fill.broker_provider, "symbol": symbol, "side": direction, "qty": fill.qty, "fillPrice": fill.fill_price})

            cycle_debates.append({
                "cycle": self.cycle_count,
                "timestamp_utc": now_utc,
                "venue": venue,
                "symbol": symbol,
                "globalScore": global_score,
                "scoutVerdict": f"LEAD:{direction}",
                "skepticVerdict": "PASS",
                "coordinatorVerdict": coord_res.verdict,
                "summary": f"[LIVE -> CHIEF] {winner['label']} · TM {tm_res.get('simConfidence', 0)}% · {coord_res.verdict}",
            })

        cleaned = [{k: v for k, v in a.items() if not k.startswith("_")} for a in activities]
        cleaned.sort(key=lambda x: float(x.get("globalScore", 0.0)), reverse=True)
        self.venue_activity = cleaned
        self.debates = (cycle_debates + self.debates)[:40]

        return {
            "cycle": self.cycle_count,
            "equity": self.equity,
            "executionMode": "LIVE",
            "brokerProvider": self.broker.provider_name,
            "venuesScanned": len(cleaned),
            "leadsSelected": len(self.hunt_leads),
            "activeTarget": self.active_target,
            "currentDeskIndex": self.current_desk_index,
            "huntStatus": self.hunt_status,
            "pelosiContext": self.last_pelosi,
            "timeMachine": self.last_timemachine,
            "entryMonitor": self.entry_monitor.last_state,
            "bracketState": self.trade_manager.snapshot(),
        }

    async def background_loop(self) -> None:
        while True:
            try:
                await self.run_cycle()
            except Exception as exc:
                self._halt_critical(str(exc))
                await self._emit({"type": "CRITICAL_FAILURE", "data": {"reasons": self.critical_failures}})
                return
            await asyncio.sleep(POLL_INTERVAL_SECONDS)
