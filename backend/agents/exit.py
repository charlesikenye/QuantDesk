"""exit — Real-time Bracket Manager (TradeManager State Machine).

Tracks active trade ID, live stop-loss / take-profit levels, trailing breakeven
at +1.0R, and automated close/cancel triggers with BRACKET_STATUS broadcasts.
"""

from __future__ import annotations

import time
from typing import Any, Awaitable, Callable, Dict, Optional

BracketCallback = Callable[[Dict[str, Any]], Awaitable[None]]


class TradeManager:
    """Backend state machine managing bracket lifecycle for the active trade."""

    def __init__(self) -> None:
        self.state: Dict[str, Any] = {
            "lifecycle": "IDLE",  # IDLE | ARMED | BREAKEVEN_LOCKED | TP_HIT | SL_HIT | CANCELLED
            "tradeId": None,
            "venue": "",
            "symbol": "",
            "side": "LONG",
            "qty": 0.0,
            "entryPrice": 0.0,
            "currentPrice": 0.0,
            "stopPrice": 0.0,
            "initialStopPrice": 0.0,
            "targetPrice": 0.0,
            "trailingActive": False,
            "rMultiple": 0.0,
            "unrealizedPnlUsd": 0.0,
            "lastAction": "No active bracket armed.",
            "updatedUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }

    def arm_bracket(
        self,
        *,
        trade_id: str,
        venue: str,
        symbol: str,
        side: str,
        qty: float,
        entry_price: float,
        stop_price: float,
        target_price: float,
    ) -> Dict[str, Any]:
        side_norm = "SHORT" if str(side).upper() == "SHORT" else "LONG"
        self.state = {
            "lifecycle": "ARMED",
            "tradeId": trade_id,
            "venue": venue,
            "symbol": symbol,
            "side": side_norm,
            "qty": float(qty),
            "entryPrice": float(entry_price),
            "currentPrice": float(entry_price),
            "stopPrice": float(stop_price),
            "initialStopPrice": float(stop_price),
            "targetPrice": float(target_price),
            "trailingActive": False,
            "rMultiple": 0.0,
            "unrealizedPnlUsd": 0.0,
            "lastAction": f"Armed bracket on {symbol} ({side_norm}) SL={stop_price:.4f} TP={target_price:.4f}.",
            "updatedUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        return dict(self.state)

    async def on_price_tick(
        self,
        *,
        symbol: str,
        price: float,
        on_update: Optional[BracketCallback] = None,
        on_close: Optional[BracketCallback] = None,
    ) -> Dict[str, Any]:
        if self.state["lifecycle"] not in ("ARMED", "BREAKEVEN_LOCKED"):
            return dict(self.state)
        if self.state["symbol"] != symbol or price <= 0:
            return dict(self.state)

        entry = float(self.state["entryPrice"])
        init_stop = float(self.state["initialStopPrice"])
        qty = float(self.state["qty"])
        direction = 1.0 if self.state["side"] == "LONG" else -1.0
        risk_unit = max(1e-9, abs(entry - init_stop))

        r_mult = ((price - entry) * direction) / risk_unit
        upnl = (price - entry) * direction * qty
        self.state["currentPrice"] = float(price)
        self.state["rMultiple"] = round(r_mult, 2)
        self.state["unrealizedPnlUsd"] = round(upnl, 2)
        self.state["updatedUtc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        # Auto-trail stop to breakeven at +1.0R
        if not self.state["trailingActive"] and r_mult >= 1.0:
            self.state["trailingActive"] = True
            self.state["stopPrice"] = entry
            self.state["lifecycle"] = "BREAKEVEN_LOCKED"
            self.state["lastAction"] = f"+1.0R reached on {symbol}: stop trailed to breakeven ({entry:.4f})."

        hit_tp = (price >= self.state["targetPrice"]) if direction > 0 else (price <= self.state["targetPrice"])
        hit_sl = (price <= self.state["stopPrice"]) if direction > 0 else (price >= self.state["stopPrice"])

        if hit_tp or hit_sl:
            self.state["lifecycle"] = "TP_HIT" if hit_tp else "SL_HIT"
            reason = "TAKE_PROFIT" if hit_tp else ("BREAKEVEN_STOP" if self.state["trailingActive"] else "STOP_LOSS")
            self.state["lastAction"] = f"Auto-closing {symbol} ({reason}) at {price:.4f} ({r_mult:+.2f}R)."
            if on_close is not None:
                await on_close({"reason": reason, "exitPrice": price, "bracket": dict(self.state)})

        if on_update is not None:
            await on_update({"type": "BRACKET_STATUS", "data": dict(self.state)})
        return dict(self.state)

    def cancel(self, reason: str = "MANUAL_CANCEL") -> Dict[str, Any]:
        if self.state["lifecycle"] in ("ARMED", "BREAKEVEN_LOCKED"):
            self.state["lifecycle"] = "CANCELLED"
            self.state["lastAction"] = f"Bracket cancelled ({reason})."
            self.state["updatedUtc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        return dict(self.state)

    def snapshot(self) -> Dict[str, Any]:
        return dict(self.state)
