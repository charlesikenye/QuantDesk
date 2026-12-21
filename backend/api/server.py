"""FastAPI app, REST endpoints, WebSocket bus, and static frontend serving."""

import asyncio
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Set
from fastapi import Body, FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from agents.pelosi import fetch_pelosi_context
from agents.timemachine import run_monte_carlo_replay
from api.state_builder import build_desk_state, clear_coverage_cache
from config import MAX_SCREENER_UNIVERSE
from data.discovery import select_balanced_universe
from data.session_clock import get_session_info
from database.cloud_db import is_cloud_mode
from execution.broker import get_active_broker_provider
from runtime.paths import get_frontend_dist_path
from runtime.runner import AutonomousDeskEngine
from strategies.boswaves_engine import build_screener_row, compute_boswaves_projection

app = FastAPI(title="QuantDesk Cloud API")

_raw_origins = os.environ.get("CORS_ALLOWED_ORIGINS", "")
_allowed_origins = [o.strip() for o in _raw_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins or ["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_origin_regex=r"^https://([a-z0-9-]+\.vercel\.app|[a-z0-9-]+\.run\.app)$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

_ws_clients: Set[WebSocket] = set()


async def _broadcast_ws(message: dict[str, Any]) -> None:
    stale: list[WebSocket] = []
    for ws in list(_ws_clients):
        try:
            await ws.send_json(message)
        except Exception:
            stale.append(ws)
    for ws in stale:
        _ws_clients.discard(ws)


engine = AutonomousDeskEngine(broadcast_fn=_broadcast_ws)
cloud_db = engine.cloud_db
entry_monitor = engine.entry_monitor
trade_manager = engine.trade_manager


def _verify_bearer_token(authorization: str | None) -> dict[str, Any]:
    """Verify Firebase ID token via firebase-admin when auth is enforced."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    token = authorization[len("Bearer ") :].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Empty Bearer token")
    try:
        import firebase_admin  # type: ignore
        from firebase_admin import auth as fb_auth  # type: ignore

        if not firebase_admin._apps:
            firebase_admin.initialize_app()
        return dict(fb_auth.verify_id_token(token))
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Invalid token ({type(exc).__name__})")


@app.on_event("startup")
async def _startup() -> None:
    if not os.environ.get("VERCEL"):
        asyncio.create_task(engine.background_loop())


@app.get("/api/state")
async def get_state():
    return build_desk_state(engine)


@app.get("/api/candles")
async def get_candles(
    venue: str = "", symbol: str = "", interval: str = "15m"
):
    if not venue or not symbol:
        raise HTTPException(status_code=400, detail="venue and symbol are required")
    bars = engine.load_bars(venue, symbol, interval)
    boswaves = compute_boswaves_projection(venue, symbol, interval, bars)
    return {"candles": bars, "boswaves": boswaves}


@app.get("/api/screener")
async def get_screener(interval: str = "15m", refresh: int = 0):
    if refresh:
        clear_coverage_cache()
        await engine.discovery.refresh(force=True)
        await engine.nse_adapter.sync_full_board()
    full_universe = engine.get_dynamic_universe()
    universe = select_balanced_universe(full_universe, MAX_SCREENER_UNIVERSE)

    rows = []
    by_venue: dict[str, int] = {}
    for entry in universe:
        v = str(entry.get("venue", "unknown"))
        by_venue[v] = by_venue.get(v, 0) + 1
        bars = engine.load_bars(entry["venue"], entry["symbol"], interval)
        sess = get_session_info(entry["venue"], has_bars=len(bars) > 0)
        row = build_screener_row(
            entry["venue"],
            entry["venue"],
            entry["symbol"],
            entry.get("name", entry["symbol"]),
            interval,
            bars,
            session_state=sess["sessionState"],
            spread_bps=float(entry.get("spread_bps", 2.0)),
        )
        row["sector"] = entry.get("sector", "")
        row["sessionWindow"] = sess["windowLabel"]
        row["sessionReason"] = sess["reason"]
        rows.append(row)
    rows.sort(
        key=lambda r: (bool(r.get("executable", False)), float(r.get("conviction", 0.0))),
        reverse=True,
    )
    return {
        "rows": rows,
        "byVenue": by_venue,
        "totalUniverse": len(full_universe),
        "maxScreenerUniverse": MAX_SCREENER_UNIVERSE,
        "capApplied": MAX_SCREENER_UNIVERSE > 0 and len(full_universe) > MAX_SCREENER_UNIVERSE,
        "interval": interval,
        "updatedUtc": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/cache/clear")
async def clear_cache():
    clear_coverage_cache()
    engine.discovery.clear_cache()
    await engine.discovery.refresh(force=True)
    await engine.nse_adapter.sync_full_board()
    full_universe = engine.get_dynamic_universe()
    by_venue: dict[str, int] = {}
    for it in full_universe:
        v = str(it.get("venue", "unknown"))
        by_venue[v] = by_venue.get(v, 0) + 1
    return {
        "ok": True,
        "totalUniverse": len(full_universe),
        "byVenue": by_venue,
    }


@app.post("/api/execution-mode")
async def set_execution_mode(payload: dict = Body(default={})):
    requested = str(payload.get("mode", "PAPER")).upper()
    engine.execution_mode = "LIVE" if requested == "LIVE" else "PAPER"
    return {"executionMode": engine.execution_mode, "state": build_desk_state(engine)}


@app.get("/api/trades")
async def get_trades():
    return {"positions": cloud_db.list_positions(), "trades": cloud_db.list_trades()}


@app.get("/api/universe")
async def get_universe(refresh: int = 0):
    if refresh:
        await engine.discovery.refresh(force=True)
        await engine.nse_adapter.sync_full_board()
    items = engine.get_dynamic_universe()
    by_venue: dict[str, int] = {}
    for it in items:
        v = str(it.get("venue", "unknown"))
        by_venue[v] = by_venue.get(v, 0) + 1
    return {"total": len(items), "byVenue": by_venue, "items": items}


@app.post("/api/probe")
async def run_probe():
    global_items = await engine.discovery.refresh(force=True)
    recs = await engine.nse_adapter.sync_full_board()
    return {
        "ok": True,
        "venues": len(engine.get_dynamic_universe()),
        "globalDiscoveredCount": len(global_items),
        "nseBoardCount": len(recs),
    }


@app.post("/api/cycle")
async def run_cycle():
    try:
        return await engine.run_cycle()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.get("/api/health")
async def health():
    return {
        "ok": True,
        "executionMode": engine.execution_mode,
        "brokerProvider": get_active_broker_provider(engine.execution_mode),
        "warnings": getattr(engine, "config_warnings", []),
        "cloudMode": is_cloud_mode(),
        "dbProvider": cloud_db.provider,
        "postgresConfigured": bool(cloud_db.dsn),
        "convexConfigured": bool(cloud_db.convex.enabled),
        "tsUtc": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/auth/me")
async def auth_me(authorization: str | None = Header(default=None)):
    decoded = _verify_bearer_token(authorization)
    return {
        "uid": decoded.get("uid"),
        "email": decoded.get("email"),
        "name": decoded.get("name"),
    }


@app.get("/api/tactical")
async def get_tactical():
    return {
        "pelosiContext": engine.last_pelosi,
        "timeMachine": engine.last_timemachine,
        "entryMonitor": entry_monitor.last_state,
        "bracketState": trade_manager.snapshot(),
    }


@app.get("/api/pelosi")
async def get_pelosi(venue: str = "us_equities", symbol: str = "", force: int = 0):
    if not symbol:
        return {"context": engine.last_pelosi}
    try:
        ctx = await fetch_pelosi_context(venue=venue, symbol=symbol, force=bool(force))
    except Exception:
        print("Pelosi feed unavailable — skipping optional context")
        ctx = {
            "symbol": symbol,
            "venue": venue,
            "status": "UNAVAILABLE_SKIPPED",
            "source": "PUBLIC_S3",
            "bias": "NEUTRAL",
            "netScoreDelta": 0.0,
            "summary": "Pelosi feed unavailable — skipping optional context.",
            "buyCount": 0,
            "sellCount": 0,
            "disclosures": [],
        }
    engine.last_pelosi = ctx
    return {"context": ctx}


@app.post("/api/timemachine/run")
async def run_timemachine(payload: dict = Body(default={})):
    venue = str(payload.get("venue", "")).strip()
    symbol = str(payload.get("symbol", "")).strip()
    side = "SHORT" if str(payload.get("side", "LONG")).upper() == "SHORT" else "LONG"
    interval = str(payload.get("interval", "15m")).strip() or "15m"
    iterations = int(payload.get("iterations", 10_000))
    if not venue or not symbol:
        raise HTTPException(status_code=400, detail="venue and symbol are required")

    try:
        bars = engine.load_bars(venue, symbol, interval)
        result = await run_monte_carlo_replay(
            venue=venue,
            symbol=symbol,
            side=side,
            bars=bars,
            iterations=iterations,
            on_progress=lambda prog: _broadcast_ws({"type": "SIMULATION_PROGRESS", "data": prog}),
        )
        engine.last_timemachine = result
        cloud_db.save_simulation_run(result)
        await _broadcast_ws({"type": "SIMULATION_PROGRESS", "data": result})
        return {"result": result}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.post("/api/kill-switch")
async def trigger_kill_switch(reason: str = "MANUAL_HALT"):
    engine.kernel.trigger_kill_switch(reason)
    return {"halted": True, "reason": reason}


@app.post("/api/reset-kill-switch")
async def reset_kill_switch(code: str = ""):
    ok, msg = engine.kernel.manual_reset_kill_switch(code)
    return {"ok": ok, "message": msg}


@app.websocket("/ws")
async def ws_desk(websocket: WebSocket):
    await websocket.accept()
    _ws_clients.add(websocket)
    try:
        await websocket.send_json({"type": "DESK_STATE", "data": build_desk_state(engine)})
        while True:
            await asyncio.sleep(5)
            await websocket.send_json({"type": "HEARTBEAT", "data": {"cycle": engine.cycle_count}})
    except WebSocketDisconnect:
        pass
    finally:
        _ws_clients.discard(websocket)


@app.websocket("/ws/l2/{venue}/{symbol}")
async def ws_l2(websocket: WebSocket, venue: str, symbol: str):
    await websocket.accept()
    try:
        while True:
            await websocket.send_json({"venue": venue, "symbol": symbol, "bids": [], "asks": []})
            await asyncio.sleep(1.5)
    except WebSocketDisconnect:
        pass


frontend_dist = get_frontend_dist_path()
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
