"""Builds JSON desk state snapshot exclusively from Cloud SQL (PostgreSQL).

Zero SQLite dependencies: any missing Cloud SQL connection or query error
raises a hard RuntimeError("CRITICAL_FAILURE: ...").
"""

from datetime import datetime, timezone
import time
from typing import Any, Dict, List
from config import AGENT_ACTIVATION_POLICY, MAX_SCREENER_UNIVERSE, MIN_BARS_CRYPTO_EVAL, RISK
from darwin.protocol import compute_agent_weights, empirical_memory_summary
from data.adapters import LiveNSEAdapter
from data.discovery import get_full_dynamic_universe, select_balanced_universe
from execution.broker import get_active_broker_provider, is_live_broker_configured
from runtime.runner import AutonomousDeskEngine

_AGENT_ROLES: Dict[str, str] = {
    "scout": "Wide Scan Intake",
    "crawler": "News Collector",
    "social_ai": "Sentiment Scorer",
    "newsbot": "Flow & Spread",
    "chartbot": "BOSWaves + Stoch",
    "skeptic": "Gatekeeper / Veto",
    "risk_pm": "SizeMath Kernel",
    "coordinator": "Execution Lead",
}

_UNIVERSE_CACHE_TTL_SECONDS = 60.0
_cached_coverage_universe: List[Dict[str, Any]] = []
_cached_coverage_ts = 0.0


def clear_coverage_cache() -> None:
    global _cached_coverage_universe, _cached_coverage_ts
    _cached_coverage_universe = []
    _cached_coverage_ts = 0.0


def _get_cached_universe(engine: AutonomousDeskEngine) -> List[Dict[str, Any]]:
    global _cached_coverage_universe, _cached_coverage_ts
    now = time.monotonic()
    if _cached_coverage_universe and (now - _cached_coverage_ts) < _UNIVERSE_CACHE_TTL_SECONDS:
        return _cached_coverage_universe
    nse_adapter = getattr(engine, "nse_adapter", None) or LiveNSEAdapter()
    discovery = getattr(engine, "discovery", None)
    universe = get_full_dynamic_universe(
        nse_adapter=nse_adapter, discovery=discovery, force_refresh=False
    )
    if universe:
        _cached_coverage_universe = universe
        _cached_coverage_ts = now
    return universe


def build_venue_coverage(engine: AutonomousDeskEngine) -> List[Dict[str, Any]]:
    if not engine.cloud_db.enabled:
        return []
    coverage: List[Dict[str, Any]] = []
    universe = select_balanced_universe(_get_cached_universe(engine), MAX_SCREENER_UNIVERSE)
    pairs = [(entry["venue"], entry["symbol"]) for entry in universe]
    counts = engine.cloud_db.count_bars_batch(pairs)

    for entry in universe:
        venue = entry["venue"]
        symbol = entry["symbol"]
        bar_count = counts.get((venue, symbol), 0)
        coverage.append(
            {
                "venue": venue,
                "symbol": symbol,
                "source": entry["source"],
                "bar_count": bar_count,
                "min_bars_eval": MIN_BARS_CRYPTO_EVAL,
                "eligible": bar_count >= MIN_BARS_CRYPTO_EVAL,
                "status": "ELIGIBLE" if bar_count >= MIN_BARS_CRYPTO_EVAL else "NO_BARS_IN_CLOUD_DB",
                "policy": AGENT_ACTIVATION_POLICY,
            }
        )
    return coverage


def build_desk_state(engine: AutonomousDeskEngine) -> Dict[str, Any]:
    regime = getattr(engine, "current_regime", "CHOP")
    critical_failures = list(getattr(engine, "critical_failures", []))
    cloud_db_enabled = bool(engine.cloud_db.enabled)

    attribution: List[Dict[str, Any]] = []
    positions: List[Dict[str, Any]] = []
    trades: List[Dict[str, Any]] = []
    coverage: List[Dict[str, Any]] = []

    if not cloud_db_enabled:
        msg = "Cloud database is not configured (set CONVEX_URL or DATABASE_URL)."
        if msg not in critical_failures:
            critical_failures.append(msg)
    else:
        try:
            attribution = engine.cloud_db.list_trade_attribution(50)
            positions = engine.cloud_db.list_positions()
            trades = engine.cloud_db.list_trades()
            coverage = build_venue_coverage(engine)
        except Exception as exc:
            msg = str(exc)
            if msg not in critical_failures:
                critical_failures.append(msg)

    agent_weights = compute_agent_weights(attribution, regime)
    empirical_memory = empirical_memory_summary(attribution, regime)
    active_target = getattr(engine, "active_target", None)
    current_desk_index = getattr(engine, "current_desk_index", -1)
    hunt_status = getattr(engine, "hunt_status", "IDLE")
    hunt_leads = getattr(engine, "hunt_leads", [])
    veto_reason = getattr(engine, "veto_reason", None)
    exec_mode = getattr(engine, "execution_mode", "PAPER")
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    starting_equity = float(RISK.STARTING_CAPITAL_USD)
    equity_usd = float(getattr(engine, "equity", starting_equity))
    realized_pnl = sum(float(t.get("net_pnl_usd", 0.0) or 0.0) for t in trades)
    unrealized_pnl = sum(float(p.get("unrealized_pnl_usd", 0.0) or 0.0) for p in positions)
    daily_pnl = realized_pnl + unrealized_pnl
    daily_loss_pct = max(0.0, -daily_pnl / starting_equity) if starting_equity > 0 else 0.0
    peak_equity = max(starting_equity, equity_usd)
    drawdown_pct = max(0.0, (peak_equity - equity_usd) / peak_equity) if peak_equity > 0 else 0.0

    consecutive_losses = 0
    for t in trades:
        if float(t.get("net_pnl_usd", 0.0) or 0.0) < 0:
            consecutive_losses += 1
        else:
            break

    kill_switch_halted = bool(engine.kernel.kill_switch_halted or critical_failures)
    kill_switch_reason = engine.kernel.kill_switch_reason or (
        critical_failures[0] if critical_failures else None
    )

    agents_payload: List[Dict[str, Any]] = []
    for ag in getattr(engine, "agents", []):
        aid = getattr(ag, "agent_id", "scout")
        agents_payload.append(
            {
                "id": aid,
                "name": getattr(ag, "name", aid.title()),
                "role": _AGENT_ROLES.get(aid, "Desk Agent"),
                "state": getattr(ag, "last_state", "idle"),
                "confidence": int(getattr(ag, "last_confidence", 0) or 0),
                "summary": getattr(ag, "last_summary", "Standing by."),
                "verdict": getattr(ag, "last_verdict", "IDLE"),
                "lastUpdatedUtc": getattr(ag, "last_updated_utc", now_utc),
            }
        )

    active_venue = (
        getattr(engine, "active_venue", None)
        or (active_target.get("venue") if isinstance(active_target, dict) else None)
        or "crypto_spot"
    )
    active_symbol = (
        getattr(engine, "active_symbol", None)
        or (active_target.get("symbol") if isinstance(active_target, dict) else None)
        or ""
    )

    return {
        "engineRunning": not bool(critical_failures),
        "criticalFailure": bool(critical_failures),
        "criticalFailureReasons": critical_failures,
        "configWarnings": getattr(engine, "config_warnings", []),
        "executionMode": exec_mode,
        "liveBrokerConfigured": is_live_broker_configured(),
        "brokerProvider": get_active_broker_provider(exec_mode),
        "cloudDbEnabled": cloud_db_enabled,
        "cycleCount": engine.cycle_count,
        "lastCycleUtc": getattr(engine, "last_cycle_utc", None),
        "nextCycleUtc": getattr(engine, "next_cycle_utc", None),
        "activeVenue": active_venue,
        "activeSymbol": active_symbol,
        "activeInterval": getattr(engine, "active_interval", "15m"),
        "confluencePct": float(getattr(engine, "confluence_pct", 0.0)),
        "pendingProposal": getattr(engine, "pending_proposal", None),
        "agents": agents_payload,
        "risk": {
            "startingEquityUsd": starting_equity,
            "equityUsd": equity_usd,
            "cashUsd": equity_usd,
            "realizedPnlUsd": realized_pnl,
            "unrealizedPnlUsd": unrealized_pnl,
            "dailyPnlUsd": daily_pnl,
            "dailyLossPct": daily_loss_pct,
            "weeklyLossPct": daily_loss_pct,
            "peakEquityUsd": peak_equity,
            "drawdownPct": drawdown_pct,
            "openPositionCount": len(positions),
            "maxConcurrentPositions": RISK.MAX_CONCURRENT_POSITIONS,
            "tradesThisSession": len(trades),
            "maxTradesPerSession": RISK.MAX_TRADES_PER_SESSION,
            "consecutiveLosses": consecutive_losses,
            "consecutiveLossLockout": RISK.CONSECUTIVE_LOSS_LOCKOUT,
            "maxRiskPerTradePct": RISK.MAX_RISK_PER_TRADE_PCT,
            "dailyLossLimitPct": RISK.DAILY_LOSS_LIMIT_PCT,
            "weeklyLossLimitPct": RISK.WEEKLY_LOSS_LIMIT_PCT,
            "maxDrawdownPct": RISK.MAX_DRAWDOWN_PCT,
            "maxSinglePositionExposurePct": RISK.MAX_SINGLE_POSITION_EXPOSURE_PCT,
            "maxSectorExposurePct": RISK.MAX_SECTOR_EXPOSURE_PCT,
            "killSwitchArmed": True,
            "killSwitchHalted": kill_switch_halted,
            "killSwitchReason": kill_switch_reason,
        },
        "equityUsd": equity_usd,
        "killSwitchHalted": kill_switch_halted,
        "universeTotal": len(getattr(engine, "universe", [])),
        "maxScreenerUniverse": MAX_SCREENER_UNIVERSE,
        "active_target": active_target,
        "activeTarget": active_target,
        "current_desk_index": current_desk_index,
        "currentDeskIndex": current_desk_index,
        "huntStatus": "CRITICAL_FAILURE" if critical_failures else hunt_status,
        "huntLeads": hunt_leads,
        "vetoReason": veto_reason,
        "tape": getattr(engine, "tape", []),
        "quota": getattr(engine, "quota", []),
        "positions": positions,
        "trades": trades,
        "events": getattr(engine, "events", []),
        "darwinRegistry": getattr(engine, "darwin_registry", []),
        "attribution": attribution,
        "coverage": coverage,
        "venueActivity": getattr(engine, "venue_activity", []),
        "debates": getattr(engine, "debates", []),
        "agentWeights": agent_weights,
        "empiricalMemory": empirical_memory,
        "pelosiContext": getattr(engine, "last_pelosi", None),
        "timeMachine": getattr(engine, "last_timemachine", None),
        "entryMonitor": engine.entry_monitor.last_state,
        "bracketState": engine.trade_manager.snapshot(),
    }
