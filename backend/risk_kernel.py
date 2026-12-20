"""Deterministic Risk Kernel enforcing position sizing and circuit breakers."""

from dataclasses import dataclass
from typing import List, Tuple
from config import RISK


@dataclass
class KernelDecision:
    status: str  # "ALLOWED" | "REJECTED"
    reason: str


class RiskKernel:
    def __init__(self) -> None:
        self.kill_switch_halted: bool = False
        self.kill_switch_reason: str | None = None

    def size_order(self, equity: float, entry_price: float, stop_price: float) -> float:
        stop_distance = abs(entry_price - stop_price)
        if stop_distance <= 0 or equity <= 0 or entry_price <= 0:
            return 0.0
        max_risk_usd = equity * RISK.MAX_RISK_PER_TRADE_PCT
        risk_qty = max_risk_usd / stop_distance
        max_notional = equity * RISK.MAX_SINGLE_POSITION_EXPOSURE_PCT
        exposure_qty = max_notional / entry_price
        raw_qty = min(risk_qty, exposure_qty)
        if raw_qty < 0.1:
            return round(raw_qty, 6)
        if raw_qty < 10:
            return round(raw_qty, 4)
        return round(raw_qty, 2)

    def check_entry(
        self,
        symbol: str,
        side: str,
        qty: float,
        entry_price: float,
        equity: float,
        daily_loss_pct: float,
        weekly_loss_pct: float,
        drawdown_pct: float,
        consecutive_losses: int,
        trades_this_session: int,
        open_positions: List[dict],
    ) -> KernelDecision:
        if self.kill_switch_halted:
            return KernelDecision("REJECTED", f"KILL_SWITCH_HALTED: {self.kill_switch_reason}")
        if drawdown_pct >= RISK.MAX_DRAWDOWN_PCT:
            self.trigger_kill_switch("MAX_DRAWDOWN_PCT exceeded")
            return KernelDecision("REJECTED", "MAX_DRAWDOWN_BREACH")
        if daily_loss_pct >= RISK.DAILY_LOSS_LIMIT_PCT:
            return KernelDecision("REJECTED", "DAILY_LOSS_LIMIT")
        if weekly_loss_pct >= RISK.WEEKLY_LOSS_LIMIT_PCT:
            return KernelDecision("REJECTED", "WEEKLY_LOSS_LIMIT")
        if consecutive_losses >= RISK.CONSECUTIVE_LOSS_LOCKOUT:
            return KernelDecision("REJECTED", "CONSECUTIVE_LOSS_LOCKOUT")
        if len(open_positions) >= RISK.MAX_CONCURRENT_POSITIONS:
            return KernelDecision("REJECTED", "MAX_CONCURRENT_POSITIONS")
        if trades_this_session >= RISK.MAX_TRADES_PER_SESSION:
            return KernelDecision("REJECTED", "MAX_TRADES_PER_SESSION")
        if qty <= 0 or entry_price <= 0:
            return KernelDecision("REJECTED", "INVALID_SIZE")
        if (qty * entry_price) / max(equity, 1.0) > RISK.MAX_SINGLE_POSITION_EXPOSURE_PCT + 1e-6:
            return KernelDecision("REJECTED", "MAX_SINGLE_POSITION_EXPOSURE_PCT")
        return KernelDecision("ALLOWED", f"APPROVED {side} {qty} {symbol}")

    def trigger_kill_switch(self, reason: str) -> None:
        self.kill_switch_halted = True
        self.kill_switch_reason = reason

    def manual_reset_kill_switch(self, code: str) -> Tuple[bool, str]:
        if code.strip().upper() != RISK.KILL_SWITCH_RESET_CODE:
            return False, "Invalid reset code"
        self.kill_switch_halted = False
        self.kill_switch_reason = None
        return True, "Kill switch cleared"
