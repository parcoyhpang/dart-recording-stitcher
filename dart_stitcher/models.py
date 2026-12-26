from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

@dataclass(slots=True)
class Segment:
    path: Path
    room: str
    started_at: datetime
    recording_id: str
    extension: str
    duration_seconds: float | None = None
    channels: int | None = None
    sample_rate: int | None = None
    included: bool = True
    parsed_name: bool = True
    section_id: int = 0
    gap_after_seconds: float | None = None

    @property
    def ended_at(self) -> datetime | None:
        if self.duration_seconds is None:
            return None
        from datetime import timedelta

        return self.started_at + timedelta(seconds=self.duration_seconds)

@dataclass(slots=True)
class Section:
    section_id: int
    room: str
    segments: list[Segment] = field(default_factory=list)

    @property
    def started_at(self) -> datetime:
        return self.segments[0].started_at

    @property
    def ended_at(self) -> datetime:
        return self.segments[-1].ended_at or self.segments[-1].started_at

    @property
    def duration_seconds(self) -> float:
        return sum(segment.duration_seconds or 0 for segment in self.segments)

@dataclass(slots=True)
class JobConfig:
    recursive_scan: bool = True
    accepted_extensions: list[str] = field(
        default_factory=lambda: [".trm", ".mp3", ".wav", ".flac", ".m4a", ".ogg"]
    )
    duplicate_preference: str = "mp3"
    ignore_patterns: list[str] = field(default_factory=lambda: [".*", "~*"])
    minimum_file_size: int = 1
    filename_regex: str = (
        r"^(?P<room>.+)_(?P<date>\d{8})-(?P<time>\d{4})_"
        r"(?P<id>[0-9a-fA-F]+)\.(?P<ext>trm|mp3|wav|flac|m4a|ogg)$"
    )

    output_grouping: str = "section"
    emit_sections: bool = True
    emit_day_rollups: bool = False
    emit_whole_rollup: bool = False
    gap_threshold_minutes: float = 15.0
    gap_action: str = "new_section"
    silence_cap_minutes: float = 180.0
    split_on_room_change: bool = True
    split_on_day_change: bool = True
    max_section_minutes: float = 0.0

    channel_mode: str = "stereo"
    selected_channels: list[int] = field(default_factory=list)
    channel_gains_db: dict[str, float] = field(default_factory=dict)
    sample_rate: int = 44100
    wav_bit_depth: int = 16
    normalize_loudness: bool = False
    loudness_lufs: float = -16.0
    high_pass_hz: float = 0.0
    fade_in_ms: int = 0
    fade_out_ms: int = 0
    trim_silence: bool = False
    silence_threshold_db: float = -50.0
    silence_min_duration: float = 0.5

    output_format: str = "mp3"
    mp3_bitrate: str = "192k"
    mp3_vbr_quality: int = 2
    use_mp3_vbr: bool = False
    aac_bitrate: str = "192k"
    opus_bitrate: str = "96k"
    output_directory: str = ""
    filename_template: str = (
        "{room}_{date}_section-{section_index:02d}_{start_hhmm}-{end_hhmm}.{ext}"
    )
    overwrite_policy: str = "suffix"
    keep_temporary_files: bool = False
    parallel_jobs: int = 1
    write_json_manifest: bool = True
    write_csv_manifest: bool = True
    write_log: bool = True

    ffmpeg_path: str = "ffmpeg"
    ffprobe_path: str = "ffprobe"
    temp_directory: str = ""
    theme: str = "system"
    dry_run: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> JobConfig:
        known = cls.__dataclass_fields__
        return cls(**{key: value for key, value in data.items() if key in known})

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.gap_threshold_minutes < 0:
            errors.append("Gap threshold cannot be negative.")
        if self.parallel_jobs < 1 or self.parallel_jobs > 8:
            errors.append("Parallel jobs must be between 1 and 8.")
        if self.sample_rate not in {0, 22050, 24000, 44100, 48000, 96000}:
            errors.append("Unsupported sample rate.")
        if self.output_format not in {"mp3", "wav", "flac", "m4a", "opus"}:
            errors.append("Unsupported output format.")
        if not self.filename_template:
            errors.append("Filename template cannot be empty.")
        return errors
