"""entry — Tactical Bar-by-Bar Async Monitor.

Evaluates live bar-level triggers (VWAP reclaim/reject, ALMA momentum slope,
Stochastic cross, spread filter) and emits ENTRY_READY to the Coordinator.
"""

from __future__ import annotations

import time
from typing import Any, Awaitable, Callable, Dict, List, Optional

EventCallback = Callable[[Dict[str, Any]], Awaitable[None]]


class TacticalEntryMonitor:
    """Async bar-by-bar trigger watcher hooked into the live desk cycle."""

    def __init__(self) -> None:
        self.last_state: Dict[str, Any] = {
            "status": "IDLE",
            "venue": "",
            "symbol": "",
            "side": "NONE",
            "triggerPrice": 0.0,
            "vwapPrice": 0.0,
            "spreadBps": 0.0,
            "checksPassed": 0,
            "checksTotal": 4,
            "checks": [],
            "entryReady": False,
            "reason": "Waiting for an active target from Tier 1 Scout.",
            "updatedUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }

    async def evaluate_bars(
        self,
        *,
        venue: str,
        symbol: str,
        side: str,
        bars: List[Dict[str, Any]],
        spread_bps: float = 2.0,
        stoch_k: float = 50.0,
        on_ready: Optional[EventCallback] = None,
    ) -> Dict[str, Any]:
        now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        side_norm = "SHORT" if str(side).upper() == "SHORT" else "LONG"

        if len(bars) < 5:
            state = {
                "status": "WATCHING",
                "venue": venue,
                "symbol": symbol,
                "side": side_norm,
                "triggerPrice": 0.0,
                "vwapPrice": 0.0,
                "spreadBps": round(spread_bps, 2),
                "checksPassed": 0,
                "checksTotal": 4,
                "checks": ["INSUFFICIENT_BARS"],
                "entryReady": False,
                "reason": f"Waiting for >=5 live bars on {symbol}.",
                "updatedUtc": now_iso,
            }
            self.last_state = state
            return state

        closes = [float(b.get("close", 0.0)) for b in bars[-20:]]
        vols = [max(1.0, float(b.get("volume", 1.0))) for b in bars[-20:]]
        last_close = closes[-1]
        prev_close = closes[-2]
        vwap = sum(c * v for c, v in zip(closes, vols)) / max(1e-9, sum(vols))
        sma_fast = sum(closes[-5:]) / 5.0
        sma_slow = sum(closes[-10:]) / min(10, len(closes))

        checks: List[Dict[str, Any]] = []
        if side_norm == "LONG":
            c_vwap = last_close >= vwap * 0.999
            c_mom = last_close >= prev_close and sma_fast >= sma_slow * 0.998
            c_stoch = 15.0 <= stoch_k <= 78.0
        else:
            c_vwap = last_close <= vwap * 1.001
            c_mom = last_close <= prev_close and sma_fast <= sma_slow * 1.002
            c_stoch = 22.0 <= stoch_k <= 85.0
        c_spread = spread_bps <= 35.0

        checks.extend(
            [
                {"name": "VWAP_ALIGN", "passed": c_vwap},
                {"name": "BAR_MOMENTUM", "passed": c_mom},
                {"name": "STOCH_ROOM", "passed": c_stoch},
                {"name": "SPREAD_OK", "passed": c_spread},
            ]
        )
        passed = sum(1 for c in checks if c["passed"])
        ready = passed >= 3 and c_spread

        state = {
            "status": "ENTRY_READY" if ready else "WATCHING",
            "venue": venue,
            "symbol": symbol,
            "side": side_norm,
            "triggerPrice": round(last_close, 6),
            "vwapPrice": round(vwap, 6),
            "spreadBps": round(spread_bps, 2),
            "checksPassed": passed,
            "checksTotal": 4,
            "checks": checks,
            "entryReady": ready,
            "reason": (
                f"ENTRY_READY ({passed}/4 bar triggers confirmed at {last_close:.4f})."
                if ready
                else f"Holding ({passed}/4 bar triggers passed; spread {spread_bps:.1f} bps)."
            ),
            "updatedUtc": now_iso,
        }
        self.last_state = state

        if ready and on_ready is not None:
            await on_ready({"type": "ENTRY_READY", "data": state})
        return state
