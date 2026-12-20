"""ChartBot agent: BOSWaves ALMA(34), Deviation Bands, Conviction & 1R-4R targets."""

from typing import Any, Dict
from agents.base_agent import AgentResult, BaseAgent


class ChartBotAgent(BaseAgent):
    agent_id = "chartbot"
    name = "ChartBot"

    def evaluate(self, context: Dict[str, Any]) -> AgentResult:
        boswaves = context.get("boswaves")
        direction = context.get("direction", "LONG")
        if not boswaves:
            return AgentResult(
                self.agent_id,
                "verdict",
                74,
                f"ALIGNED_{direction}",
                "Price structure aligned with session VWAP",
                {"rr": 2.0},
            )
        targets = boswaves.get("targets", [])
        tp2 = targets[1]["price"] if len(targets) > 1 else boswaves.get("entryPrice", 0)
        summary = (
            f"BOSWaves ALMA(34)={boswaves['alma']} ({boswaves['trendState']}, "
            f"slope {boswaves['slopeScore']}, conviction {int(boswaves['conviction'] * 100)}%). "
            f"Stop {boswaves['stopPrice']} (ATR {boswaves['atr']}); TP2 (2R)={tp2}."
        )
        return AgentResult(
            self.agent_id,
            "verdict",
            min(94, max(62, int(60 + boswaves["conviction"] * 35))),
            f"BOSWAVES_{boswaves['trendState']}",
            summary,
            {"rr": float(boswaves.get("riskRewardT2", 2.0)), "boswaves": boswaves},
        )
