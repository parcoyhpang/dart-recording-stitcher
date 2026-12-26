# Requires Windows + Python 3.11+ with wxPython installed.
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

$Python = if (Test-Path "$Root\.venv\Scripts\python.exe") {
    "$Root\.venv\Scripts\python.exe"
} else {
    "python"
}

$AppName = "DART Recording Stitcher"
$Version = & $Python -c "from dart_stitcher import __version__; print(__version__)"
$Dist = Join-Path $Root "dist"
$Build = Join-Path $Root "build"

Write-Host "==> Building icons"
& $Python "$Root\scripts\build_icons.py"

Write-Host "==> Installing packaging deps"
& $Python -m pip install -q -e .
& $Python -m pip install -q pyinstaller pillow

Write-Host "==> PyInstaller (Windows)"
if (Test-Path $Build) { Remove-Item -Recurse -Force $Build }
$AppDist = Join-Path $Dist $AppName
if (Test-Path $AppDist) { Remove-Item -Recurse -Force $AppDist }

& $Python -m PyInstaller `
  --noconfirm `
  --clean `
  --distpath $Dist `
  --workpath $Build `
  "$Root\packaging\dart_stitcher.spec"

$ZipName = "DART-Recording-Stitcher-$Version-windows-x64.zip"
$ZipPath = Join-Path $Dist $ZipName
if (Test-Path $ZipPath) { Remove-Item -Force $ZipPath }

Write-Host "==> Zipping portable folder"
Compress-Archive -Path $AppDist -DestinationPath $ZipPath

Write-Host ""
Write-Host "Built:"
Write-Host "  $AppDist\$AppName.exe"
Write-Host "  $ZipPath"
Write-Host ""
Write-Host "Note: ffmpeg is not bundled. Install a build with FTR (ftr) decoder support."
