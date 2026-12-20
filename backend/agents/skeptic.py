"""VETASKS AI (Skeptic) agent: debates competing strategies and enforces R:R, liquidity & spread checks."""

from typing import Any, Dict, List
from agents.base_agent import AgentResult, BaseAgent


class SkepticAgent(BaseAgent):
    agent_id = "skeptic"
    name = "VETASKS AI"

    def evaluate(self, context: Dict[str, Any]) -> AgentResult:
        rr = float(context.get("rr", 2.0))
        eligible = bool(context.get("eligible", True))
        symbol = context.get("symbol", "SYMBOL")
        regime = context.get("regime", "CHOP")
        turnover_usd = float(context.get("turnover_usd", 50_000.0))
        min_turnover_usd = float(context.get("min_turnover_usd", 500.0))
        spread_bps = float(context.get("spread_bps", 2.0))
        max_spread_bps = float(context.get("max_spread_bps", 65.0))
        evaluations: List[Dict[str, Any]] = context.get("evaluations", [])
        stoch = context.get("stochastic") or {}
        stoch_dont_enter = bool(stoch.get("dontEnterYet", False))
        stoch_signal = str(stoch.get("signal", "NEUTRAL"))
        stoch_k = stoch.get("k", 0)
        stoch_d = stoch.get("d", 0)

        if not eligible:
            return AgentResult(
                self.agent_id,
                "vetoed",
                20,
                "VETO",
                f"VETO: {symbol} session closed or NO_DATA — refusing synthetic fallback.",
                {},
            )

        debate_note = ""
        if evaluations:
            winner = evaluations[0]
            breakout = next((e for e in evaluations if e["variantKey"] == "BREAKOUT"), None)
            if breakout and winner["variantKey"] != "BREAKOUT":
                debate_note = (
                    f"Breakout underperformed on {symbol} in {regime} regime "
                    f"({breakout['adjustedConfidence']}%); switching to "
                    f"{winner['label']} ({winner['adjustedConfidence']}%). "
                )
            else:
                debate_note = f"Selected {winner['label']} ({winner['adjustedConfidence']}%). "

        if stoch_dont_enter:
            return AgentResult(
                self.agent_id,
                "vetoed",
                24,
                "VETO",
                f"{debate_note}VETO (STOCH HOLD): {symbol} pinned {stoch_signal} ({stoch_k}/{stoch_d}) — waiting for exit + crossover.",
                {"stoch_signal": stoch_signal, "k": stoch_k, "d": stoch_d},
            )
        if turnover_usd < min_turnover_usd:
            return AgentResult(
                self.agent_id,
                "vetoed",
                28,
                "VETO",
                f"{debate_note}LIQUIDITY veto: turnover ${turnover_usd:,.0f} < ${min_turnover_usd:,.0f} floor.",
                {"turnover_usd": turnover_usd},
            )
        if spread_bps > max_spread_bps:
            return AgentResult(
                self.agent_id,
                "vetoed",
                28,
                "VETO",
                f"{debate_note}SPREAD veto: {spread_bps:.1f} bps > {max_spread_bps:.1f} bps cap.",
                {"spread_bps": spread_bps},
            )
        if rr < 1.75:
            return AgentResult(
                self.agent_id,
                "vetoed",
                30,
                "VETO",
                f"{debate_note}R:R {rr:.2f} < 1.75 hurdle after fee/slippage stress.",
                {"rr": rr},
            )
        return AgentResult(
            self.agent_id,
            "verdict",
            86,
            "PASS",
            f"{debate_note}TP2 R:R {rr:.2f} · Stoch {stoch_k}/{stoch_d} ({stoch_signal}) · liq ${turnover_usd:,.0f} passed.",
            {"rr": rr, "stoch_signal": stoch_signal},
        )
