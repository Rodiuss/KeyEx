# -*- mode: python ; coding: utf-8 -*-
import sys
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = [], [], []
for pkg in ("textual", "rich"):          # Textual тащит CSS/данные — собираем целиком
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hiddenimports += h

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["pytest", "textual_dev", "tkinter"],   # dev-зависимости в сборку не нужны
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="keyex",
    debug=False, strip=False, upx=False,
    console=True,                                   # TUI: консоль обязательна
    icon="assets/icon.ico" if sys.platform == "win32" else None,
)
