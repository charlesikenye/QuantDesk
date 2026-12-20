"""Base agent contract for QuantDesk multi-agent pipeline."""

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class AgentResult:
    agent_id: str
    state: str  # idle | thinking | arguing | verdict | vetoed
    confidence: int
    verdict: str
    summary: str
    payload: Dict[str, Any]


class BaseAgent:
    agent_id: str = "base"
    name: str = "Base"

    def evaluate(self, context: Dict[str, Any]) -> AgentResult:
        raise NotImplementedError
