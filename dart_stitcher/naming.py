from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from .models import JobConfig, Segment

class FilenameParseError(ValueError):
    pass

def parse_recording_filename(path: Path, config: JobConfig) -> Segment:
    match = re.match(config.filename_regex, path.name, flags=re.IGNORECASE)
    if not match:
        timestamp = datetime.fromtimestamp(path.stat().st_mtime)
        return Segment(
            path=path,
            room="Unknown",
            started_at=timestamp,
            recording_id=path.stem,
            extension=path.suffix.lower(),
            parsed_name=False,
        )

    groups = match.groupdict()
    try:

        started_at = datetime.strptime(
            groups["date"] + groups["time"], "%Y%m%d%H%M"
        )
    except (KeyError, ValueError) as exc:
        raise FilenameParseError(f"Invalid DART date/time in {path.name}") from exc

    return Segment(
        path=path,
        room=groups.get("room", "Unknown"),
        started_at=started_at,
        recording_id=groups.get("id", path.stem),
        extension=f".{groups.get('ext', path.suffix.lstrip('.')).lower()}",
    )

def duplicate_key(segment: Segment) -> tuple[str, datetime, str]:
    return segment.room.lower(), segment.started_at, segment.recording_id.lower()
