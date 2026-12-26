from pathlib import Path

from dart_stitcher.ffmpeg_ops import build_ffmpeg_command, output_path_for
from dart_stitcher.models import JobConfig, Section
from dart_stitcher.naming import parse_recording_filename

def make_section() -> Section:
    config = JobConfig()
    first = parse_recording_filename(Path("WK-04_20210407-1030_01d72b9916225b60.trm"), config)
    second = parse_recording_filename(Path("WK-04_20210407-1035_01d72b99c8f81090.trm"), config)
    first.duration_seconds = 300
    second.duration_seconds = 300
    first.channels = second.channels = 8
    return Section(1, "WK-04", [first, second])

def test_output_name_uses_section_metadata(tmp_path: Path) -> None:
    path = output_path_for(make_section(), JobConfig(), tmp_path)
    assert path.name == "WK-04_20210407_section-01_1030-1040.mp3"

def test_command_has_ftr_inputs_and_concat(tmp_path: Path) -> None:
    command = build_ffmpeg_command(make_section(), tmp_path / "out.mp3", JobConfig())
    rendered = " ".join(command)
    assert rendered.count(" -i ") == 2
    assert "concat=n=2:v=0:a=1" in rendered
    assert "libmp3lame" in command

def test_insert_silence_adds_null_source(tmp_path: Path) -> None:
    section = make_section()
    section.segments[1].started_at = section.segments[1].started_at.replace(hour=12)
    config = JobConfig(gap_action="insert_silence", silence_cap_minutes=10)
    command = build_ffmpeg_command(section, tmp_path / "out.mp3", config)
    rendered = " ".join(command)
    assert "anullsrc" in rendered
    assert "atrim=duration=600" in rendered
