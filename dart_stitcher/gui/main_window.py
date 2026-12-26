from __future__ import annotations

import json
import subprocess
import sys
import threading
from collections import defaultdict
from pathlib import Path

import wx
import wx.adv

from ..ffmpeg_ops import preflight, probe_file
from ..models import JobConfig, Section, Segment
from ..scanner import build_sections, merge_sections, scan_recordings, split_section
from ..settings import ProfileStore, config_directory
from ..worker import StitchWorker
from ..resources import load_app_icon
from .about_dialog import show_about
from .preferences_window import PreferencesWindow
from .preview_table import PreviewTable
from .theme_manager import ThemeManager
from .toolbar_icons import toolbar_bitmap

class MainWindow(wx.Frame):

    def __init__(self) -> None:
        super().__init__(None, title="DART Recording Stitcher", size=(1180, 760))
        self.SetMinSize((900, 600))
        icon = load_app_icon()
        if icon is not None:
            self.SetIcon(icon)
        self.profile_store = ProfileStore()
        self.profile_store.ensure_defaults()
        self.config = JobConfig()
        self.profile_name = "default"
        self.source_paths: list[Path] = []
        self.segments: list[Segment] = []
        self.sections: list[Section] = []
        self._worker: StitchWorker | None = None
        self._worker_thread: threading.Thread | None = None
        self._scan_thread: threading.Thread | None = None
        self._busy = False
        self._stitch_after_scan = False
        self._prefs: PreferencesWindow | None = None
        self._activity_visible = False
        self.theme = ThemeManager(self.config.theme)
        self.theme.apply_to_window(self)

        self._build_menu()
        self._build_toolbar()
        self._build_ui()

        self._load_profile("default")
        self._restore_state()
        self._update_empty_state()
        self.Centre()
        self.Bind(wx.EVT_CLOSE, self._on_close)

    def _build_menu(self) -> None:
        menubar = wx.MenuBar()

        file_menu = wx.Menu()
        file_menu.Append(wx.ID_OPEN, "Add Files…\tCtrl+O")
        add_folder = file_menu.Append(wx.ID_ANY, "Add Folder…\tCtrl+Shift+O")
        file_menu.AppendSeparator()
        scan_item = file_menu.Append(wx.ID_ANY, "Scan & Preview\tCtrl+R")
        stitch_item = file_menu.Append(wx.ID_ANY, "Stitch Sections\tCtrl+Return")
        file_menu.AppendSeparator()
        file_menu.Append(wx.ID_PREFERENCES, "Preferences…\tCtrl+,")
        file_menu.AppendSeparator()
        file_menu.Append(wx.ID_EXIT, "Quit\tCtrl+Q")
        menubar.Append(file_menu, "&File")

        edit_menu = wx.Menu()
        edit_menu.Append(wx.ID_CLEAR, "Clear Sources")
        edit_menu.AppendSeparator()
        merge_item = edit_menu.Append(wx.ID_ANY, "Merge with Next Section")
        split_item = edit_menu.Append(wx.ID_ANY, "Split Section at Selection")
        menubar.Append(edit_menu, "&Edit")

        view_menu = wx.Menu()
        self.activity_menu_item = view_menu.AppendCheckItem(wx.ID_ANY, "Show Activity")
        menubar.Append(view_menu, "&View")

        profile_menu = wx.Menu()
        load_default = profile_menu.Append(wx.ID_ANY, "Load Default Profile")
        save_profile = profile_menu.Append(wx.ID_ANY, "Save Current Profile")
        reset_profile = profile_menu.Append(wx.ID_ANY, "Reset to Defaults")
        menubar.Append(profile_menu, "&Profile")

        help_menu = wx.Menu()
        help_menu.Append(wx.ID_ABOUT, "About DART Recording Stitcher")
        ffmpeg_item = help_menu.Append(wx.ID_ANY, "Check ffmpeg…")
        menubar.Append(help_menu, "&Help")

        self.SetMenuBar(menubar)

        self.Bind(wx.EVT_MENU, lambda _e: self._pick_files(), id=wx.ID_OPEN)
        self.Bind(wx.EVT_MENU, lambda _e: self._pick_folder(), id=add_folder.GetId())
        self.Bind(wx.EVT_MENU, lambda _e: self._scan(), id=scan_item.GetId())
        self.Bind(wx.EVT_MENU, lambda _e: self._run(), id=stitch_item.GetId())
        self.Bind(wx.EVT_MENU, lambda _e: self._open_preferences(), id=wx.ID_PREFERENCES)
        self.Bind(wx.EVT_MENU, lambda _e: self.Close(), id=wx.ID_EXIT)
        self.Bind(wx.EVT_MENU, lambda _e: self._clear_sources(), id=wx.ID_CLEAR)
        self.Bind(wx.EVT_MENU, lambda _e: self._merge_selected(), id=merge_item.GetId())
        self.Bind(wx.EVT_MENU, lambda _e: self._split_selected(), id=split_item.GetId())
        self.Bind(wx.EVT_MENU, self._toggle_activity_menu, id=self.activity_menu_item.GetId())
        self.Bind(wx.EVT_MENU, lambda _e: self._load_profile("default"), id=load_default.GetId())
        self.Bind(wx.EVT_MENU, lambda _e: self._save_profile(), id=save_profile.GetId())
        self.Bind(wx.EVT_MENU, lambda _e: self._reset_defaults(), id=reset_profile.GetId())
        self.Bind(wx.EVT_MENU, lambda _e: show_about(self, self.theme), id=wx.ID_ABOUT)
        self.Bind(wx.EVT_MENU, lambda _e: self._check_ffmpeg(), id=ffmpeg_item.GetId())

    def _build_toolbar(self) -> None:

        toolbar = self.CreateToolBar(wx.TB_HORIZONTAL | wx.TB_FLAT | wx.TB_NODIVIDER)
        toolbar.SetToolBitmapSize(wx.Size(18, 18))
        dark = self.theme.is_dark_mode

        def _tool(label: str, kind: str, handler) -> wx.ToolBarToolBase:
            tool = toolbar.AddTool(
                wx.ID_ANY,
                label,
                toolbar_bitmap(kind, dark=dark),
                shortHelp=label,
            )
            self.Bind(wx.EVT_TOOL, handler, id=tool.GetId())
            return tool

        _tool("Add Files", "add_files", lambda _e: self._pick_files())
        _tool("Add Folder", "add_folder", lambda _e: self._pick_folder())
        _tool("Clear Sources", "clear", lambda _e: self._clear_sources())
        toolbar.AddSeparator()
        self.scan_tool = _tool("Scan & Preview", "scan", lambda _e: self._scan())
        toolbar.AddSeparator()
        _tool("Choose Output Folder", "output", lambda _e: self._pick_output())
        _tool("Preferences", "prefs", lambda _e: self._open_preferences())
        toolbar.AddStretchableSpace()
        self.cancel_tool = _tool("Cancel", "cancel", lambda _e: self._cancel())
        self.reveal_tool = _tool("Reveal Output", "reveal", lambda _e: self._reveal_output())
        self.run_tool = _tool("Stitch Sections", "stitch", lambda _e: self._run())
        toolbar.EnableTool(self.cancel_tool.GetId(), False)
        toolbar.EnableTool(self.reveal_tool.GetId(), False)
        toolbar.Realize()
        self.toolbar = toolbar

    def _build_ui(self) -> None:
        self.panel = wx.Panel(self)
        self.theme.apply_to_panel(self.panel)
        root = wx.BoxSizer(wx.VERTICAL)

        header = wx.BoxSizer(wx.HORIZONTAL)
        path_label = wx.StaticText(self.panel, label="Sources")
        path_label.SetForegroundColour(self.theme.muted_fg_color)
        header.Add(path_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        self.source_text = wx.TextCtrl(self.panel, style=wx.TE_READONLY | wx.BORDER_NONE)
        self.source_text.SetHint("No files or folders selected")
        header.Add(self.source_text, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)
        self.stat_label = wx.StaticText(self.panel, label="")
        self.stat_label.SetForegroundColour(self.theme.muted_fg_color)
        header.Add(self.stat_label, 0, wx.ALIGN_CENTER_VERTICAL)
        root.Add(header, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 14)

        actions = wx.BoxSizer(wx.HORIZONTAL)
        actions.AddStretchSpacer(1)
        self.merge_button = wx.Button(self.panel, label="Merge Section")
        self.split_button = wx.Button(self.panel, label="Split Section")
        if hasattr(self.merge_button, "SetWindowVariant"):
            self.merge_button.SetWindowVariant(wx.WINDOW_VARIANT_SMALL)
            self.split_button.SetWindowVariant(wx.WINDOW_VARIANT_SMALL)
        self.merge_button.Bind(wx.EVT_BUTTON, lambda _e: self._merge_selected())
        self.split_button.Bind(wx.EVT_BUTTON, lambda _e: self._split_selected())
        actions.Add(self.merge_button, 0, wx.RIGHT, 6)
        actions.Add(self.split_button, 0)
        root.Add(actions, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 8)

        self.content = wx.Panel(self.panel)
        self.theme.apply_to_panel(self.content)
        content_sizer = wx.BoxSizer(wx.VERTICAL)

        self.empty_panel = wx.Panel(self.content)
        self.theme.apply_to_panel(self.empty_panel)
        empty = wx.BoxSizer(wx.VERTICAL)
        self.empty_title = wx.StaticText(self.empty_panel, label="No Recordings Yet")
        self.empty_title.SetFont(
            wx.Font(18, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD)
        )
        self.empty_body = wx.StaticText(
            self.empty_panel,
            label=(
                "Choose a folder of DART/FTR recordings —\n"
                "scan starts automatically."
            ),
            style=wx.ALIGN_CENTER_HORIZONTAL,
        )
        self.empty_body.SetForegroundColour(self.theme.muted_fg_color)
        cta = wx.Button(self.empty_panel, label="Add Folder…")
        cta.Bind(wx.EVT_BUTTON, lambda _e: self._pick_folder())
        empty.AddStretchSpacer(1)
        empty.Add(self.empty_title, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.BOTTOM, 10)
        empty.Add(self.empty_body, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.BOTTOM, 18)
        empty.Add(cta, 0, wx.ALIGN_CENTER_HORIZONTAL)
        empty.AddStretchSpacer(1)
        self.empty_panel.SetSizer(empty)
        self.empty_panel.Bind(wx.EVT_SIZE, self._on_empty_resize)

        self.table_panel = wx.Panel(self.content)
        self.theme.apply_to_panel(self.table_panel)
        table_sizer = wx.BoxSizer(wx.VERTICAL)
        self.preview = PreviewTable(self.table_panel, self.theme)
        table_sizer.Add(self.preview, 1, wx.EXPAND)
        self.table_panel.SetSizer(table_sizer)

        content_sizer.Add(self.empty_panel, 1, wx.EXPAND)
        content_sizer.Add(self.table_panel, 1, wx.EXPAND)
        self.content.SetSizer(content_sizer)
        root.Add(self.content, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 10)

        self.activity_panel = wx.Panel(self.panel)
        self.theme.apply_to_panel(self.activity_panel)
        activity_sizer = wx.BoxSizer(wx.VERTICAL)
        activity_label = wx.StaticText(self.activity_panel, label="Activity")
        activity_label.SetFont(
            wx.Font(11, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD)
        )
        activity_sizer.Add(activity_label, 0, wx.BOTTOM, 6)
        self.log = wx.TextCtrl(
            self.activity_panel,
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_DONTWRAP,
            size=(-1, 100),
        )
        activity_sizer.Add(self.log, 1, wx.EXPAND)
        self.activity_panel.SetSizer(activity_sizer)
        self.activity_panel.Hide()
        root.Add(self.activity_panel, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 8)

        root.Add(wx.StaticLine(self.panel), 0, wx.EXPAND | wx.TOP, 6)
        footer = wx.Panel(self.panel)
        self.theme.apply_to_panel(footer)
        footer_sizer = wx.BoxSizer(wx.VERTICAL)
        self.progress = wx.Gauge(footer, range=100, style=wx.GA_HORIZONTAL, size=(-1, 8))
        self.progress.Hide()
        footer_sizer.Add(self.progress, 0, wx.EXPAND | wx.BOTTOM, 6)
        status_row = wx.BoxSizer(wx.HORIZONTAL)
        self.status_label = wx.StaticText(footer, label="Ready")
        self.status_label.SetForegroundColour(self.theme.muted_fg_color)
        status_row.Add(self.status_label, 1, wx.ALIGN_CENTER_VERTICAL)
        self.profile_label = wx.StaticText(footer, label="Profile: default")
        self.profile_label.SetForegroundColour(self.theme.muted_fg_color)
        status_row.Add(self.profile_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 14)
        about_link = wx.adv.HyperlinkCtrl(footer, wx.ID_ANY, "About this app", "about:app")
        about_link.Bind(wx.adv.EVT_HYPERLINK, self._on_about_link)
        status_row.Add(about_link, 0, wx.ALIGN_CENTER_VERTICAL)
        footer_sizer.Add(status_row, 0, wx.EXPAND)
        footer.SetSizer(footer_sizer)
        root.Add(footer, 0, wx.EXPAND | wx.ALL, 12)

        self.panel.SetSizer(root)

    def _on_about_link(self, event: wx.adv.HyperlinkEvent) -> None:
        event.Skip(False)
        show_about(self, self.theme)

    def _on_empty_resize(self, event: wx.SizeEvent) -> None:
        width = max(event.GetSize().GetWidth() - 80, 240)
        self.empty_body.SetLabel(
            "Choose a folder of DART/FTR recordings —\n"
            "scan starts automatically."
        )
        self.empty_body.Wrap(width)
        event.Skip()

    def _open_preferences(self) -> None:
        if self._prefs is not None:
            self._prefs.Raise()
            return
        self._prefs = PreferencesWindow(
            self, self.theme, self.config, on_apply=self._apply_preferences
        )
        self._prefs.Bind(wx.EVT_CLOSE, self._on_prefs_closed)
        self._prefs.Show()

    def _on_prefs_closed(self, event: wx.CloseEvent) -> None:
        self._prefs = None
        event.Skip()

    def _apply_preferences(self, config: JobConfig) -> None:
        self.config = config
        self._apply_theme(config.theme)
        self._append_log("Preferences updated.")

    def _reset_defaults(self) -> None:
        self.config = JobConfig()
        self._apply_theme(self.config.theme)
        self._append_log("Reset to default settings.")

    def _toggle_activity_menu(self, event: wx.CommandEvent) -> None:
        self._activity_visible = event.IsChecked()
        self.activity_panel.Show(self._activity_visible)
        self.panel.Layout()

    def _append_log(self, message: str) -> None:
        self.log.AppendText(message + "\n")
        self._set_status(message)

    def _set_status(self, message: str) -> None:
        self.status_label.SetLabel(message)
        self.status_label.SetToolTip(message)

    def _show_progress(self, visible: bool) -> None:
        if visible == self.progress.IsShown():
            return
        self.progress.Show(visible)
        self.panel.Layout()

    def _set_progress(self, current: int, total: int, message: str) -> None:
        total = max(total, 1)
        percent = min(100, round(100 * current / total))
        self._show_progress(True)
        self.progress.SetRange(100)
        self.progress.SetValue(percent)
        self._set_status(f"{message}  ·  {percent}%")

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.toolbar.EnableTool(self.scan_tool.GetId(), not busy)
        self.toolbar.EnableTool(self.run_tool.GetId(), not busy)
        if not busy:
            self.toolbar.EnableTool(self.cancel_tool.GetId(), False)
            self._show_progress(False)

    def _update_empty_state(self) -> None:
        has_rows = bool(self.segments)
        self.empty_panel.Show(not has_rows)
        self.table_panel.Show(has_rows)
        self.merge_button.Enable(has_rows)
        self.split_button.Enable(has_rows)
        self.panel.Layout()

    def _update_stats(self) -> None:
        if not self.segments:
            self.stat_label.SetLabel("")
            return
        duration = sum(segment.duration_seconds or 0 for segment in self.segments)
        section_word = "section" if len(self.sections) == 1 else "sections"
        file_word = "file" if len(self.segments) == 1 else "files"
        parts = [
            f"{len(self.segments)} {file_word}",
            f"{len(self.sections)} {section_word}",
            f"{duration / 3600:.1f} h",
        ]
        parts.extend(self.preview.summary_bits())
        self.stat_label.SetLabel("  ·  ".join(parts))

    def _format_sources(self, paths: list[Path]) -> str:
        if not paths:
            return ""
        home = str(Path.home())
        parts: list[str] = []
        for path in paths:
            text = str(path)
            if text.startswith(home):
                text = "~" + text[len(home) :]
            parts.append(text)
        return "; ".join(parts)

    def _pick_files(self) -> None:
        with wx.FileDialog(
            self,
            "Choose Court Recordings",
            wildcard=(
                "Audio recordings (*.trm;*.mp3;*.wav;*.flac;*.m4a;*.ogg)|"
                "*.trm;*.mp3;*.wav;*.flac;*.m4a;*.ogg|All files (*.*)|*.*"
            ),
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE,
        ) as dialog:
            if dialog.ShowModal() == wx.ID_OK:
                self._add_sources([Path(path) for path in dialog.GetPaths()])

    def _pick_folder(self) -> None:
        with wx.DirDialog(self, "Choose Recordings Folder") as dialog:
            if dialog.ShowModal() == wx.ID_OK:
                self._add_sources([Path(dialog.GetPath())])

    def _add_sources(self, paths: list[Path]) -> None:
        added = False
        for path in paths:
            if path not in self.source_paths:
                self.source_paths.append(path)
                added = True
        display = self._format_sources(self.source_paths)
        self.source_text.SetValue(display)
        self.source_text.SetToolTip("; ".join(map(str, self.source_paths)))
        if added:
            self._scan()

    def _clear_sources(self) -> None:
        if self._busy:
            return
        self.source_paths.clear()
        self.segments.clear()
        self.sections.clear()
        self.source_text.SetValue("")
        self.source_text.SetToolTip("")
        self.preview.set_sections([])
        self._update_stats()
        self._update_empty_state()
        self.progress.SetValue(0)
        self._show_progress(False)
        self._set_status("Ready")

    def _scan(self, *, then_stitch: bool = False) -> None:
        if self._busy:
            return
        if not self.source_paths and self.source_text.GetValue().strip():
            self.source_paths = [
                Path(value.strip()).expanduser()
                for value in self.source_text.GetValue().split(";")
                if value.strip()
            ]
        if not self.source_paths:
            wx.MessageBox(
                "Add files or a folder first.",
                "Choose Recordings",
                wx.OK | wx.ICON_INFORMATION,
            )
            return
        errors = self.config.validate()
        if errors:
            wx.MessageBox("\n".join(errors), "Invalid Settings", wx.OK | wx.ICON_WARNING)
            return

        self._stitch_after_scan = then_stitch
        self._set_busy(True)
        self.progress.SetValue(0)
        self._show_progress(True)
        self._set_status("Scanning…")
        self._append_log("Scanning recordings and reading durations…")
        paths = list(self.source_paths)
        config = self.config

        def work() -> None:
            try:
                segments = scan_recordings(
                    paths,
                    config,
                    probe=lambda path: probe_file(path, config.ffprobe_path),
                    on_progress=lambda current, total, name: wx.CallAfter(
                        self._set_progress,
                        current,
                        total,
                        f"Probing {current}/{total} · {name}",
                    ),
                )
                sections = build_sections(segments, config)
                wx.CallAfter(self._on_scan_finished, segments, sections)
            except Exception as exc:
                wx.CallAfter(self._on_scan_failed, str(exc))

        self._scan_thread = threading.Thread(target=work, daemon=True)
        self._scan_thread.start()

    def _on_scan_finished(self, segments: list[Segment], sections: list[Section]) -> None:
        self.segments = segments
        self.sections = sections
        self.preview.set_sections(self.sections)
        self._update_stats()
        self._update_empty_state()
        self._set_busy(False)
        self.progress.SetValue(100)
        message = (
            f"Scan complete · {len(self.segments)} recordings · "
            f"{len(self.sections)} sections"
        )
        self._append_log(message)
        if self._stitch_after_scan:
            self._stitch_after_scan = False
            self._run()

    def _on_scan_failed(self, error: str) -> None:
        self._set_busy(False)
        self.progress.SetValue(0)
        self._set_status("Scan failed")
        self._append_log("ERROR: " + error)
        wx.MessageBox(error, "Scan Failed", wx.OK | wx.ICON_ERROR)

    def _merge_selected(self) -> None:
        location = self.preview.selected_location()
        if location is None:
            return
        self.sections = merge_sections(self.sections, location[0])
        self.preview.set_sections(self.sections)
        self._update_stats()

    def _split_selected(self) -> None:
        location = self.preview.selected_location()
        if location is None:
            return
        self.sections = split_section(self.sections, *location)
        self.preview.set_sections(self.sections)
        self._update_stats()

    def _pick_output(self) -> None:
        with wx.DirDialog(self, "Choose Output Directory") as dialog:
            if dialog.ShowModal() == wx.ID_OK:
                self.config.output_directory = dialog.GetPath()
                self._append_log(f"Output folder: {dialog.GetPath()}")

    def _output_directory(self, config: JobConfig) -> Path:
        if config.output_directory:
            return Path(config.output_directory).expanduser()
        first = self.source_paths[0]
        base = first if first.is_dir() else first.parent
        return base / "_stitched"

    def _check_ffmpeg(self) -> None:
        okay, message = preflight(self.config)
        icon = wx.ICON_INFORMATION if okay else wx.ICON_WARNING
        wx.MessageBox(message, "ffmpeg", wx.OK | icon)

    def _output_jobs(self, config: JobConfig) -> list[Section]:
        jobs: list[Section] = list(self.sections) if config.emit_sections else []
        if config.output_grouping != "section":
            jobs = []

        need_day = config.emit_day_rollups or config.output_grouping in {"day", "room_day"}
        if need_day:
            grouped: dict[tuple[object, ...], list[Segment]] = defaultdict(list)
            for segment in self.segments:
                if not segment.included:
                    continue
                key: tuple[object, ...] = (segment.started_at.date(),)
                if config.output_grouping == "room_day":
                    key = (segment.room, segment.started_at.date())
                grouped[key].append(segment)
            for key, segments in sorted(grouped.items(), key=lambda item: str(item[0])):
                jobs.append(Section(len(jobs) + 1, segments[0].room, segments))

        if config.emit_whole_rollup or config.output_grouping == "whole":
            all_segments = [segment for segment in self.segments if segment.included]
            if all_segments:
                jobs.append(Section(len(jobs) + 1, all_segments[0].room, all_segments))

        for index, job in enumerate(jobs, start=1):
            job.section_id = index
        return jobs

    def _run(self) -> None:
        if self._busy:
            return
        if not self.sections:
            self._scan(then_stitch=True)
            return
        self._apply_theme(self.config.theme)
        errors = self.config.validate()
        if errors:
            wx.MessageBox("\n".join(errors), "Invalid Settings", wx.OK | wx.ICON_WARNING)
            return
        okay, message = preflight(self.config)
        if not okay:
            wx.MessageBox(message, "ffmpeg Unavailable", wx.OK | wx.ICON_WARNING)
            return
        jobs = self._output_jobs(self.config)
        if not jobs:
            wx.MessageBox(
                "No output groups are enabled.",
                "Nothing to Do",
                wx.OK | wx.ICON_WARNING,
            )
            return
        output_directory = self._output_directory(self.config)
        self._last_output = output_directory
        self._set_busy(True)
        self.toolbar.EnableTool(self.cancel_tool.GetId(), True)
        self.progress.SetValue(0)
        self._show_progress(True)
        self._set_status(f"Starting stitch · {len(jobs)} output(s)…")

        self._worker = StitchWorker(
            jobs,
            self.config,
            output_directory,
            on_progress=lambda current, total, message: wx.CallAfter(
                self._on_progress, current, total, message
            ),
            on_log=lambda message: wx.CallAfter(self._append_log, message),
            on_finished=lambda outputs: wx.CallAfter(self._on_finished, outputs),
            on_failed=lambda error: wx.CallAfter(self._on_failed, error),
            on_cancelled=lambda: wx.CallAfter(self._on_cancelled),
        )
        self._worker_thread = threading.Thread(target=self._worker.run, daemon=True)
        self._worker_thread.start()

    def _cancel(self) -> None:
        if self._worker:
            self._worker.cancel()

    def _on_progress(self, current: int, total: int, message: str) -> None:
        self._set_progress(current, total, message)

    def _on_finished(self, outputs: list[str]) -> None:
        self._finish_ui()
        message = f"Complete · {len(outputs)} output file(s)"
        self.progress.SetValue(100)
        self.toolbar.EnableTool(self.reveal_tool.GetId(), True)
        self._append_log(f"Complete. Outputs are in {self._last_output}")
        self._set_status(message)

    def _on_failed(self, error: str) -> None:
        self._finish_ui()
        self._set_status("Failed")
        self._append_log("ERROR: " + error)
        wx.MessageBox(error, "Stitching Failed", wx.OK | wx.ICON_ERROR)

    def _on_cancelled(self) -> None:
        self._finish_ui()
        self._set_status("Cancelled")

    def _finish_ui(self) -> None:
        self._set_busy(False)
        self._worker = None
        self._worker_thread = None

    def _reveal_output(self) -> None:
        if not hasattr(self, "_last_output"):
            return
        path = str(self._last_output)
        if sys.platform == "darwin":
            subprocess.Popen(["open", path])
        elif sys.platform == "win32":
            subprocess.Popen(["explorer", path])
        else:
            subprocess.Popen(["xdg-open", path])

    def _save_profile(self) -> None:
        name = self.profile_name or "default"
        self.profile_store.save(name, self.config)
        self._append_log(f"Saved profile “{name}”.")
        self.profile_label.SetLabel(f"Profile: {name}")

    def _load_profile(self, name: str) -> None:
        self.profile_name = name or "default"
        self.config = self.profile_store.load(self.profile_name)
        self._apply_theme(self.config.theme)
        self.profile_label.SetLabel(f"Profile: {self.profile_name}")

    def _apply_theme(self, theme: str) -> None:
        was_dark = self.theme.is_dark_mode
        self.theme.refresh(theme)
        self.theme.apply_to_window(self)
        self.theme.apply_to_panel(self.panel)
        self.theme.apply_to_grid(self.preview)
        if was_dark != self.theme.is_dark_mode and hasattr(self, "toolbar"):

            self.toolbar.Destroy()
            self._build_toolbar()
        self.Refresh()

    def _state_path(self) -> Path:
        return config_directory() / "window.json"

    def _restore_state(self) -> None:
        path = self._state_path()
        if not path.exists():
            return
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            size = data.get("size")
            position = data.get("position")
            if isinstance(size, list) and len(size) == 2:
                self.SetSize(wx.Size(int(size[0]), int(size[1])))
            if isinstance(position, list) and len(position) == 2:
                self.SetPosition(wx.Point(int(position[0]), int(position[1])))
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            return

    def _on_close(self, event: wx.CloseEvent) -> None:
        size = self.GetSize()
        position = self.GetPosition()
        payload = {
            "size": [size.GetWidth(), size.GetHeight()],
            "position": [position.x, position.y],
        }
        try:
            self._state_path().write_text(json.dumps(payload), encoding="utf-8")
        except OSError:
            pass
        event.Skip()
