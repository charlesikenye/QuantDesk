"""Convex Cloud HTTP adapters for the Python FastAPI backend.

Uses CONVEX_URL (or VITE_CONVEX_URL) from os.environ (loaded automatically
from .env when present) to call Convex Cloud queries/mutations directly
over HTTPS with zero local SQLite.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

import httpx


def get_convex_url() -> str:
    return (
        os.environ.get("CONVEX_URL", "").strip()
        or os.environ.get("VITE_CONVEX_URL", "").strip()
    ).rstrip("/")


class ConvexCloudAdapter:
    """Async HTTPS adapter talking directly to Convex Cloud."""

    def __init__(self) -> None:
        self.url = get_convex_url()

    @property
    def enabled(self) -> bool:
        return bool(self.url and self.url.startswith("https://"))

    async def query(self, path: str, args: Optional[Dict[str, Any]] = None) -> Any:
        if not self.enabled:
            raise RuntimeError("CONVEX_URL is not configured.")
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                f"{self.url}/api/query",
                json={"path": path, "args": args or {}, "format": "json"},
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") != "success":
                raise RuntimeError(f"Convex query {path} failed: {data}")
            return data.get("value")

    async def mutation(self, path: str, args: Optional[Dict[str, Any]] = None) -> Any:
        if not self.enabled:
            raise RuntimeError("CONVEX_URL is not configured.")
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                f"{self.url}/api/mutation",
                json={"path": path, "args": args or {}, "format": "json"},
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") != "success":
                raise RuntimeError(f"Convex mutation {path} failed: {data}")
            return data.get("value")

    async def health(self) -> Dict[str, Any]:
        return await self.query("desk:healthCheck", {})

    async def log_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        if not self.enabled:
            return
        await self.mutation(
            "desk:insertEvent",
            {
                "eventType": event_type,
                "timestampUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "payloadJson": json.dumps(payload),
            },
        )


class ConvexSyncAdapter:
    """Synchronous HTTPS adapter matching CloudPostgresAdapter methods."""

    def __init__(self) -> None:
        self.url = get_convex_url()
        self._client: Optional[httpx.Client] = None

    @property
    def enabled(self) -> bool:
        return bool(self.url and self.url.startswith("https://"))

    def _http(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(timeout=10.0)
        return self._client

    def _call(self, endpoint: str, path: str, args: Optional[Dict[str, Any]] = None) -> Any:
        if not self.enabled:
            raise RuntimeError("CONVEX_URL is not configured.")
        resp = self._http().post(
            f"{self.url}/api/{endpoint}",
            json={"path": path, "args": args or {}, "format": "json"},
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("status") != "success":
            msg = data.get("errorMessage") or str(data)
            raise RuntimeError(f"Convex {endpoint} {path} failed: {msg}")
        return data.get("value")

    def query(self, path: str, args: Optional[Dict[str, Any]] = None) -> Any:
        return self._call("query", path, args)

    def mutation(self, path: str, args: Optional[Dict[str, Any]] = None) -> Any:
        return self._call("mutation", path, args)

    def ping(self) -> bool:
        self.query("desk:healthCheck", {})
        return True

    def log_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        self.mutation(
            "desk:insertEvent",
            {
                "eventType": str(event_type),
                "timestampUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "payloadJson": json.dumps(payload),
            },
        )

    def list_positions(self) -> List[Dict[str, Any]]:
        rows = self.query("desk:listPositions", {}) or []
        return list(rows)

    def list_trades(self, limit: int = 100) -> List[Dict[str, Any]]:
        rows = self.query("desk:listTrades", {"limit": int(limit)}) or []
        return list(rows)

    def load_bars(
        self, venue: str, symbol: str, interval: str = "15m", limit: int = 120
    ) -> List[Dict[str, Any]]:
        rows = (
            self.query(
                "desk:loadBars",
                {
                    "venue": str(venue),
                    "symbol": str(symbol),
                    "interval": str(interval),
                    "limit": int(limit),
                },
            )
            or []
        )
        return list(rows)

    def count_bars(self, venue: str, symbol: str) -> int:
        val = self.query("desk:countBars", {"venue": str(venue), "symbol": str(symbol)})
        return int(val or 0)

    def count_bars_batch(self, pairs: List[Tuple[str, str]]) -> Dict[Tuple[str, str], int]:
        if not pairs:
            return {}
        payload = [{"venue": str(v), "symbol": str(s)} for v, s in pairs]
        rows = self.query("desk:countBarsBatch", {"pairs": payload}) or []
        out: Dict[Tuple[str, str], int] = {}
        for item in rows:
            out[(str(item.get("venue", "")), str(item.get("symbol", "")))] = int(
                item.get("count", 0) or 0
            )
        return out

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
        normalized = []
        now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        for b in rows:
            normalized.append(
                {
                    "timestampUtc": str(b.get("timestamp_utc") or b.get("ts") or now_iso),
                    "open": float(b.get("open", 0.0)),
                    "high": float(b.get("high", 0.0)),
                    "low": float(b.get("low", 0.0)),
                    "close": float(b.get("close", 0.0)),
                    "volume": float(b.get("volume", 0.0)),
                }
            )
        self.mutation(
            "desk:upsertBars",
            {
                "venue": str(venue),
                "symbol": str(symbol),
                "interval": str(interval),
                "source": str(source),
                "rows": normalized,
            },
        )

    def list_trade_attribution(self, limit: int = 60) -> List[Dict[str, Any]]:
        rows = self.query("desk:listTradeAttribution", {"limit": int(limit)}) or []
        return list(rows)

    def save_simulation_run(self, result: Dict[str, Any]) -> None:
        run_id = str(result.get("runId") or f"tm-{uuid.uuid4().hex[:12]}")
        self.mutation(
            "desk:saveSimulationRun",
            {
                "runId": run_id,
                "symbol": str(result.get("symbol", "")),
                "venue": str(result.get("venue", "")),
                "iterations": int(result.get("iterations", 0)),
                "progressPct": int(round(float(result.get("progressPct", 0.0)))),
                "simConfidence": float(result.get("simConfidence", 0.0)),
                "winRatePct": float(result.get("winRatePct", 0.0)),
                "expectedR": float(result.get("expectedR", 0.0)),
                "p95DrawdownPct": float(result.get("p95DrawdownPct", 0.0)),
                "status": str(result.get("status", "COMPLETE")),
                "createdAtUtc": str(
                    result.get("updatedUtc")
                    or result.get("updatedAtUtc")
                    or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                ),
            },
        )
