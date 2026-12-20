"""Darwin Protocol: bootstrap CI, Deflated Sharpe Ratio, and ML Trade Attribution loop."""

import math
import sqlite3
from typing import Any, Dict, List, Tuple
import numpy as np


INITIAL_ATTRIBUTION_SEED: List[Dict[str, Any]] = [
    {
        "trade_id": "ATTR-SEED-001",
        "symbol": "BTC/USDT",
        "venue": "crypto_spot",
        "strategy_id": "STRAT-ORB-FVG",
        "strategy_variant": "BREAKOUT",
        "signal_factor": "scout_volume_spike",
        "market_regime": "CHOP",
        "entry_reason": "ORB breakout above session high on brief volume burst",
        "outcome": "LOSS",
        "net_pnl_usd": -64.2,
        "winning_factors": "Initial impulse volume 1.4x",
        "losing_factors": "CHOP regime slope < 0.08; false breakout mean-reverted into VWAP",
        "recorded_at_utc": "2026-12-17T14:20:00.000Z",
    },
    {
        "trade_id": "ATTR-SEED-002",
        "symbol": "ETH-PERP",
        "venue": "crypto_perp",
        "strategy_id": "STRAT-ORB-FVG",
        "strategy_variant": "BREAKOUT",
        "signal_factor": "scout_volume_spike",
        "market_regime": "CHOP",
        "entry_reason": "FVG breakout continuation in narrow range",
        "outcome": "LOSS",
        "net_pnl_usd": -51.8,
        "winning_factors": "Tight spread 1.8 bps",
        "losing_factors": "CHOP regime rejection at upper ALMA deviation band",
        "recorded_at_utc": "2026-12-17T15:10:00.000Z",
    },
    {
        "trade_id": "ATTR-SEED-003",
        "symbol": "EUR/USD",
        "venue": "forex",
        "strategy_id": "STRAT-ORB-FVG",
        "strategy_variant": "BREAKOUT",
        "signal_factor": "scout_volume_spike",
        "market_regime": "CHOP",
        "entry_reason": "Session range breakout attempt on thin volume",
        "outcome": "LOSS",
        "net_pnl_usd": -38.4,
        "winning_factors": "Low slippage",
        "losing_factors": "3rd consecutive CHOP breakout failure; lacked follow-through",
        "recorded_at_utc": "2026-12-17T16:05:00.000Z",
    },
    {
        "trade_id": "ATTR-SEED-004",
        "symbol": "XAU/USD",
        "venue": "metals",
        "strategy_id": "STRAT-MEAN-REV",
        "strategy_variant": "MEAN_REVERSION",
        "signal_factor": "alma_mean_bounce",
        "market_regime": "CHOP",
        "entry_reason": "ALMA lower deviation band bounce with RSI(14) = 29.4",
        "outcome": "WIN",
        "net_pnl_usd": 112.5,
        "winning_factors": "CHOP regime; oversold RSI bounce back to ALMA midline",
        "losing_factors": "None",
        "recorded_at_utc": "2026-12-17T17:30:00.000Z",
    },
    {
        "trade_id": "ATTR-SEED-005",
        "symbol": "GBP/USD",
        "venue": "forex",
        "strategy_id": "STRAT-MEAN-REV",
        "strategy_variant": "MEAN_REVERSION",
        "signal_factor": "alma_mean_bounce",
        "market_regime": "CHOP",
        "entry_reason": "Bollinger/ALMA upper band fade in flat slope",
        "outcome": "WIN",
        "net_pnl_usd": 86.1,
        "winning_factors": "Flat ALMA slope 0.03; clean reversion to VWAP",
        "losing_factors": "None",
        "recorded_at_utc": "2026-12-17T18:45:00.000Z",
    },
    {
        "trade_id": "ATTR-SEED-006",
        "symbol": "BTC/USDT",
        "venue": "crypto_spot",
        "strategy_id": "STRAT-LIQ-SWEEP",
        "strategy_variant": "LIQ_SWEEP",
        "signal_factor": "orderbook_liq_sweep",
        "market_regime": "CHOP",
        "entry_reason": "Liquidity sweep below pivot low with bid imbalance 1.8x",
        "outcome": "WIN",
        "net_pnl_usd": 134.9,
        "winning_factors": "Order book bid absorption + rapid pivot reclaim",
        "losing_factors": "None",
        "recorded_at_utc": "2026-12-17T20:15:00.000Z",
    },
]


def bootstrap_ci(pnls: List[float], iterations: int = 500) -> Tuple[float, float, float]:
    if not pnls:
        return 0.0, 0.0, 0.0
    arr = np.array(pnls, dtype=float)
    rng = np.random.default_rng(42197)
    means = [float(np.mean(rng.choice(arr, size=len(arr), replace=True))) for _ in range(iterations)]
    means.sort()
    return float(np.mean(arr)), means[int(0.025 * iterations)], means[int(0.975 * iterations)]


def evaluate_status(trades_count: int, days_elapsed: int, ci_low: float, dsr_prob: float) -> str:
    if trades_count < 100 or days_elapsed < 60:
        return "PAPER_EVALUATION"
    if ci_low > 0 and dsr_prob >= 0.65:
        return "ALIVE"
    if dsr_prob >= 0.35:
        return "ON_NOTICE"
    return "DEAD"


def deflated_sharpe_prob(pnls: List[float]) -> float:
    if len(pnls) < 5:
        return 0.5
    arr = np.array(pnls, dtype=float)
    std = float(np.std(arr, ddof=1))
    if std <= 1e-9:
        return 0.95 if np.mean(arr) > 0 else 0.05
    sharpe = (float(np.mean(arr)) / std) * math.sqrt(252.0 / len(arr))
    z = (sharpe - 0.35) * math.sqrt(len(arr) - 1) / math.sqrt(1 + 0.5 * sharpe * sharpe)
    return round(0.5 * (1.0 + math.erf(z / math.sqrt(2.0))), 3)


def log_trade_attribution(conn: sqlite3.Connection, rec: Dict[str, Any]) -> None:
    with conn:
        conn.execute(
            """
            INSERT INTO trade_attribution (
                trade_id, symbol, venue, strategy_id, strategy_variant,
                signal_factor, market_regime, entry_reason, outcome,
                net_pnl_usd, winning_factors, losing_factors, recorded_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rec["trade_id"],
                rec["symbol"],
                rec["venue"],
                rec["strategy_id"],
                rec["strategy_variant"],
                rec["signal_factor"],
                rec["market_regime"],
                rec["entry_reason"],
                rec["outcome"],
                rec["net_pnl_usd"],
                rec["winning_factors"],
                rec["losing_factors"],
                rec["recorded_at_utc"],
            ),
        )


def seed_attribution_if_empty(conn: sqlite3.Connection) -> None:
    row = conn.execute("SELECT COUNT(*) FROM trade_attribution").fetchone()
    if row and int(row[0]) == 0:
        for rec in INITIAL_ATTRIBUTION_SEED:
            log_trade_attribution(conn, rec)


def list_trade_attribution(conn: sqlite3.Connection, limit: int = 50) -> List[Dict[str, Any]]:
    cur = conn.execute(
        "SELECT * FROM trade_attribution ORDER BY recorded_at_utc DESC LIMIT ?",
        (limit,),
    )
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def compute_agent_weights(
    records: List[Dict[str, Any]], current_regime: str = "CHOP"
) -> List[Dict[str, Any]]:
    defs = [
        ("scout_volume_spike", "Trend Breakout (ORB + FVG)", "BREAKOUT"),
        ("alma_mean_bounce", "Mean Reversion (ALMA/Band Bounce)", "MEAN_REVERSION"),
        ("orderbook_liq_sweep", "Order Flow Liquidity Sweep", "LIQ_SWEEP"),
    ]
    out: List[Dict[str, Any]] = []
    for factor, label, variant in defs:
        matches = [
            r
            for r in records
            if r["signal_factor"] == factor and r["market_regime"] == current_regime
        ]
        if not matches:
            matches = [r for r in records if r["signal_factor"] == factor]
        streak_losses = 0
        for r in matches:
            if r["outcome"] == "LOSS":
                streak_losses += 1
            else:
                break
        recent = matches[:10]
        wins = sum(1 for r in recent if r["outcome"] == "WIN")
        win_rate = round(wins / len(recent), 2) if recent else 0.5
        weight = 1.0
        status = "NOMINAL"
        note = f"{label} at 1.00x baseline weight in {current_regime}."
        if streak_losses >= 3:
            weight = 0.70
            status = "DOWNWEIGHTED_30"
            note = f"3 consecutive losses in {current_regime} -> confidence down-weighted by 30% (0.70x)."
        elif len(recent) >= 3 and win_rate >= 0.65:
            weight = 1.15
            status = "BOOSTED"
            note = f"Strong win rate ({int(win_rate * 100)}%) in {current_regime} -> boosted to 1.15x."
        out.append(
            {
                "signalFactor": factor,
                "label": label,
                "strategyVariant": variant,
                "regime": current_regime,
                "consecutiveLosses": streak_losses,
                "recentTrades": len(recent),
                "recentWinRate": win_rate,
                "weightMultiplier": weight,
                "status": status,
                "note": note,
            }
        )
    return out


def empirical_memory_summary(
    records: List[Dict[str, Any]], current_regime: str = "CHOP"
) -> Dict[str, Any]:
    recent = records[:10]
    pool = [r for r in recent if r["market_regime"] == current_regime]
    if len(pool) < 3:
        pool = recent

    def _wr(variant: str) -> float:
        items = [r for r in pool if r["strategy_variant"] == variant]
        if not items:
            return 0.7 if current_regime == "CHOP" and variant == "MEAN_REVERSION" else 0.5
        return round(sum(1 for r in items if r["outcome"] == "WIN") / len(items), 2)

    br_wr = _wr("BREAKOUT")
    mr_wr = _wr("MEAN_REVERSION")
    lq_wr = _wr("LIQ_SWEEP")
    pref = max(
        [("BREAKOUT", br_wr), ("MEAN_REVERSION", mr_wr), ("LIQ_SWEEP", lq_wr)],
        key=lambda x: x[1],
    )[0]
    summary = (
        f"Last {len(recent)} trades: Breakout strategies had a {int(br_wr * 100)}% win rate "
        f"in current {current_regime} regime; Mean Reversion had {int(mr_wr * 100)}% and "
        f"Liquidity Sweep had {int(lq_wr * 100)}%. Adjusting desk bias toward {pref}."
    )
    return {
        "currentRegime": current_regime,
        "sampleSize": len(recent),
        "breakoutWinRate": br_wr,
        "meanReversionWinRate": mr_wr,
        "liqSweepWinRate": lq_wr,
        "preferredStrategy": pref,
        "summaryText": summary,
    }
