from __future__ import annotations

import fnmatch
from collections.abc import Callable, Iterable
from datetime import timedelta
from pathlib import Path

from .models import JobConfig, Section, Segment
from .naming import duplicate_key, parse_recording_filename

ProbeFunction = Callable[[Path], tuple[float | None, int | None, int | None]]

def discover_files(paths: Iterable[Path], config: JobConfig) -> list[Path]:
    extensions = {extension.lower() for extension in config.accepted_extensions}
    discovered: set[Path] = set()
    for raw_path in paths:
        path = raw_path.expanduser().resolve()
        candidates = (
            path.rglob("*")
            if path.is_dir() and config.recursive_scan
            else path.glob("*")
            if path.is_dir()
            else [path]
        )
        for candidate in candidates:
            if not candidate.is_file() or candidate.suffix.lower() not in extensions:
                continue
            if candidate.stat().st_size < config.minimum_file_size:
                continue
            if any(fnmatch.fnmatch(candidate.name, pattern) for pattern in config.ignore_patterns):
                continue
            discovered.add(candidate)
    return sorted(discovered)

def _deduplicate(segments: list[Segment], preference: str) -> list[Segment]:
    if preference == "error":
        return segments
    priority = {
        "mp3": {".mp3": 0, ".trm": 1},
        "trm": {".trm": 0, ".mp3": 1},
    }.get(preference, {})
    selected: dict[tuple[str, object, str], Segment] = {}
    for segment in sorted(segments, key=lambda item: priority.get(item.extension, 2)):
        selected.setdefault(duplicate_key(segment), segment)
    return list(selected.values())

def scan_recordings(
    paths: Iterable[Path],
    config: JobConfig,
    probe: ProbeFunction | None = None,
    on_progress: Callable[[int, int, str], None] | None = None,
) -> list[Segment]:
    segments = [parse_recording_filename(path, config) for path in discover_files(paths, config)]
    segments = _deduplicate(segments, config.duplicate_preference)
    segments.sort(key=lambda item: (item.room.lower(), item.started_at, item.recording_id))
    if probe:
        total = len(segments)
        for index, segment in enumerate(segments, start=1):
            if on_progress:
                on_progress(index, total, segment.path.name)
            duration, channels, sample_rate = probe(segment.path)
            segment.duration_seconds = duration
            segment.channels = channels
            segment.sample_rate = sample_rate
    calculate_gaps(segments)
    return segments

def calculate_gaps(segments: list[Segment]) -> None:
    for index, segment in enumerate(segments):
        segment.gap_after_seconds = None
        if index + 1 >= len(segments):
            continue
        next_segment = segments[index + 1]
        if segment.room != next_segment.room:
            continue
        reference = segment.ended_at or segment.started_at
        segment.gap_after_seconds = (next_segment.started_at - reference).total_seconds()

def build_sections(segments: Iterable[Segment], config: JobConfig) -> list[Section]:
    included = sorted(
        (segment for segment in segments if segment.included),
        key=lambda item: (item.room.lower(), item.started_at, item.recording_id),
    )
    sections: list[Section] = []
    current: Section | None = None
    threshold = timedelta(minutes=config.gap_threshold_minutes)

    for segment in included:
        should_break = current is None
        if current is not None:
            previous = current.segments[-1]
            previous_end = previous.ended_at or previous.started_at
            elapsed = segment.started_at - previous_end
            section_elapsed = segment.started_at - current.started_at

            should_break = (
                (config.split_on_room_change and segment.room != previous.room)
                or (
                    config.split_on_day_change
                    and segment.started_at.date() != previous.started_at.date()
                )
                or (config.gap_action == "new_section" and elapsed > threshold)
                or (
                    config.max_section_minutes > 0
                    and section_elapsed > timedelta(minutes=config.max_section_minutes)
                )
            )

        if should_break:
            current = Section(
                section_id=len(sections) + 1,
                room=segment.room,
                segments=[],
            )
            sections.append(current)
        assert current is not None
        segment.section_id = current.section_id
        current.segments.append(segment)

    calculate_gaps(included)
    return sections

def merge_sections(sections: list[Section], first_index: int) -> list[Section]:
    if first_index < 0 or first_index + 1 >= len(sections):
        return sections
    sections[first_index].segments.extend(sections[first_index + 1].segments)
    del sections[first_index + 1]
    return _renumber(sections)

def split_section(sections: list[Section], section_index: int, segment_index: int) -> list[Section]:
    if section_index < 0 or section_index >= len(sections):
        return sections
    section = sections[section_index]
    if segment_index <= 0 or segment_index >= len(section.segments):
        return sections
    second = Section(0, section.segments[segment_index].room, section.segments[segment_index:])
    section.segments = section.segments[:segment_index]
    sections.insert(section_index + 1, second)
    return _renumber(sections)

def _renumber(sections: list[Section]) -> list[Section]:
    for section_id, section in enumerate(sections, start=1):
        section.section_id = section_id
        for segment in section.segments:
            segment.section_id = section_id
    return sections
