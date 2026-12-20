# QuantDesk — Local Windows Paper Trading Workstation

QuantDesk is a local-first, 8-agent paper trading workstation featuring **zero-hardcoding dynamic asset discovery** across Crypto Spot, Crypto Perp, Forex, Metals, US Equities, US Indices, and NSE Kenya (`get_full_dynamic_universe()`), session-aware ingestion (NSE EAT, US ET, FX/Metals 24/5, Crypto 24/7), a Stochastic(14,3,3) reversal engine aligned with BOSWaves, a deterministic 1% Risk Kernel, SQLite WAL archive, and a multi-panel React + WebSocket dashboard.

## One-Command Windows Build (`.exe` + WiX MSI)

Prerequisites on Windows 10 / 11 build machine:
- Python 3.11+
- Node.js 20+
- WiX Toolset v4 (`dotnet tool install --global wix`)

Run from the `QuantDesk/` root folder:

```bat
build_windows.bat
```

This builds:
1. `frontend\dist` (React dashboard)
2. `dist\QuantDesk.exe` (windowless standalone executable via `QuantDesk.spec`, bundling FastAPI, SQLite `schema.sql`, static `frontend/dist`, all agent/data/strategy submodules, and IANA `tzdata`)
3. `installer\QuantDesk.msi` (native Windows Installer wizard targeting `C:\Program Files\QuantDesk`)

## Runtime Behavior
- **Dynamic Port Binding**: Probes localhost starting at `8000` (`QUANTDESK_PORT`) and automatically picks the next free port if busy, waiting for socket readiness before opening the browser.
- **Writable Data Directory**: When frozen inside `C:\Program Files\QuantDesk`, SQLite WAL archive, dynamic universe cache (`dynamic_universe.json`), and NSE CSV drop cache are stored safely inside `%LOCALAPPDATA%\QuantDesk`.
- **Silent Auto-Launch**: Registers `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\QuantDesk` (`--background`) with zero console flicker and full uninstall cleanup.
