"""Convex Cloud HTTP adapter for the Python FastAPI backend.

Uses CONVEX_URL from os.environ (loaded automatically from .env when present)
to call Convex Cloud queries/mutations directly over HTTPS with zero local SQLite.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, Optional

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
