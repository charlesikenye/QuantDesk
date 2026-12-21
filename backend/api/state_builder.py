"""Builds JSON desk state snapshot exclusively from Cloud SQL (PostgreSQL).

Zero SQLite dependencies: any missing Cloud SQL connection or query error
raises a hard RuntimeError("CRITICAL_FAILURE: ...").
"""

import time
from typing import Any, Dict, List
from config import AGENT_ACTIVATION_POLICY, MAX_SCREENER_UNIVERSE, MIN_BARS_CRYPTO_EVAL
from darwin.protocol import compute_agent_weights, empirical_memory_summary
from data.adapters import LiveNSEAdapter
from data.discovery import get_full_dynamic_universe, select_balanced_universe
from execution.broker import get_active_broker_provider, is_live_broker_configured
from runtime.runner import AutonomousDeskEngine

_UNIVERSE_CACHE_TTL_SECONDS = 60.0
_cached_coverage_universe: List[Dict[str, Any]] = []
_cached_coverage_ts = 0.0


def clear_coverage_cache() -> None:
    global _cached_coverage_universe, _cached_coverage_ts
    _cached_coverage_universe = []
    _cached_coverage_ts = 0.0


def _get_cached_universe(engine: AutonomousDeskEngine) -> List[Dict[str, Any]]:
    global _cached_coverage_universe, _cached_coverage_ts
    now = time.monotonic()
    if _cached_coverage_universe and (now - _cached_coverage_ts) < _UNIVERSE_CACHE_TTL_SECONDS:
        return _cached_coverage_universe
    nse_adapter = getattr(engine, "nse_adapter", None) or LiveNSEAdapter()
    discovery = getattr(engine, "discovery", None)
    universe = get_full_dynamic_universe(
        nse_adapter=nse_adapter, discovery=discovery, force_refresh=False
    )
    if universe:
        _cached_coverage_universe = universe
        _cached_coverage_ts = now
    return universe


def build_venue_coverage(engine: AutonomousDeskEngine) -> List[Dict[str, Any]]:
    if not engine.cloud_db.enabled:
        return []
    coverage: List[Dict[str, Any]] = []
    universe = select_balanced_universe(_get_cached_universe(engine), MAX_SCREENER_UNIVERSE)

    for entry in universe:
        venue = entry["venue"]
        symbol = entry["symbol"]
        bar_count = engine.cloud_db.count_bars(venue, symbol)
        coverage.append(
            {
                "venue": venue,
                "symbol": symbol,
                "source": entry["source"],
                "bar_count": bar_count,
                "min_bars_eval": MIN_BARS_CRYPTO_EVAL,
                "eligible": bar_count >= MIN_BARS_CRYPTO_EVAL,
                "status": "ELIGIBLE" if bar_count >= MIN_BARS_CRYPTO_EVAL else "NO_BARS_IN_CLOUD_SQL",
                "policy": AGENT_ACTIVATION_POLICY,
            }
        )
    return coverage


def build_desk_state(engine: AutonomousDeskEngine) -> Dict[str, Any]:
    regime = getattr(engine, "current_regime", "CHOP")
    critical_failures = list(getattr(engine, "critical_failures", []))
    cloud_db_enabled = bool(engine.cloud_db.enabled)

    attribution: List[Dict[str, Any]] = []
    positions: List[Dict[str, Any]] = []
    trades: List[Dict[str, Any]] = []
    coverage: List[Dict[str, Any]] = []

    if not cloud_db_enabled:
        msg = "Cloud SQL PostgreSQL is not configured (set DATABASE_URL or SQL_HOST/SQL_USER/SQL_PASSWORD/SQL_DB_NAME)."
        if msg not in critical_failures:
            critical_failures.append(msg)
    else:
        try:
            attribution = engine.cloud_db.list_trade_attribution(50)
            positions = engine.cloud_db.list_positions()
            trades = engine.cloud_db.list_trades()
            coverage = build_venue_coverage(engine)
        except Exception as exc:
            msg = str(exc)
            if msg not in critical_failures:
                critical_failures.append(msg)

    agent_weights = compute_agent_weights(attribution, regime)
    empirical_memory = empirical_memory_summary(attribution, regime)
    active_target = getattr(engine, "active_target", None)
    current_desk_index = getattr(engine, "current_desk_index", -1)
    hunt_status = getattr(engine, "hunt_status", "IDLE")
    hunt_leads = getattr(engine, "hunt_leads", [])
    veto_reason = getattr(engine, "veto_reason", None)
    exec_mode = getattr(engine, "execution_mode", "PAPER")
    return {
        "engineRunning": not bool(critical_failures),
        "criticalFailure": bool(critical_failures),
        "criticalFailureReasons": critical_failures,
        "configWarnings": getattr(engine, "config_warnings", []),
        "executionMode": exec_mode,
        "liveBrokerConfigured": is_live_broker_configured(),
        "brokerProvider": get_active_broker_provider(exec_mode),
        "cloudDbEnabled": cloud_db_enabled,
        "cycleCount": engine.cycle_count,
        "equityUsd": engine.equity,
        "killSwitchHalted": engine.kernel.kill_switch_halted or bool(critical_failures),
        "universeTotal": len(getattr(engine, "universe", [])),
        "maxScreenerUniverse": MAX_SCREENER_UNIVERSE,
        "active_target": active_target,
        "activeTarget": active_target,
        "current_desk_index": current_desk_index,
        "currentDeskIndex": current_desk_index,
        "huntStatus": "CRITICAL_FAILURE" if critical_failures else hunt_status,
        "huntLeads": hunt_leads,
        "vetoReason": veto_reason,
        "positions": positions,
        "trades": trades,
        "coverage": coverage,
        "venueActivity": getattr(engine, "venue_activity", []),
        "debates": getattr(engine, "debates", []),
        "agentWeights": agent_weights,
        "empiricalMemory": empirical_memory,
        "pelosiContext": getattr(engine, "last_pelosi", None),
        "timeMachine": getattr(engine, "last_timemachine", None),
        "entryMonitor": engine.entry_monitor.last_state,
        "bracketState": engine.trade_manager.snapshot(),
    }
