# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for QuantDesk standalone Windows desktop executable (.exe)."""

import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

project_root = os.path.abspath(os.path.dirname(SPEC))
backend_dir = os.path.join(project_root, "backend")
frontend_dist = os.path.join(project_root, "frontend", "dist")
schema_sql = os.path.join(backend_dir, "database", "schema.sql")

datas = []
if os.path.exists(frontend_dist):
    datas.append((frontend_dist, os.path.join("frontend", "dist")))
if os.path.exists(schema_sql):
    datas.append((schema_sql, os.path.join("backend", "database")))

# Bundle IANA timezone database so ZoneInfo("Africa/Nairobi") / ZoneInfo("America/New_York")
# work reliably on Windows without system tzdata.
try:
    datas += collect_data_files("tzdata")
except Exception:
    pass

hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "tzdata",
]
for pkg in ("agents", "api", "darwin", "data", "database", "execution", "runtime", "strategies"):
    hiddenimports.append(pkg)
    try:
        hiddenimports += collect_submodules(pkg)
    except Exception:
        pass

a = Analysis(
    [os.path.join(backend_dir, "main.py")],
    pathex=[backend_dir],
    binaries=[],
    datas=datas,
    hiddenimports=sorted(set(hiddenimports)),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "pytest"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="QuantDesk",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
