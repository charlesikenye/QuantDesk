"""timemachine — Non-blocking 10,000-iteration Monte Carlo Statistical Replay Engine.

Offloads simulation chunks via ``await asyncio.sleep(0)`` so the FastAPI event loop
and WebSocket broadcast remain responsive while reporting live 0..100% progress.
"""

from __future__ import annotations

import asyncio
import math
import random
import time
from typing import Any, Awaitable, Callable, Dict, List, Optional

TIMEMACHINE_MIN_CONFIDENCE = 55.0
DEFAULT_ITERATIONS = 10_000
CHUNK_SIZE = 500

ProgressCallback = Callable[[Dict[str, Any]], Awaitable[None]]


async def run_monte_carlo_replay(
    *,
    venue: str,
    symbol: str,
    side: str,
    bars: List[Dict[str, Any]],
    entry_price: Optional[float] = None,
    stop_price: Optional[float] = None,
    target_price: Optional[float] = None,
    iterations: int = DEFAULT_ITERATIONS,
    horizon_bars: int = 24,
    on_progress: Optional[ProgressCallback] = None,
) -> Dict[str, Any]:
    """Run async chunked Monte Carlo bootstrap replay from historical bar returns."""
    t0 = time.perf_counter()
    side_norm = "SHORT" if str(side).upper() == "SHORT" else "LONG"
    iters = max(100, min(50_000, int(iterations)))

    closes = [float(b.get("close", 0.0)) for b in bars if float(b.get("close", 0.0)) > 0]
    returns: List[float] = []
    for i in range(1, len(closes)):
        prev_c = closes[i - 1]
        if prev_c > 0:
            returns.append(math.log(closes[i] / prev_c))

    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if len(returns) < 10:
        return {
            "status": "INSUFFICIENT_DATA",
            "venue": venue,
            "symbol": symbol,
            "side": side_norm,
            "iterations": 0,
            "completed": 0,
            "progressPct": 0.0,
            "simConfidence": 0.0,
            "winRatePct": 0.0,
            "expectedR": 0.0,
            "p95DrawdownPct": 0.0,
            "medianReturnPct": 0.0,
            "cleared": False,
            "thresholdPct": TIMEMACHINE_MIN_CONFIDENCE,
            "durationMs": round((time.perf_counter() - t0) * 1000, 1),
            "summary": f"Need >=10 live bar returns for {symbol}; got {len(returns)}.",
            "updatedUtc": now_iso,
        }

    ref_price = entry_price if (entry_price and entry_price > 0) else closes[-1]
    mean_r = sum(returns) / len(returns)
    var_r = sum((r - mean_r) ** 2 for r in returns) / max(1, len(returns) - 1)
    sigma = max(1e-4, math.sqrt(var_r))

    stop_dist = (
        abs(ref_price - stop_price) / ref_price
        if (stop_price and stop_price > 0 and abs(ref_price - stop_price) > 0)
        else max(0.004, sigma * 1.5)
    )
    target_dist = (
        abs(target_price - ref_price) / ref_price
        if (target_price and target_price > 0 and abs(target_price - ref_price) > 0)
        else max(0.008, stop_dist * 2.0)
    )

    wins = 0
    losses = 0
    timeouts = 0
    total_r = 0.0
    final_returns: List[float] = []
    max_drawdowns: List[float] = []

    n_ret = len(returns)
    completed = 0
    direction = 1.0 if side_norm == "LONG" else -1.0

    while completed < iters:
        end_idx = min(iters, completed + CHUNK_SIZE)
        for _ in range(completed, end_idx):
            cum = 0.0
            peak = 0.0
            max_dd = 0.0
            outcome = 0  # 1 win, -1 loss, 0 timeout
            for _step in range(horizon_bars):
                r = returns[random.randrange(n_ret)] * direction
                cum += r
                if cum > peak:
                    peak = cum
                dd = peak - cum
                if dd > max_dd:
                    max_dd = dd
                if cum >= target_dist:
                    outcome = 1
                    break
                if cum <= -stop_dist:
                    outcome = -1
                    break
            if outcome == 1:
                wins += 1
                total_r += target_dist / stop_dist
            elif outcome == -1:
                losses += 1
                total_r -= 1.0
            else:
                timeouts += 1
                total_r += cum / stop_dist
            final_returns.append(cum)
            max_drawdowns.append(max_dd)

        completed = end_idx
        if on_progress is not None:
            pct = round((completed / iters) * 100.0, 1)
            await on_progress(
                {
                    "status": "RUNNING" if completed < iters else "COMPLETE",
                    "venue": venue,
                    "symbol": symbol,
                    "side": side_norm,
                    "iterations": iters,
                    "completed": completed,
                    "progressPct": pct,
                }
            )
        # Yield control to the asyncio event loop between chunks
        await asyncio.sleep(0)

    final_returns.sort()
    max_drawdowns.sort()
    win_rate = (wins / iters) * 100.0
    expected_r = total_r / iters
    median_ret_pct = final_returns[len(final_returns) // 2] * 100.0
    p95_dd_pct = max_drawdowns[min(len(max_drawdowns) - 1, int(iters * 0.95))] * 100.0

    # Calibrated confidence blending win rate, positive expectancy, and tail drawdown penalty
    expectancy_component = max(-20.0, min(30.0, expected_r * 25.0))
    dd_penalty = max(0.0, min(20.0, (p95_dd_pct - 4.0) * 1.6))
    sim_confidence = max(0.0, min(99.0, 42.0 + win_rate * 0.52 + expectancy_component - dd_penalty))
    cleared = sim_confidence >= TIMEMACHINE_MIN_CONFIDENCE

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return {
        "status": "COMPLETE",
        "venue": venue,
        "symbol": symbol,
        "side": side_norm,
        "iterations": iters,
        "completed": completed,
        "progressPct": 100.0,
        "simConfidence": round(sim_confidence, 1),
        "winRatePct": round(win_rate, 1),
        "expectedR": round(expected_r, 3),
        "p95DrawdownPct": round(p95_dd_pct, 2),
        "medianReturnPct": round(median_ret_pct, 3),
        "wins": wins,
        "losses": losses,
        "timeouts": timeouts,
        "cleared": cleared,
        "thresholdPct": TIMEMACHINE_MIN_CONFIDENCE,
        "durationMs": duration_ms,
        "summary": (
            f"{iters:,} MC paths ({duration_ms:.0f}ms): conf {sim_confidence:.1f}%, "
            f"win {win_rate:.1f}%, E[R] {expected_r:+.2f}, p95 DD {p95_dd_pct:.2f}% — "
            f"{'CLEARED' if cleared else 'BLOCKED'}."
        ),
        "updatedUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
