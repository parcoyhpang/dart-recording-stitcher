#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then
  PYTHON="$(command -v python3)"
fi

APP_NAME="DART Recording Stitcher"
VERSION="$("$PYTHON" -c "from dart_stitcher import __version__; print(__version__)")"
DIST="$ROOT/dist"
BUILD="$ROOT/build"

echo "==> Building icons"
"$PYTHON" "$ROOT/scripts/build_icons.py"

echo "==> Installing packaging deps"
"$PYTHON" -m pip install -q -e .
"$PYTHON" -m pip install -q "pyinstaller>=6.0" "pillow>=10.0"

echo "==> PyInstaller (macOS app bundle)"
rm -rf "$BUILD" "$DIST/$APP_NAME" "$DIST/$APP_NAME.app"
"$PYTHON" -m PyInstaller \
  --noconfirm \
  --clean \
  --distpath "$DIST" \
  --workpath "$BUILD" \
  "$ROOT/packaging/dart_stitcher.spec"

APP="$DIST/$APP_NAME.app"
if [[ ! -d "$APP" ]]; then
  echo "Expected app bundle missing: $APP" >&2
  exit 1
fi

ARCH="$(uname -m)"
DMG_NAME="DART-Recording-Stitcher-${VERSION}-macos-${ARCH}.dmg"
DMG_PATH="$DIST/$DMG_NAME"
STAGE="$DIST/dmg-stage"
rm -rf "$STAGE" "$DMG_PATH"
mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"

echo "==> Creating DMG"
hdiutil create \
  -volname "$APP_NAME" \
  -srcfolder "$STAGE" \
  -ov \
  -format UDZO \
  "$DMG_PATH"
rm -rf "$STAGE"

echo
echo "Built:"
echo "  $APP"
echo "  $DMG_PATH"
echo
echo "Note: ffmpeg is not bundled. Install a build with FTR (ftr) decoder support."
