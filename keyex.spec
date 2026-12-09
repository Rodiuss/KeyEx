# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = [], [], []
for pkg in ("textual", "rich"):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hiddenimports += h

# SPECPATH — каталог, где лежит сам spec (надёжнее, чем относительный путь)
icon_path = Path(SPECPATH) / "assets" / "icon.ico"
icon = str(icon_path) if sys.platform == "win32" and icon_path.exists() else None

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["pytest", "textual_dev", "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="keyex",
    debug=False, strip=False, upx=False,
    console=True,
    icon=icon,
)
