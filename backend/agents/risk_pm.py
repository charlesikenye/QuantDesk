"""Risk/PM agent: applies hard Risk Kernel checks."""

from typing import Any, Dict
from agents.base_agent import AgentResult, BaseAgent


class RiskPMAgent(BaseAgent):
    agent_id = "risk_pm"
    name = "Risk/PM"

    def evaluate(self, context: Dict[str, Any]) -> AgentResult:
        kernel = context["kernel"]
        qty = kernel.size_order(context["equity"], context["entry_price"], context["stop_price"])
        decision = kernel.check_entry(
            symbol=context["symbol"],
            side=context["direction"],
            qty=qty,
            entry_price=context["entry_price"],
            equity=context["equity"],
            daily_loss_pct=context.get("daily_loss_pct", 0.0),
            weekly_loss_pct=context.get("weekly_loss_pct", 0.0),
            drawdown_pct=context.get("drawdown_pct", 0.0),
            consecutive_losses=context.get("consecutive_losses", 0),
            trades_this_session=context.get("trades_this_session", 0),
            open_positions=context.get("open_positions", []),
        )
        ok = decision.status == "ALLOWED"
        return AgentResult(
            self.agent_id,
            "verdict" if ok else "vetoed",
            95 if ok else 10,
            "APPROVED" if ok else "REJECTED",
            decision.reason,
            {"qty": qty, "allowed": ok},
        )
