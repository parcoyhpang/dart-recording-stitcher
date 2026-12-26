# DART Recording Stitcher

<p align="center">
  <img src="assets/icon_256.png" width="112" alt="DART Recording Stitcher icon">
</p>

<p align="center">
  <strong>Rebuild segmented DART/FTR court recordings on your machine. No uploads.</strong>
</p>

<p align="center">
  <a href="https://github.com/parcoyhpang/dart-recording-stitcher/releases"><img alt="Release" src="https://img.shields.io/github/v/release/parcoyhpang/dart-recording-stitcher?style=flat-square"></a>
  <img alt="Platforms" src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows-444?style=flat-square">
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green?style=flat-square"></a>
</p>

<p align="center">
  <img src="docs/screenshots/hero.png" alt="DART Recording Stitcher main window and Preferences" width="900">
</p>

Scan timestamped `.trm` / audio files, detect adjournment gaps, preview sections, and stitch
them with ffmpeg. Built for local court-recording workflows.

> [!IMPORTANT]
> Written mainly for personal use, so expect (tolerable) bugs. Apologies in advance ;)

> [!NOTE]
> This is an independent project. It is not affiliated with or endorsed by For The Record (FTR),
> the Hong Kong Judiciary, or any court. You are responsible for complying with the rules that
> govern your use of court recordings.

## Screenshots

<table>
  <tr>
    <td width="60%"><img src="docs/screenshots/main.png" alt="Main window with a scanned sample folder"></td>
    <td width="40%"><img src="docs/screenshots/about.png" alt="About window"></td>
  </tr>
  <tr>
    <td align="center"><sub>Scan &amp; preview: 10 segments from two courtrooms, grouped into 4 sections by gap</sub></td>
    <td align="center"><sub>About window</sub></td>
  </tr>
  <tr>
    <td colspan="2"><img src="docs/screenshots/preferences.png" alt="Preferences window" width="640"></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><sub>Preferences: input, sections, audio, output and advanced settings</sub></td>
  </tr>
</table>

Screenshots use synthetic sample data (sine-tone clips, not real hearings). Regenerate them with
`scripts/make_sample_data.sh` and `scripts/take_screenshots.py` (macOS).

## Download

Prebuilt apps (when a release is published):

| Platform | Artifact |
| --- | --- |
| **macOS** (Apple Silicon / Intel) | `DART-Recording-Stitcher-*-macos-*.dmg` |
| **Windows** (x64) | `DART-Recording-Stitcher-*-windows-x64.zip` |

Grab the latest build from [Releases](https://github.com/parcoyhpang/dart-recording-stitcher/releases)
(or build from source below).

**ffmpeg is required separately** — the app does not ship ffmpeg. You need a build whose
decoder list includes `ftr` (`FTR Voice`), typically FFmpeg 8.x.

## Features

- Native desktop UI with wxPython (menus, toolbar, Preferences, system Dark Mode)
- Local-only processing — audio and metadata never leave your machine
- Recursive folder / file scan with editable filename regex
- Section preview — exclude files, merge or split sections
- Gap handling — new section, drop gaps, or insert capped silence
- Output as MP3, WAV, FLAC, M4A/AAC, or Opus, with optional manifests
- Profiles for job settings (`default`, `archive-flac`, `listen-fast`)
- Background scan/stitch with live progress

## Requirements

- **App**: macOS 11+ or Windows 10/11
- **ffmpeg** with FTR decoder support
- **From source**: Python 3.11+ and wxPython 4.2+

### Install ffmpeg

macOS (Homebrew):

```bash
brew install ffmpeg
ffmpeg -decoders | grep ftr
```

Windows (winget):

```powershell
winget install Gyan.FFmpeg
ffmpeg -decoders | findstr ftr
```

If `ftr` is missing, install/upgrade to an FFmpeg 8.x build that includes FTR Voice.

## Quick start (prebuilt)

### macOS

1. Open the `.dmg` and drag **DART Recording Stitcher** into Applications
2. First launch: right-click → **Open** if Gatekeeper blocks an unsigned build
3. Confirm ffmpeg is on your `PATH` (or set the path in Preferences → Advanced)

### Windows

1. Unzip the portable folder
2. Run `DART Recording Stitcher.exe`
3. Install ffmpeg and ensure it is on `PATH` (or set it in Preferences → Advanced)

## Install from source

```bash
git clone https://github.com/parcoyhpang/dart-recording-stitcher.git
cd dart-recording-stitcher
python -m venv .venv
```

Activate:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Then:

```bash
python -m pip install -e .
python -m dart_stitcher
```

## Usage

1. **Add Folder…** or **Add Files…** — scan starts automatically
2. Open **Preferences…** (`⌘,` / `Ctrl+,`) for Input, Sections, Audio, Output, Advanced
3. Re-**Scan** after preference changes (`⌘R` / `Ctrl+R`)
4. Review the preview table; merge/split sections or uncheck files
5. **Stitch** — watch progress while ffmpeg writes outputs

Defaults: gaps over 15 minutes start a new section; existing MP3s are preferred over the
matching TRM; output is stereo 192 kbps MP3 with JSON/CSV manifests.

### Preferences

| Pane | Controls |
| --- | --- |
| **Input** | Extensions, ignore patterns, filename regex, MP3/TRM preference |
| **Sections** | Grouping, gap threshold / action, room or day splits |
| **Audio** | Channel mode, sample rate, loudness, fades, silence trim |
| **Output** | Format, directory, bitrates, manifests, parallelism |
| **Advanced** | ffmpeg/ffprobe paths, appearance, dry run |

### Filename recognition

```text
ROOM_YYYYMMDD-HHMM_HEXID.trm
ROOM_YYYYMMDD-HHMM_HEXID.mp3
```

Unrecognized files stay usable; they are marked `Unknown` and ordered by mtime.

## Build distributables

Packaging uses [PyInstaller](https://pyinstaller.org/). Icons are generated from
`assets/icon_master.png`.

```bash
python -m pip install -e ".[packaging]"
python scripts/build_icons.py
```

### macOS (`.app` + `.dmg`)

```bash
chmod +x scripts/build_macos.sh
./scripts/build_macos.sh
```

Outputs:

- `dist/DART Recording Stitcher.app`
- `dist/DART-Recording-Stitcher-<version>-macos-<arch>.dmg`

### Windows (portable zip)

In PowerShell:

```powershell
.\scripts\build_windows.ps1
```

Outputs:

- `dist\DART Recording Stitcher\DART Recording Stitcher.exe`
- `dist\DART-Recording-Stitcher-<version>-windows-x64.zip`

### CI releases

Pushing a version tag (`v0.1.0`) runs [.github/workflows/release.yml](.github/workflows/release.yml),
which builds macOS and Windows artifacts and attaches them to a GitHub Release.

```bash
git tag v0.1.0
git push origin v0.1.0
```

Unsigned builds may need a one-time Gatekeeper override on macOS. Code signing / notarization
are optional follow-ups if you distribute widely.

## Profiles and privacy

Profiles are JSON files in the OS app-config directory:

- macOS: `~/Library/Application Support/DART Recording Stitcher/profiles`
- Windows: `%APPDATA%\DART Recording Stitcher\profiles`

Processing is entirely local.

## Tests

```bash
python -m pip install -e ".[dev]"
pytest
```

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Bug reports

Include:

- Steps to reproduce, expected vs actual behaviour
- macOS / Windows version
- Python and ffmpeg versions (`ffmpeg -version`)
- Whether FTR decoding is available (`ffmpeg -decoders | grep ftr` / `findstr ftr`)

## License

MIT — see [LICENSE](LICENSE).

## Author

**Parco Y.H. Pang** — [parcoyhpang](https://github.com/parcoyhpang) · [parcopang.com](https://parcopang.com)

Built with ❤️ by a Hong Kong law student who is fed up with dealing the awful recording CDs from court.

---

Made for local court-recording workflows
