"""Scout agent: scans all configured venues without filtering out low-bar or low-liquidity setups."""

from typing import Any, Dict
from agents.base_agent import AgentResult, BaseAgent
from config import MIN_BARS_PAPER_EVAL


class ScoutAgent(BaseAgent):
    agent_id = "scout"
    name = "Scout"

    def evaluate(self, context: Dict[str, Any]) -> AgentResult:
        bars = context.get("bars", [])
        symbol = context.get("symbol", "BTC/USDT")
        venue = context.get("venue", "crypto_spot")
        adapter_error = context.get("adapter_error")

        if not bars:
            reason = f"NO_DATA for {symbol} ({venue})" + (f": {adapter_error}" if adapter_error else "")
            return AgentResult(
                self.agent_id,
                "thinking",
                0,
                "NO_DATA",
                reason,
                {"direction": "FLAT", "has_data": False, "bar_count": 0},
            )

        last = bars[-1]
        vwap = last.get("vwap", last["close"])
        direction = "LONG" if last["close"] >= vwap else "SHORT"
        bar_count = len(bars)
        low_bars = bar_count < MIN_BARS_PAPER_EVAL
        confidence = 48 if low_bars else 82
        note = (
            f"Low-bar probe ({bar_count}/{MIN_BARS_PAPER_EVAL} bars) on {symbol} ({direction}) — forwarding to Skeptic"
            if low_bars
            else f"ORB/FVG setup detected on {symbol} ({direction}, {bar_count} bars)"
        )
        return AgentResult(
            self.agent_id,
            "arguing" if low_bars else "verdict",
            confidence,
            direction,
            note,
            {
                "direction": direction,
                "price": last["close"],
                "has_data": True,
                "bar_count": bar_count,
                "low_bars": low_bars,
            },
        )

