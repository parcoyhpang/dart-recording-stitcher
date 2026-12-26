from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .models import JobConfig

APP_NAME = "DART Recording Stitcher"

def config_directory() -> Path:
    if sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / APP_NAME
    elif sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        path = Path(base) / APP_NAME
    else:
        path = Path.home() / ".config" / "dart-recording-stitcher"
    path.mkdir(parents=True, exist_ok=True)
    return path

class ProfileStore:
    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory or config_directory() / "profiles"
        self.directory.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _safe_name(name: str) -> str:
        safe = "".join(char for char in name if char.isalnum() or char in "-_ ").strip()
        return safe or "default"

    def names(self) -> list[str]:
        return sorted(path.stem for path in self.directory.glob("*.json"))

    def save(self, name: str, config: JobConfig) -> Path:
        path = self.directory / f"{self._safe_name(name)}.json"
        path.write_text(json.dumps(config.to_dict(), indent=2), encoding="utf-8")
        return path

    def load(self, name: str) -> JobConfig:
        path = self.directory / f"{self._safe_name(name)}.json"
        if not path.exists():
            return JobConfig()
        return JobConfig.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def delete(self, name: str) -> None:
        path = self.directory / f"{self._safe_name(name)}.json"
        path.unlink(missing_ok=True)

    def ensure_defaults(self) -> None:
        if "default" not in self.names():
            self.save("default", JobConfig())

        archive = JobConfig(
            output_format="flac",
            sample_rate=48000,
            channel_mode="keep",
            filename_template=(
                "{room}_{date}_section-{section_index:02d}_{start_hhmm}-{end_hhmm}.{ext}"
            ),
        )
        if "archive-flac" not in self.names():
            self.save("archive-flac", archive)

        listen = JobConfig(
            output_format="mp3",
            mp3_bitrate="128k",
            channel_mode="stereo",
            normalize_loudness=True,
        )
        if "listen-fast" not in self.names():
            self.save("listen-fast", listen)
