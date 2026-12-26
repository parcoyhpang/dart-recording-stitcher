from pathlib import Path

from dart_stitcher.models import JobConfig, Segment
from dart_stitcher.naming import parse_recording_filename
from dart_stitcher.scanner import build_sections

def segment(name: str, duration: float = 300.0) -> Segment:
    item = parse_recording_filename(Path(name), JobConfig())
    item.duration_seconds = duration
    return item

def test_parse_dart_filename() -> None:
    item = segment("WK-04_20210407-1030_01d72b9916225b60.trm")
    assert item.room == "WK-04"
    assert item.started_at.strftime("%Y-%m-%d %H:%M") == "2021-04-07 10:30"
    assert item.recording_id == "01d72b9916225b60"
    assert item.extension == ".trm"

def test_gap_creates_new_section() -> None:
    items = [
        segment("WK-04_20210407-1030_01.trm"),
        segment("WK-04_20210407-1035_02.trm"),
        segment("WK-04_20210407-1200_03.trm"),
    ]
    sections = build_sections(items, JobConfig(gap_threshold_minutes=15))
    assert [len(section.segments) for section in sections] == [2, 1]

def test_drop_gap_keeps_one_section() -> None:
    items = [
        segment("WK-04_20210407-1030_01.trm"),
        segment("WK-04_20210407-1200_02.trm"),
    ]
    sections = build_sections(
        items,
        JobConfig(gap_threshold_minutes=15, gap_action="drop"),
    )
    assert len(sections) == 1

def test_day_and_room_breaks() -> None:
    items = [
        segment("WK-04_20210407-2355_01.trm"),
        segment("WK-04_20210408-0000_02.trm"),
        segment("WK-05_20210408-0005_03.trm"),
    ]
    sections = build_sections(items, JobConfig())
    assert len(sections) == 3
