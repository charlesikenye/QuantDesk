"""SOCIALASKS AI agent: scores market mood and normalized SentimentVector (-1.0 to +1.0)."""

from typing import Any, Dict
from agents.base_agent import AgentResult, BaseAgent


class SocialAsksAgent(BaseAgent):
    agent_id = "social_ai"
    name = "SOCIALASKS AI"

    def evaluate(self, context: Dict[str, Any]) -> AgentResult:
        ret_pct = float(context.get("ret_pct", 0.0))
        rvol = float(context.get("rvol", 0.0))
        depth_imb = float(context.get("depth_imbalance", 0.0))
        direction = str(context.get("direction", "LONG"))

        if context.get("bar_count", 0) == 0:
            return AgentResult(
                self.agent_id,
                "idle",
                0,
                "NEUTRAL",
                "NEUTRAL (0.00) — insufficient tape telemetry.",
                {"moodScore": 0.0, "moodLabel": "NEUTRAL"},
            )

        boost = (0.15 if ret_pct >= 0 else -0.15) if rvol > 1.3 else 0.0
        mood_score = round(max(-1.0, min(1.0, ret_pct / 4.5 + depth_imb * 0.55 + boost)), 2)
        if mood_score >= 0.18:
            mood_label = "BULLISH"
        elif mood_score <= -0.18:
            mood_label = "BEARISH"
        else:
            mood_label = "NEUTRAL"

        aligned = (
            (mood_label == "BULLISH" and direction == "LONG")
            or (mood_label == "BEARISH" and direction == "SHORT")
        )
        state = "arguing" if mood_label == "NEUTRAL" else "verdict"
        conf = min(92, max(40, int(round(55 + abs(mood_score) * 35))))
        return AgentResult(
            self.agent_id,
            state,
            conf,
            mood_label,
            f"{mood_label} ({mood_score:+.2f}) · {'WITH' if aligned else 'MIXED vs'} {direction}",
            {"moodScore": mood_score, "moodLabel": mood_label},
        )
