"""Persistent store for trades, positions, and events."""

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List


class StateStore:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def log_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        ts = datetime.now(timezone.utc).isoformat()
        with self.conn:
            self.conn.execute(
                "INSERT INTO events (timestamp_utc, event_type, payload) VALUES (?, ?, ?)",
                (ts, event_type, json.dumps(payload)),
            )

    def list_trades(self) -> List[Dict[str, Any]]:
        cur = self.conn.execute("SELECT * FROM trades ORDER BY recorded_at_utc DESC LIMIT 100")
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    def list_positions(self) -> List[Dict[str, Any]]:
        cur = self.conn.execute("SELECT * FROM positions ORDER BY opened_at_utc DESC")
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
