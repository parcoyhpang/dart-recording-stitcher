#!/usr/bin/env python3
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
RESOURCES = ROOT / "dart_stitcher" / "resources"
MASTER = ASSETS / "icon_master.png"

MAC_SIZES = {
    "icon_16x16.png": 16,
    "diana.k@example.org": 32,
    "icon_32x32.png": 32,
    "ivan.p@example.net": 64,
    "icon_128x128.png": 128,
    "wendy.h@example.net": 256,
    "icon_256x256.png": 256,
    "lyssa.c@example.com": 512,
    "icon_512x512.png": 512,
    "walt.e@example.net": 1024,
}

ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]


def _fit_square(img: Image.Image, size: int) -> Image.Image:
    rgba = img.convert("RGBA")
    return rgba.resize((size, size), Image.Resampling.LANCZOS)


def build() -> None:
    if not MASTER.exists():
        raise SystemExit(f"Missing master icon: {MASTER}")

    ASSETS.mkdir(parents=True, exist_ok=True)
    RESOURCES.mkdir(parents=True, exist_ok=True)

    master = Image.open(MASTER)
    icon_1024 = _fit_square(master, 1024)
    icon_1024.save(ASSETS / "icon.png", format="PNG")
    icon_1024.save(RESOURCES / "icon.png", format="PNG")
    _fit_square(master, 256).save(ASSETS / "icon_256.png", format="PNG")

    ico_images = [_fit_square(master, size) for size in ICO_SIZES]
    ico_images[-1].save(
        ASSETS / "icon.ico",
        format="ICO",
        sizes=[(size, size) for size in ICO_SIZES],
        append_images=ico_images[:-1],
    )

    if sys.platform == "darwin":
        iconset = ASSETS / "icon.iconset"
        if iconset.exists():
            shutil.rmtree(iconset)
        iconset.mkdir()
        for name, size in MAC_SIZES.items():
            path = iconset / name
            _fit_square(master, size).save(path, format="PNG", dpi=(72, 72))
            subprocess.run(
                ["sips", "-s", "dpiWidth", "72", "-s", "dpiHeight", "72", str(path)],
                check=True,
                capture_output=True,
            )
        icns = ASSETS / "icon.icns"
        subprocess.run(
            ["iconutil", "-c", "icns", str(iconset), "-o", str(icns)],
            check=True,
        )
        shutil.rmtree(iconset)
        print(f"wrote {icns}")
    else:
        print("skipping .icns (macOS iconutil only)")

    print(f"wrote {ASSETS / 'icon.png'}")
    print(f"wrote {ASSETS / 'icon.ico'}")
    print(f"wrote {RESOURCES / 'icon.png'}")


if __name__ == "__main__":
    build()
