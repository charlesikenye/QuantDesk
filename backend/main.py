"""QuantDesk Windows desktop entry point.

Binds cleanly to a free localhost port (preferring QUANTDESK_PORT / 8000),
waits for socket readiness before opening the browser, and handles frozen
PyInstaller (--noconsole) launches without crashing on closed stdout/stderr.
"""

import os
import socket
import sys
import threading
import time
import webbrowser

# Ensure backend directory is importable in both source and frozen builds
_BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

# PyInstaller --noconsole on Windows sets sys.stdout/stderr to None; redirect safely
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

import uvicorn
from api.server import app
from runtime.paths import get_writable_data_dir


def _pick_free_port(host: str, preferred: int, span: int = 20) -> int:
    for port in range(preferred, preferred + span):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host, port))
                return port
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def _wait_and_open_browser(host: str, port: int, timeout_s: float = 15.0) -> None:
    deadline = time.monotonic() + timeout_s
    url = f"http://{host}:{port}"
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.4)
            if sock.connect_ex((host, port)) == 0:
                webbrowser.open(url)
                return
        time.sleep(0.25)


def main() -> None:
    # Ensure writable runtime data dir exists (AppData\Local\QuantDesk when frozen)
    get_writable_data_dir()

    host = os.environ.get("QUANTDESK_HOST", "127.0.0.1")
    preferred_port = int(os.environ.get("QUANTDESK_PORT", "8000"))
    port = _pick_free_port(host, preferred_port)

    # Record active bound URL for desktop shortcuts / diagnostics
    try:
        (get_writable_data_dir() / "runtime.url").write_text(
            f"http://{host}:{port}", encoding="utf-8"
        )
    except Exception:
        pass

    is_bg = "--background" in sys.argv or os.environ.get("QUANTDESK_NO_BROWSER") == "1"
    if not is_bg:
        threading.Thread(
            target=_wait_and_open_browser, args=(host, port), daemon=True
        ).start()

    uvicorn.run(app, host=host, port=port, log_level="warning", access_log=False)


if __name__ == "__main__":
    main()
