"""Coordinator agent: aggregates multi-strategy verdicts into EXECUTE or SKIP."""

from typing import Any, Dict, List
from agents.base_agent import AgentResult, BaseAgent


class CoordinatorAgent(BaseAgent):
    agent_id = "coordinator"
    name = "Coordinator"

    def evaluate(self, context: Dict[str, Any]) -> AgentResult:
        results: List[AgentResult] = context.get("results", [])
        winning_strategy = context.get("winning_strategy", "Mean Reversion")
        execution_mode = context.get("execution_mode", "PAPER")
        any_veto = any(r.state == "vetoed" for r in results)
        verdict_count = sum(1 for r in results if r.state == "verdict")
        confluence = int((verdict_count / max(len(results), 1)) * 100)
        if not any_veto and confluence >= 70:
            return AgentResult(
                self.agent_id,
                "verdict",
                90,
                "EXECUTE",
                f"[{execution_mode}] Consensus {confluence}% on {winning_strategy} — issuing EXECUTE",
                {"confluence": confluence},
            )
        return AgentResult(
            self.agent_id,
            "vetoed",
            30,
            "SKIP",
            f"[{execution_mode}] Consensus {confluence}% with veto on {winning_strategy} — issuing SKIP",
            {"confluence": confluence},
        )
