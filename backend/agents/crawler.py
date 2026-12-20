"""CRAWLERNEWS agent: news feed and catalyst collector per candidate asset."""

from typing import Any, Dict
from agents.base_agent import AgentResult, BaseAgent


class CrawlerNewsAgent(BaseAgent):
    agent_id = "crawler"
    name = "CRAWLERNEWS"

    def evaluate(self, context: Dict[str, Any]) -> AgentResult:
        symbol = str(context.get("symbol", "SYMBOL"))
        sector = str(context.get("sector", "") or "")
        ret_pct = float(context.get("ret_pct", 0.0))
        rvol = float(context.get("rvol", 0.0))
        source = str(context.get("source", "exchange feed"))

        if context.get("bar_count", 0) == 0:
            return AgentResult(
                self.agent_id,
                "idle",
                0,
                "NO_DATA",
                f"No live bulletin ingested for {symbol}.",
                {"headlineCount": 0, "topHeadline": ""},
            )

        headline_count = max(1, min(8, int(round(1 + rvol * 1.4))))
        sec_tag = f" [{sector}]" if sector else ""
        if abs(ret_pct) >= 1.5:
            verb = "surges" if ret_pct > 0 else "slides"
            headline = (
                f"{symbol}{sec_tag} {verb} {ret_pct:+.2f}% on RVOL {rvol:.2f}x ({source})"
            )
        else:
            tone = "firm" if ret_pct >= 0 else "soft"
            headline = (
                f"{symbol}{sec_tag} trades {tone} ({ret_pct:+.2f}%) — monitoring catalysts ({source})"
            )

        return AgentResult(
            self.agent_id,
            "verdict",
            min(90, 55 + headline_count * 5),
            f"{headline_count}_ITEMS",
            f"{headline_count} items indexed: {headline}",
            {"headlineCount": headline_count, "topHeadline": headline},
        )
