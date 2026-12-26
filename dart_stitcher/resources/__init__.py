from __future__ import annotations

import sys
from pathlib import Path


def resource_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "resources"
    return Path(__file__).resolve().parent


def icon_png() -> Path:
    return resource_root() / "icon.png"


def load_app_icon() -> object | None:
    path = icon_png()
    if not path.exists():
        return None
    import wx

    return wx.Icon(str(path), wx.BITMAP_TYPE_PNG)
