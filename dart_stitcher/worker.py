from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path

from .ffmpeg_ops import stitch_section, write_manifests
from .models import JobConfig, Section

ProgressCallback = Callable[[int, int, str], None]
LogCallback = Callable[[str], None]
FinishedCallback = Callable[[list[str]], None]
FailedCallback = Callable[[str], None]
CancelledCallback = Callable[[], None]

class StitchWorker:

    def __init__(
        self,
        sections: list[Section],
        config: JobConfig,
        output_directory: Path,
        *,
        on_progress: ProgressCallback | None = None,
        on_log: LogCallback | None = None,
        on_finished: FinishedCallback | None = None,
        on_failed: FailedCallback | None = None,
        on_cancelled: CancelledCallback | None = None,
    ) -> None:
        self.sections = sections
        self.config = config
        self.output_directory = output_directory
        self.on_progress = on_progress
        self.on_log = on_log
        self.on_finished = on_finished
        self.on_failed = on_failed
        self.on_cancelled = on_cancelled
        self._cancelled = False
        self._messages: list[str] = []

    def _log(self, message: str) -> None:
        self._messages.append(f"{datetime.now(UTC).isoformat()} {message}")
        if self.on_log:
            self.on_log(message)

    def _stitch(self, section: Section) -> Path:
        return stitch_section(
            section,
            self.config,
            self.output_directory,
            self._log,
        )

    def run(self) -> None:
        outputs: list[Path] = []
        try:
            total = len(self.sections)
            if self.config.parallel_jobs == 1:
                for index, section in enumerate(self.sections, start=1):
                    if self._cancelled:
                        if self.on_cancelled:
                            self.on_cancelled()
                        return
                    if self.on_progress:
                        self.on_progress(
                            index - 1,
                            total,
                            (
                                f"Starting section {section.section_id}/{total} · "
                                f"{section.room} · {len(section.segments)} file(s)"
                            ),
                        )
                    output = self._stitch(section)
                    outputs.append(output)
                    if self.on_progress:
                        self.on_progress(
                            index,
                            total,
                            f"Wrote section {index}/{total} · {output.name}",
                        )
            else:
                ordered: dict[int, Path] = {}
                with ThreadPoolExecutor(max_workers=self.config.parallel_jobs) as executor:
                    futures = {
                        executor.submit(self._stitch, section): index
                        for index, section in enumerate(self.sections)
                    }
                    for complete, future in enumerate(as_completed(futures), start=1):
                        if self._cancelled:
                            for pending in futures:
                                pending.cancel()
                            if self.on_cancelled:
                                self.on_cancelled()
                            return
                        index = futures[future]
                        ordered[index] = future.result()
                        if self.on_progress:
                            self.on_progress(
                                complete,
                                total,
                                f"Wrote {complete}/{total} · {ordered[index].name}",
                            )
                outputs = [ordered[index] for index in range(total)]
            if not self.config.dry_run:
                write_manifests(self.sections, outputs, self.output_directory, self.config)
                if self.config.write_log:
                    (self.output_directory / "dart-stitch.log").write_text(
                        "\n".join(self._messages) + "\n", encoding="utf-8"
                    )
            if self.on_finished:
                self.on_finished([str(path) for path in outputs])
        except Exception as exc:
            if self.on_failed:
                self.on_failed(str(exc))

    def cancel(self) -> None:
        self._cancelled = True
        self._log("Cancellation requested; finishing active section(s).")
