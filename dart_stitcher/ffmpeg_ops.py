from __future__ import annotations

import csv
import json
import shutil
import subprocess
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path

from .models import JobConfig, Section

class FFmpegError(RuntimeError):
    pass

LogFunction = Callable[[str], None]

def preflight(config: JobConfig) -> tuple[bool, str]:
    for executable in (config.ffmpeg_path, config.ffprobe_path):
        resolved = shutil.which(executable) if Path(executable).name == executable else executable
        if not resolved or not Path(resolved).exists():
            return False, f"Executable not found: {executable}"
    try:
        result = subprocess.run(
            [config.ffmpeg_path, "-hide_banner", "-decoders"],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"Unable to run ffmpeg: {exc}"
    if " ftr " not in result.stdout:
        return False, "This ffmpeg build does not include the FTR Voice decoder."
    return True, "ffmpeg and ffprobe are ready, including FTR decoding."

def probe_file(
    path: Path, ffprobe_path: str = "ffprobe"
) -> tuple[float | None, int | None, int | None]:
    command = [
        ffprobe_path,
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_entries",
        "format=duration:stream=channels,sample_rate",
        "-of",
        "json",
        str(path),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True, timeout=30)
        data = json.loads(result.stdout)
        stream = (data.get("streams") or [{}])[0]
        duration_text = data.get("format", {}).get("duration")
        duration = float(duration_text) if duration_text is not None else None
        channels = int(stream["channels"]) if stream.get("channels") else None
        sample_rate = int(stream["sample_rate"]) if stream.get("sample_rate") else None
        return duration, channels, sample_rate
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, json.JSONDecodeError):
        return None, None, None

def _channel_layout(config: JobConfig) -> str:
    return {"mono": "mono", "stereo": "stereo"}.get(config.channel_mode, "stereo")

def _section_layout(section: Section, config: JobConfig) -> str:
    if config.channel_mode == "selected":
        count = len(config.selected_channels)
        return "mono" if count == 1 else "stereo" if count == 2 else f"{max(count, 2)}c"
    if config.channel_mode == "keep":
        count = section.segments[0].channels or 2
        return "mono" if count == 1 else "stereo" if count == 2 else f"{count}c"
    return _channel_layout(config)

def _input_filter(index: int, config: JobConfig, sample_rate: int, label: str) -> str:
    prefix = f"[{index}:a]aresample={sample_rate}"
    if config.channel_mode in {"mono", "stereo"}:
        return (
            f"{prefix},aformat=sample_fmts=fltp:channel_layouts={_channel_layout(config)}[{label}]"
        )
    if config.channel_mode == "selected" and config.selected_channels:
        channels = config.selected_channels
        layout = (
            "mono"
            if len(channels) == 1
            else "stereo"
            if len(channels) == 2
            else f"{len(channels)}c"
        )
        expressions = []
        for output_index, source_index in enumerate(channels):
            gain_db = config.channel_gains_db.get(str(source_index), 0.0)
            multiplier = 10 ** (gain_db / 20)
            expressions.append(f"c{output_index}={multiplier:g}*c{source_index}")
        return f"{prefix},pan={layout}|{'|'.join(expressions)},aformat=sample_fmts=fltp[{label}]"
    return f"{prefix},aformat=sample_fmts=fltp[{label}]"

def _audio_filters(config: JobConfig, duration: float) -> list[str]:
    filters: list[str] = []
    if config.high_pass_hz > 0:
        filters.append(f"highpass=f={config.high_pass_hz:g}")
    if config.normalize_loudness:
        filters.append(f"loudnorm=I={config.loudness_lufs:g}:TP=-1.5:LRA=11")
    if config.trim_silence:
        threshold = f"{config.silence_threshold_db:g}dB"
        filters.append(
            "silenceremove="
            f"start_periods=1:start_duration={config.silence_min_duration:g}:"
            f"start_threshold={threshold}:stop_periods=-1:"
            f"stop_duration={config.silence_min_duration:g}:stop_threshold={threshold}"
        )
    if config.fade_in_ms > 0:
        filters.append(f"afade=t=in:st=0:d={config.fade_in_ms / 1000:g}")
    if config.fade_out_ms > 0 and duration > config.fade_out_ms / 1000:
        start = duration - config.fade_out_ms / 1000
        filters.append(f"afade=t=out:st={start:g}:d={config.fade_out_ms / 1000:g}")
    return filters

def _codec_arguments(config: JobConfig) -> list[str]:
    if config.output_format == "mp3":
        return (
            ["-c:a", "libmp3lame", "-q:a", str(config.mp3_vbr_quality)]
            if config.use_mp3_vbr
            else [
                "-c:a",
                "libmp3lame",
                "-b:a",
                config.mp3_bitrate,
            ]
        )
    if config.output_format == "wav":
        codec = {16: "pcm_s16le", 24: "pcm_s24le", 32: "pcm_s32le"}.get(
            config.wav_bit_depth, "pcm_s16le"
        )
        return ["-c:a", codec]
    if config.output_format == "flac":
        return ["-c:a", "flac"]
    if config.output_format == "m4a":
        return ["-c:a", "aac", "-b:a", config.aac_bitrate]
    return ["-c:a", "libopus", "-b:a", config.opus_bitrate]

def _safe_component(value: str) -> str:
    invalid = '<>:"/\\|?*'
    return "".join("_" if char in invalid else char for char in value).strip(" .")

def output_path_for(section: Section, config: JobConfig, output_directory: Path) -> Path:
    context = {
        "room": _safe_component(section.room),
        "date": section.started_at.strftime("%Y%m%d"),
        "section_index": section.section_id,
        "start_hhmm": section.started_at.strftime("%H%M"),
        "end_hhmm": section.ended_at.strftime("%H%M"),
        "ext": config.output_format,
    }
    try:
        filename = config.filename_template.format(**context)
    except (KeyError, ValueError) as exc:
        raise FFmpegError(f"Invalid filename template: {exc}") from exc
    path = output_directory / _safe_component(filename)
    if path.suffix.lower() != f".{config.output_format}":
        path = path.with_suffix(f".{config.output_format}")
    if not path.exists() or config.overwrite_policy == "overwrite":
        return path
    if config.overwrite_policy == "skip":
        return path
    stem, suffix, counter = path.stem, path.suffix, 2
    while path.exists():
        path = output_directory / f"{stem}-{counter}{suffix}"
        counter += 1
    return path

def build_ffmpeg_command(section: Section, output: Path, config: JobConfig) -> list[str]:
    command = [
        config.ffmpeg_path,
        "-hide_banner",
        "-y" if config.overwrite_policy != "skip" else "-n",
    ]
    for segment in section.segments:
        command.extend(["-i", str(segment.path)])

    sample_rate = config.sample_rate or 44100
    layout = _section_layout(section, config)
    graph: list[str] = []
    concat_labels: list[str] = []
    item_index = 0
    for index, segment in enumerate(section.segments):
        label = f"a{item_index}"
        graph.append(_input_filter(index, config, sample_rate, label))
        concat_labels.append(f"[{label}]")
        item_index += 1
        if config.gap_action == "insert_silence" and index + 1 < len(section.segments):
            next_segment = section.segments[index + 1]
            segment_end = segment.ended_at or segment.started_at
            gap = max(0.0, (next_segment.started_at - segment_end).total_seconds())
            gap = min(gap, config.silence_cap_minutes * 60)
            if gap > 0:
                silence_label = f"a{item_index}"
                graph.append(
                    f"anullsrc=r={sample_rate}:cl={layout},atrim=duration={gap:g}[{silence_label}]"
                )
                concat_labels.append(f"[{silence_label}]")
                item_index += 1

    graph.append(f"{''.join(concat_labels)}concat=n={len(concat_labels)}:v=0:a=1[joined]")
    filters = _audio_filters(config, section.duration_seconds)
    if filters:
        graph.append(f"[joined]{','.join(filters)}[out]")
        output_label = "[out]"
    else:
        output_label = "[joined]"

    command.extend(["-filter_complex", ";".join(graph), "-map", output_label])
    command.extend(_codec_arguments(config))
    command.extend(["-map_metadata", "-1", str(output)])
    return command

def stitch_section(
    section: Section,
    config: JobConfig,
    output_directory: Path,
    log: LogFunction | None = None,
) -> Path:
    output_directory.mkdir(parents=True, exist_ok=True)
    output = output_path_for(section, config, output_directory)
    if config.overwrite_policy == "skip" and output.exists():
        if log:
            log(f"Skipped existing output: {output.name}")
        return output
    command = build_ffmpeg_command(section, output, config)
    if config.dry_run:
        if log:
            log("DRY RUN: " + subprocess.list2cmdline(command))
        return output
    if log:
        log(f"Writing {output.name}")
    process = subprocess.run(command, capture_output=True, text=True, check=False)
    if process.returncode != 0:
        raise FFmpegError(process.stderr.strip() or f"ffmpeg exited with {process.returncode}")
    return output

def write_manifests(
    sections: Iterable[Section],
    outputs: Iterable[Path],
    directory: Path,
    config: JobConfig,
) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    output_list = list(outputs)
    rows: list[dict[str, object]] = []
    for section, output in zip(sections, output_list, strict=False):
        for segment in section.segments:
            rows.append(
                {
                    "section": section.section_id,
                    "room": segment.room,
                    "started_at": segment.started_at.isoformat(),
                    "duration_seconds": segment.duration_seconds,
                    "gap_after_seconds": segment.gap_after_seconds,
                    "source": str(segment.path),
                    "output": str(output),
                }
            )
    if config.write_json_manifest:
        payload = {
            "created_at": datetime.now(UTC).isoformat(),
            "config": config.to_dict(),
            "segments": rows,
        }
        (directory / "dart-stitch-manifest.json").write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )
    if config.write_csv_manifest and rows:
        with (directory / "dart-stitch-manifest.csv").open(
            "w", newline="", encoding="utf-8"
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
