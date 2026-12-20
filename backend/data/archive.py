"""SQLite WAL bar archive with PyInstaller-safe writable data path resolution."""

import sqlite3
from pathlib import Path
from typing import Dict, List

from runtime.paths import get_writable_data_dir


class BarArchive:
    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = (
            Path(db_path)
            if db_path
            else get_writable_data_dir() / "bar_archive.sqlite"
        )
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode = WAL;")

    def init_schema(self, schema_path: str) -> None:
        sql = Path(schema_path).read_text(encoding="utf-8")
        self.conn.executescript(sql)

    def upsert_bars(
        self, venue: str, symbol: str, interval: str, bars: List[Dict], source: str
    ) -> None:
        with self.conn:
            for b in bars:
                self.conn.execute(
                    """
                    INSERT OR REPLACE INTO bars
                    (venue, symbol, interval, timestamp_utc, open, high, low, close, volume, source)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        venue,
                        symbol,
                        interval,
                        str(b["timestamp_utc"]),
                        b["open"],
                        b["high"],
                        b["low"],
                        b["close"],
                        b["volume"],
                        source,
                    ),
                )
