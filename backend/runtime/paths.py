"""Runtime path resolution for both source dev and frozen PyInstaller (.exe) builds."""

import os
from pathlib import Path
import sys


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_bundle_root() -> Path:
    """Read-only root containing bundled frontend/dist and backend/database/schema.sql."""
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent.parent.parent


def is_cloud_mode() -> bool:
    return bool(
        os.environ.get("CLOUD_MODE", "").strip() in ("1", "true", "TRUE", "yes")
        or os.environ.get("VERCEL", "").strip() in ("1", "true", "TRUE")
        or os.environ.get("VERCEL_ENV", "").strip()
        or os.environ.get("AWS_LAMBDA_FUNCTION_NAME", "").strip()
        or os.environ.get("K_SERVICE", "").strip()
        or os.environ.get("DATABASE_URL", "").strip()
        or os.environ.get("SQL_HOST", "").strip()
        or os.environ.get("CONVEX_URL", "").strip()
        or os.environ.get("VITE_CONVEX_URL", "").strip()
    )


def get_writable_data_dir() -> Path:
    """Writable data directory for dynamic caches and local fallback state.

    In cloud deployments (stateless containers), uses /tmp/quantdesk (unless
    QUANTDESK_DATA_DIR is explicitly mounted). For frozen Windows executables,
    stores runtime data in %LOCALAPPDATA%\\QuantDesk.
    """
    env_dir = os.environ.get("QUANTDESK_DATA_DIR", "").strip()
    if env_dir:
        p = Path(env_dir)
    elif is_cloud_mode():
        p = Path("/tmp/quantdesk")
    elif is_frozen() and os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        p = Path(local_app) / "QuantDesk"
    elif is_frozen():
        p = Path.home() / ".quantdesk"
    else:
        p = Path(__file__).resolve().parent.parent.parent / "database"
    try:
        p.mkdir(parents=True, exist_ok=True)
        return p
    except OSError:
        fallback = Path("/tmp/quantdesk")
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def get_schema_path() -> Path:
    candidates = [
        get_bundle_root() / "backend" / "database" / "schema.sql",
        Path(__file__).resolve().parent.parent / "database" / "schema.sql",
    ]
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


def get_frontend_dist_path() -> Path:
    candidates = [
        get_bundle_root() / "frontend" / "dist",
        get_bundle_root() / "dist",
        Path(__file__).resolve().parent.parent.parent / "frontend" / "dist",
    ]
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


def get_cache_dir() -> Path:
    p = get_writable_data_dir() / "cache"
    p.mkdir(parents=True, exist_ok=True)
    return p
