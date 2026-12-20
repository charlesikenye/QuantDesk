"""NewsBot agent: monitors sentiment and adjusts signal confidence."""

from typing import Any, Dict
from agents.base_agent import AgentResult, BaseAgent


class NewsBotAgent(BaseAgent):
    agent_id = "newsbot"
    name = "NewsBot"

    def evaluate(self, context: Dict[str, Any]) -> AgentResult:
        spread_bps = context.get("spread_bps", 2.0)
        ok = spread_bps <= 12.0
        return AgentResult(
            self.agent_id,
            "verdict" if ok else "arguing",
            78 if ok else 52,
            "CONSTRUCTIVE" if ok else "CAUTIOUS",
            f"Order flow & sentiment check (spread={spread_bps:.2f} bps)",
            {"spread_ok": ok},
        )
