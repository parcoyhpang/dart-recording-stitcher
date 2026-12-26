# -*- mode: python ; coding: utf-8 -*-
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
RESOURCES = ROOT / "dart_stitcher" / "resources"
ASSETS = ROOT / "assets"

APP_NAME = "DART Recording Stitcher"
ENTRY = str(ROOT / "packaging" / "run_app.py")

datas = [(str(RESOURCES), "resources")]

if sys.platform == "darwin":
    icon = str(ASSETS / "icon.icns")
elif sys.platform == "win32":
    icon = str(ASSETS / "icon.ico")
else:
    icon = str(ASSETS / "icon.png")

a = Analysis(
    [ENTRY],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "wx.lib.scrolledpanel",
        "wx.grid",
        "wx.adv",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "numpy",
        "PIL",
        "Pillow",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=sys.platform == "darwin",
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon if Path(icon).exists() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name=f"{APP_NAME}.app",
        icon=icon if Path(icon).exists() else None,
        bundle_identifier="com.parcoyhpang.dart-recording-stitcher",
        info_plist={
            "CFBundleName": APP_NAME,
            "CFBundleDisplayName": APP_NAME,
            "CFBundleShortVersionString": "0.1.0",
            "CFBundleVersion": "0.1.0",
            "NSHighResolutionCapable": True,
            "NSRequiresAquaSystemAppearance": False,
            "LSMinimumSystemVersion": "11.0",
        },
    )
