"""Exclusive Cloud SQL (PostgreSQL) Repository — zero SQLite fallback.

Supports either DATABASE_URL or discrete SQL_HOST / SQL_USER / SQL_PASSWORD /
SQL_DB_NAME / SQL_PORT environment variables. Every missing config or database
error raises a hard RuntimeError("CRITICAL_FAILURE: ...") so the desk halts
immediately instead of silently running in a dud split-brain state.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus

from database.convex_client import ConvexSyncAdapter


def is_cloud_mode() -> bool:
    return True


def get_postgres_dsn() -> Optional[str]:
    """Return a libpq/psycopg PostgreSQL DSN from os.environ, or None if unset."""
    direct = os.environ.get("DATABASE_URL", "").strip()
    if direct:
        return direct
    host = os.environ.get("SQL_HOST", "").strip()
    user = os.environ.get("SQL_USER", "").strip()
    password = os.environ.get("SQL_PASSWORD", "").strip()
    dbname = os.environ.get("SQL_DB_NAME", "").strip()
    port = os.environ.get("SQL_PORT", "5432").strip()
    if not (host and user and dbname):
        return None
    if host.startswith("/"):
        return f"postgresql://{quote_plus(user)}:{quote_plus(password)}@/{dbname}?host={host}"
    return f"postgresql://{quote_plus(user)}:{quote_plus(password)}@{host}:{port}/{dbname}"


class CloudPostgresAdapter:
    """Cloud persistence adapter supporting PostgreSQL and Convex Cloud."""

    def __init__(self) -> None:
        self.dsn = get_postgres_dsn()
        self._psycopg: Any = None
        self.convex = ConvexSyncAdapter()

    @property
    def provider(self) -> str:
        if self.dsn:
            return "postgres"
        if self.convex.enabled:
            return "convex"
        return "none"

    @property
    def enabled(self) -> bool:
        return bool(self.dsn or self.convex.enabled)

    def _use_convex(self) -> bool:
        return not self.dsn and self.convex.enabled

    def _connect(self):
        if not self.dsn:
            raise RuntimeError(
                "CRITICAL_FAILURE: Cloud SQL PostgreSQL DSN is not set in os.environ "
                "(provide DATABASE_URL or SQL_HOST/SQL_USER/SQL_PASSWORD/SQL_DB_NAME)."
            )
        if self._psycopg is None:
            import psycopg  # type: ignore

            self._psycopg = psycopg
        return self._psycopg.connect(self.dsn, connect_timeout=5)

    def ping(self) -> bool:
        if self._use_convex():
            return self.convex.ping()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        return True

    def log_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        if self._use_convex():
            self.convex.log_event(event_type, payload)
            return
        now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO desk_events (timestamp_utc, event_type, payload)
                    VALUES (%s, %s, %s::jsonb)
                    """,
                    (now_iso, str(event_type), json.dumps(payload)),
                )
            conn.commit()

    def list_positions(self) -> List[Dict[str, Any]]:
        if self._use_convex():
            return self.convex.list_positions()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT position_id, venue, symbol, side, quantity, entry_price,
                           mark_price, stop_price, target_price, unrealized_pnl_usd,
                           bracket_status, opened_at_utc
                    FROM positions
                    ORDER BY opened_at_utc DESC
                    """
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def list_trades(self, limit: int = 100) -> List[Dict[str, Any]]:
        if self._use_convex():
            return self.convex.list_trades(limit)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT trade_id, strategy_id, variant, symbol, side, qty,
                           entry_price, exit_price, net_pnl_usd, stressed_net_pnl_usd,
                           exit_reason, recorded_at_utc
                    FROM trades
                    ORDER BY recorded_at_utc DESC
                    LIMIT %s
                    """,
                    (int(limit),),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def load_bars(self, venue: str, symbol: str, interval: str = "15m", limit: int = 120) -> List[Dict[str, Any]]:
        if self._use_convex():
            return self.convex.load_bars(venue, symbol, interval, limit)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT timestamp_utc, open, high, low, close, volume, source
                    FROM bars
                    WHERE venue = %s AND symbol = %s AND interval = %s
                    ORDER BY timestamp_utc ASC
                    LIMIT %s
                    """,
                    (str(venue), str(symbol), str(interval), int(limit)),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def count_bars(self, venue: str, symbol: str) -> int:
        if self._use_convex():
            return self.convex.count_bars(venue, symbol)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT COUNT(*) FROM bars WHERE venue = %s AND symbol = %s",
                    (str(venue), str(symbol)),
                )
                row = cur.fetchone()
                return int(row[0]) if row else 0

    def count_bars_batch(self, pairs: List[Tuple[str, str]]) -> Dict[Tuple[str, str], int]:
        if not pairs:
            return {}
        if self._use_convex():
            return self.convex.count_bars_batch(pairs)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT venue, symbol, COUNT(*) FROM bars GROUP BY venue, symbol")
                return {(str(r[0]), str(r[1])): int(r[2]) for r in cur.fetchall()}

    def upsert_bars(
        self,
        venue: str,
        symbol: str,
        interval: str,
        rows: List[Dict[str, Any]],
        source: str,
    ) -> None:
        if not rows:
            return
        if self._use_convex():
            self.convex.upsert_bars(venue, symbol, interval, rows, source)
            return
        with self._connect() as conn:
            with conn.cursor() as cur:
                for b in rows:
                    cur.execute(
                        """
                        INSERT INTO bars (venue, symbol, interval, timestamp_utc, open, high, low, close, volume, source)
                        SELECT %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                        WHERE NOT EXISTS (
                          SELECT 1 FROM bars
                          WHERE venue = %s AND symbol = %s AND interval = %s AND timestamp_utc = %s
                        )
                        """,
                        (
                            str(venue),
                            str(symbol),
                            str(interval),
                            str(b.get("timestamp_utc") or b.get("ts") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
                            float(b.get("open", 0.0)),
                            float(b.get("high", 0.0)),
                            float(b.get("low", 0.0)),
                            float(b.get("close", 0.0)),
                            float(b.get("volume", 0.0)),
                            str(source),
                            str(venue),
                            str(symbol),
                            str(interval),
                            str(b.get("timestamp_utc") or b.get("ts") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
                        ),
                    )
            conn.commit()

    def list_trade_attribution(self, limit: int = 60) -> List[Dict[str, Any]]:
        if self._use_convex():
            return self.convex.list_trade_attribution(limit)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT trade_id, symbol, venue, strategy_id, strategy_variant,
                           signal_factor, market_regime, entry_reason, outcome,
                           net_pnl_usd, winning_factors, losing_factors, recorded_at_utc
                    FROM trade_attribution
                    ORDER BY id DESC
                    LIMIT %s
                    """,
                    (int(limit),),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def save_simulation_run(self, result: Dict[str, Any]) -> None:
        if self._use_convex():
            self.convex.save_simulation_run(result)
            return
        run_id = str(result.get("runId") or f"tm-{uuid.uuid4().hex[:12]}")
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO simulation_runs
                      (run_id, symbol, venue, iterations, progress_pct, sim_confidence,
                       win_rate_pct, expected_r, p95_drawdown_pct, status, created_at_utc)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (run_id) DO UPDATE SET
                      progress_pct = EXCLUDED.progress_pct,
                      sim_confidence = EXCLUDED.sim_confidence,
                      win_rate_pct = EXCLUDED.win_rate_pct,
                      expected_r = EXCLUDED.expected_r,
                      p95_drawdown_pct = EXCLUDED.p95_drawdown_pct,
                      status = EXCLUDED.status
                    """,
                    (
                        run_id,
                        str(result.get("symbol", "")),
                        str(result.get("venue", "")),
                        int(result.get("iterations", 0)),
                        int(round(float(result.get("progressPct", 0.0)))),
                        float(result.get("simConfidence", 0.0)),
                        float(result.get("winRatePct", 0.0)),
                        float(result.get("expectedR", 0.0)),
                        float(result.get("p95DrawdownPct", 0.0)),
                        str(result.get("status", "COMPLETE")),
                        str(result.get("updatedUtc") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
                    ),
                )
            conn.commit()
