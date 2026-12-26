from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

import wx
import wx.lib.scrolledpanel as scrolled

from ..models import JobConfig
from .theme_manager import ThemeManager

CategoryCallback = Callable[[JobConfig], None]

_LABEL_WIDTH = 200
_CONTROL_MIN = 280
_SIDEBAR_WIDTH = 168

def _prefs_icon(kind: str, size: int = 16, *, dark: bool = False) -> wx.Bitmap:
    colour = wx.Colour(230, 230, 235) if dark else wx.Colour(55, 55, 60)
    image = wx.Image(size, size, clear=True)
    image.InitAlpha()
    for i in range(size * size):
        image.SetAlpha(i % size, i // size, 0)
    bmp = wx.Bitmap(image)
    dc = wx.MemoryDC(bmp)
    try:
        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return wx.ArtProvider.GetBitmap(wx.ART_NORMAL_FILE, wx.ART_MENU, wx.Size(size, size))
        gc.SetPen(gc.CreatePen(wx.Pen(colour, 1, wx.PENSTYLE_SOLID)))
        gc.SetBrush(gc.CreateBrush(wx.Brush(wx.Colour(0, 0, 0, 0))))
        s = float(size)
        pad = 1.5
        drawers = {
            "Input": _icon_folder,
            "Sections": _icon_sections,
            "Audio": _icon_waveform,
            "Output": _icon_export,
            "Advanced": _icon_gear,
        }
        drawers.get(kind, _icon_gear)(gc, s, pad, colour)
    finally:
        dc.SelectObject(wx.NullBitmap)
    return bmp

def _icon_folder(gc: wx.GraphicsContext, s: float, pad: float, _c: wx.Colour) -> None:
    gc.DrawRoundedRectangle(pad, pad + 3, s - 2 * pad, s - 2 * pad - 3, 1.5)
    gc.DrawRoundedRectangle(pad, pad + 1, (s - 2 * pad) * 0.45, 3.5, 1)

def _icon_sections(gc: wx.GraphicsContext, s: float, pad: float, _c: wx.Colour) -> None:
    y = pad + 1
    for _ in range(3):
        gc.DrawRoundedRectangle(pad, y, s - 2 * pad, 3.2, 1)
        y += 4.5

def _icon_waveform(gc: wx.GraphicsContext, s: float, pad: float, _c: wx.Colour) -> None:
    mid = s / 2
    heights = (3, 6, 9, 5, 8, 4, 7)
    gap = (s - 2 * pad) / len(heights)
    for i, h in enumerate(heights):
        x = pad + i * gap + gap * 0.25
        gc.StrokeLine(x, mid - h / 2, x, mid + h / 2)

def _icon_export(gc: wx.GraphicsContext, s: float, pad: float, _c: wx.Colour) -> None:
    gc.DrawRoundedRectangle(pad, pad + 3, s - 2 * pad, s - 2 * pad - 3, 1.5)
    mid = s / 2
    gc.StrokeLine(mid, pad + 0.5, mid, s * 0.55)
    gc.StrokeLine(mid, pad + 0.5, mid - 3, pad + 3.5)
    gc.StrokeLine(mid, pad + 0.5, mid + 3, pad + 3.5)

def _icon_gear(gc: wx.GraphicsContext, s: float, pad: float, _c: wx.Colour) -> None:
    cx = cy = s / 2
    gc.DrawEllipse(cx - 2, cy - 2, 4, 4)
    for angle in range(0, 360, 45):
        rad = math.radians(angle)
        gc.StrokeLine(
            cx + math.cos(rad) * 3.2,
            cy + math.sin(rad) * 3.2,
            cx + math.cos(rad) * 5.8,
            cy + math.sin(rad) * 5.8,
        )

class SidebarList(wx.VListBox):

    def __init__(
        self,
        parent: wx.Window,
        categories: tuple[str, ...],
        theme: ThemeManager,
    ) -> None:
        super().__init__(parent, style=wx.BORDER_NONE)
        self.categories = categories
        self.theme = theme
        self.SetItemCount(len(categories))
        self.SetMinSize((_SIDEBAR_WIDTH, -1))
        self.SetBackgroundColour(theme.sidebar_bg)
        self.SetSelection(0)

    def OnMeasureItem(self, _n: int) -> int:
        return 32

    def OnDrawBackground(self, dc: wx.DC, rect: wx.Rect, n: int) -> None:
        selected = n == self.GetSelection()
        dc.SetPen(wx.TRANSPARENT_PEN)
        dc.SetBrush(wx.Brush(self.theme.sidebar_bg))
        dc.DrawRectangle(rect)
        if not selected:
            return

        if self.HasFocus():
            fill = wx.SystemSettings.GetColour(wx.SYS_COLOUR_HIGHLIGHT)
        elif self.theme.is_dark_mode:
            fill = wx.Colour(70, 70, 74)
        else:
            fill = wx.Colour(200, 200, 205)
        dc.SetBrush(wx.Brush(fill))
        dc.DrawRoundedRectangle(rect.x + 6, rect.y + 2, rect.width - 12, rect.height - 4, 6)

    def OnDrawItem(self, dc: wx.DC, rect: wx.Rect, n: int) -> None:
        name = self.categories[n]
        selected = n == self.GetSelection()
        focused = selected and self.HasFocus()
        if focused:
            text_colour = wx.SystemSettings.GetColour(wx.SYS_COLOUR_HIGHLIGHTTEXT)
            icon_dark = True
        else:
            text_colour = self.theme.fg_color
            icon_dark = self.theme.is_dark_mode
        icon = _prefs_icon(name, 16, dark=icon_dark)
        dc.DrawBitmap(icon, rect.x + 14, rect.y + (rect.height - 16) // 2, True)
        dc.SetTextForeground(text_colour)
        font = self.GetFont()
        if selected:
            font = font.Bold()
        dc.SetFont(font)
        dc.DrawText(name, rect.x + 38, rect.y + (rect.height - dc.GetCharHeight()) // 2)
    def OnDrawSeparator(self, _dc: wx.DC, _rect: wx.Rect, _n: int) -> None:
        return

class SettingsForm:

    def __init__(self, theme: ThemeManager) -> None:
        self.theme = theme
        self.widgets: dict[str, wx.Window] = {}
        self._combo_values: dict[str, list[tuple[str, str]]] = {}
        self._helpers: list[wx.StaticText] = []
        self._label_font = wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)

    def build_page(self, parent: wx.Window, name: str) -> wx.Window:
        panel = scrolled.ScrolledPanel(parent, style=wx.BORDER_NONE)
        self.theme.apply_to_panel(panel)
        outer = wx.BoxSizer(wx.VERTICAL)
        form = wx.BoxSizer(wx.VERTICAL)
        outer.Add(form, 1, wx.EXPAND | wx.ALL, 24)
        panel.SetSizer(outer)
        panel.SetupScrolling(scroll_x=False, scroll_y=True)
        builders = {
            "Input": self._build_input,
            "Sections": self._build_grouping,
            "Audio": self._build_audio,
            "Output": self._build_output,
            "Advanced": self._build_advanced,
        }
        builders[name](panel, form)
        form.AddStretchSpacer(1)
        panel.Bind(wx.EVT_SIZE, self._on_size)
        return panel

    def _on_size(self, event: wx.SizeEvent) -> None:
        width = max(event.GetSize().GetWidth() - 48 - _LABEL_WIDTH - 16, 160)
        for helper in self._helpers:
            helper.Wrap(width)
        event.Skip()

    def _section(self, panel: wx.Window, form: wx.BoxSizer, title: str) -> wx.FlexGridSizer:
        if form.GetItemCount():
            form.AddSpacer(20)
        heading = wx.StaticText(panel, label=title)
        heading.SetFont(self._label_font.Bold())
        heading.SetForegroundColour(self.theme.fg_color)
        form.Add(heading, 0, wx.BOTTOM, 8)

        grid = wx.FlexGridSizer(cols=2, vgap=10, hgap=12)
        grid.AddGrowableCol(1, 1)
        form.Add(grid, 0, wx.EXPAND | wx.BOTTOM, 4)
        return grid
    def _helper_row(self, panel: wx.Window, grid: wx.FlexGridSizer, text: str) -> None:
        grid.Add((0, 0), 0)
        label = wx.StaticText(panel, label=text)
        label.SetForegroundColour(self.theme.muted_fg_color)
        small = self._label_font.Smaller()
        label.SetFont(small)
        self._helpers.append(label)
        grid.Add(label, 0, wx.EXPAND | wx.TOP, -4)

    def _label(self, panel: wx.Window, text: str) -> wx.StaticText:
        label = wx.StaticText(panel, label=text, style=wx.ALIGN_RIGHT)
        label.SetMinSize((_LABEL_WIDTH, -1))
        label.SetForegroundColour(self.theme.fg_color)
        return label

    def _add_row(self, panel: wx.Window, grid: wx.FlexGridSizer, label: str, widget: wx.Window) -> None:
        caption = self._label(panel, label)
        grid.Add(caption, 0, wx.ALIGN_RIGHT | wx.ALIGN_CENTER_VERTICAL)
        widget.SetMinSize((_CONTROL_MIN, -1))
        grid.Add(widget, 0, wx.EXPAND | wx.ALIGN_CENTER_VERTICAL)

    def _check(
        self,
        panel: wx.Window,
        grid: wx.FlexGridSizer,
        attr: str,
        label: str,
    ) -> None:

        grid.Add((0, 0), 0)
        widget = wx.CheckBox(panel, label=label)
        grid.Add(widget, 0, wx.ALIGN_CENTER_VERTICAL)
        self.widgets[attr] = widget

    def _line(self, panel: wx.Window, grid: wx.FlexGridSizer, attr: str, label: str) -> None:
        field = wx.TextCtrl(panel)
        self._add_row(panel, grid, label, field)
        self.widgets[attr] = field

    def _combo(
        self,
        panel: wx.Window,
        grid: wx.FlexGridSizer,
        attr: str,
        label: str,
        values: list[tuple[str, str]],
    ) -> None:
        widget = wx.Choice(panel, choices=[text for text, _ in values])
        self._add_row(panel, grid, label, widget)
        self.widgets[attr] = widget
        self._combo_values[attr] = values

    def _int(
        self,
        panel: wx.Window,
        grid: wx.FlexGridSizer,
        attr: str,
        label: str,
        minimum: int,
        maximum: int,
    ) -> None:
        widget = wx.SpinCtrl(panel, min=minimum, max=maximum)
        self._add_row(panel, grid, label, widget)
        self.widgets[attr] = widget

    def _float(
        self,
        panel: wx.Window,
        grid: wx.FlexGridSizer,
        attr: str,
        label: str,
        minimum: float,
        maximum: float,
        digits: int = 2,
    ) -> None:
        widget = wx.SpinCtrlDouble(panel, min=minimum, max=maximum, inc=0.25)
        widget.SetDigits(digits)
        self._add_row(panel, grid, label, widget)
        self.widgets[attr] = widget

    def _build_input(self, panel: wx.Window, form: wx.BoxSizer) -> None:
        grid = self._section(panel, form, "Scanning")
        self._check(panel, grid, "recursive_scan", "Scan folders recursively")
        self._line(panel, grid, "accepted_extensions", "Accepted extensions:")
        self._helper_row(panel, grid, "Comma-separated, e.g. wav, flac, m4a, ogg, trm, mp3")
        self._combo(
            panel,
            grid,
            "duplicate_preference",
            "When MP3 and TRM match:",
            [("Prefer MP3", "mp3"), ("Prefer TRM", "trm"), ("Keep both", "error")],
        )
        self._line(panel, grid, "ignore_patterns", "Ignore patterns:")
        self._int(panel, grid, "minimum_file_size", "Minimum file size (bytes):", 0, 100_000_000)

        grid2 = self._section(panel, form, "Filename Parsing")
        self._line(panel, grid2, "filename_regex", "Regular expression:")

    def _build_grouping(self, panel: wx.Window, form: wx.BoxSizer) -> None:
        grid = self._section(panel, form, "Grouping")
        self._combo(
            panel,
            grid,
            "output_grouping",
            "Primary grouping:",
            [
                ("Section", "section"),
                ("Day", "day"),
                ("Room and day", "room_day"),
                ("Whole selection", "whole"),
            ],
        )
        self._check(panel, grid, "emit_sections", "Write one file per section")
        self._check(panel, grid, "emit_day_rollups", "Also write per-day rollups")
        self._check(panel, grid, "emit_whole_rollup", "Also write one whole-selection rollup")

        grid2 = self._section(panel, form, "Gaps & Splits")
        self._float(panel, grid2, "gap_threshold_minutes", "Gap threshold (minutes):", 0, 1440)
        self._helper_row(panel, grid2, "A pause longer than this starts a new section (default 15).")
        self._combo(
            panel,
            grid2,
            "gap_action",
            "Gap action:",
            [
                ("Start a new section", "new_section"),
                ("Drop gap / concatenate", "drop"),
                ("Insert matching silence", "insert_silence"),
            ],
        )
        self._float(panel, grid2, "silence_cap_minutes", "Maximum inserted silence (min):", 0, 1440)
        self._check(panel, grid2, "split_on_room_change", "Split when courtroom changes")
        self._check(panel, grid2, "split_on_day_change", "Split when calendar day changes")
        self._float(
            panel, grid2, "max_section_minutes", "Maximum section length (0 = off):", 0, 10080
        )

    def _build_audio(self, panel: wx.Window, form: wx.BoxSizer) -> None:
        grid = self._section(panel, form, "Channels")
        self._combo(
            panel,
            grid,
            "channel_mode",
            "Channel mode:",
            [
                ("Stereo downmix", "stereo"),
                ("Mono mix", "mono"),
                ("Keep original", "keep"),
                ("Selected channels", "selected"),
            ],
        )
        self._line(panel, grid, "selected_channels", "Selected channels:")
        self._helper_row(panel, grid, "Comma-separated indices, e.g. 0,1,3")
        self._line(panel, grid, "channel_gains_db", "Channel gains:")
        self._helper_row(panel, grid, "e.g. 0:0,1:-3")

        grid2 = self._section(panel, form, "Format")
        self._combo(
            panel,
            grid2,
            "sample_rate",
            "Sample rate:",
            [
                ("Keep/default", "0"),
                ("22,050 Hz", "22050"),
                ("24,000 Hz", "24000"),
                ("44,100 Hz", "44100"),
                ("48,000 Hz", "48000"),
                ("96,000 Hz", "96000"),
            ],
        )
        self._combo(
            panel,
            grid2,
            "wav_bit_depth",
            "WAV bit depth:",
            [("16-bit", "16"), ("24-bit", "24"), ("32-bit", "32")],
        )

        grid3 = self._section(panel, form, "Processing")
        self._check(panel, grid3, "normalize_loudness", "Normalize loudness (EBU R128)")
        self._float(panel, grid3, "loudness_lufs", "Loudness target (LUFS):", -70, -5)
        self._float(panel, grid3, "high_pass_hz", "High-pass filter (0 = off):", 0, 1000)
        self._int(panel, grid3, "fade_in_ms", "Fade in (ms):", 0, 30000)
        self._int(panel, grid3, "fade_out_ms", "Fade out (ms):", 0, 30000)
        self._check(panel, grid3, "trim_silence", "Trim leading/trailing silence")
        self._float(panel, grid3, "silence_threshold_db", "Silence threshold (dB):", -100, 0)
        self._float(panel, grid3, "silence_min_duration", "Minimum silence (sec):", 0, 30)

    def _build_output(self, panel: wx.Window, form: wx.BoxSizer) -> None:
        grid = self._section(panel, form, "Destination")
        self._combo(
            panel,
            grid,
            "output_format",
            "Format:",
            [
                ("MP3", "mp3"),
                ("WAV", "wav"),
                ("FLAC", "flac"),
                ("M4A/AAC", "m4a"),
                ("Opus", "opus"),
            ],
        )
        self._line(panel, grid, "output_directory", "Output directory:")
        self._helper_row(panel, grid, "Leave blank to write beside the source in a _stitched folder.")
        self._line(panel, grid, "filename_template", "Filename template:")
        self._combo(
            panel,
            grid,
            "overwrite_policy",
            "Existing files:",
            [("Add numeric suffix", "suffix"), ("Overwrite", "overwrite"), ("Skip", "skip")],
        )

        grid2 = self._section(panel, form, "Encoding")
        self._line(panel, grid2, "mp3_bitrate", "MP3 bitrate:")
        self._check(panel, grid2, "use_mp3_vbr", "Use MP3 variable bitrate")
        self._int(panel, grid2, "mp3_vbr_quality", "MP3 VBR quality (0 best):", 0, 9)
        self._line(panel, grid2, "aac_bitrate", "AAC bitrate:")
        self._line(panel, grid2, "opus_bitrate", "Opus bitrate:")

        grid3 = self._section(panel, form, "Extras")
        self._check(panel, grid3, "keep_temporary_files", "Keep temporary files")
        self._int(panel, grid3, "parallel_jobs", "Parallel jobs:", 1, 8)
        self._check(panel, grid3, "write_json_manifest", "Write JSON manifest")
        self._check(panel, grid3, "write_csv_manifest", "Write CSV manifest")
        self._check(panel, grid3, "write_log", "Write processing log")

    def _build_advanced(self, panel: wx.Window, form: wx.BoxSizer) -> None:
        grid = self._section(panel, form, "Tools")
        self._line(panel, grid, "ffmpeg_path", "ffmpeg executable:")
        self._line(panel, grid, "ffprobe_path", "ffprobe executable:")
        self._line(panel, grid, "temp_directory", "Temporary directory:")

        grid2 = self._section(panel, form, "Appearance")
        self._combo(
            panel,
            grid2,
            "theme",
            "Appearance:",
            [("System", "system"), ("Light", "light"), ("Dark", "dark")],
        )
        self._check(panel, grid2, "dry_run", "Dry run (show commands only)")

    def set_config(self, config: JobConfig) -> None:
        data = config.to_dict()
        for attr, widget in self.widgets.items():
            value = data[attr]
            if isinstance(widget, wx.CheckBox):
                widget.SetValue(bool(value))
            elif isinstance(widget, wx.SpinCtrl):
                widget.SetValue(int(value))
            elif isinstance(widget, wx.SpinCtrlDouble):
                widget.SetValue(float(value))
            elif isinstance(widget, wx.Choice):
                lookup = str(value)
                choices = self._combo_values[attr]
                index = next((i for i, (_, raw) in enumerate(choices) if raw == lookup), 0)
                widget.SetSelection(index)
            elif isinstance(value, list):
                widget.SetValue(",".join(map(str, value)))
            elif isinstance(value, dict):
                widget.SetValue(",".join(f"{key}:{val}" for key, val in value.items()))
            else:
                widget.SetValue(str(value))

    def config(self) -> JobConfig:
        data: dict[str, Any] = {}
        defaults = JobConfig().to_dict()
        for attr, widget in self.widgets.items():
            if isinstance(widget, wx.CheckBox):
                value: Any = widget.GetValue()
            elif isinstance(widget, (wx.SpinCtrl, wx.SpinCtrlDouble)):
                value = widget.GetValue()
            elif isinstance(widget, wx.Choice):
                index = max(widget.GetSelection(), 0)
                value = self._combo_values[attr][index][1]
                if isinstance(defaults[attr], int):
                    value = int(value)
            else:
                value = widget.GetValue().strip()
                if isinstance(defaults[attr], list):
                    values = [item.strip() for item in value.split(",") if item.strip()]
                    value = (
                        [int(item) for item in values] if attr == "selected_channels" else values
                    )
                elif isinstance(defaults[attr], dict):
                    value = {}
                    for item in widget.GetValue().split(","):
                        if ":" in item:
                            key, number = item.split(":", 1)
                            value[key.strip()] = float(number)
            data[attr] = value
        return JobConfig.from_dict(data)

class PreferencesWindow(wx.Frame):

    CATEGORIES = ("Input", "Sections", "Audio", "Output", "Advanced")

    def __init__(
        self,
        parent: wx.Window,
        theme: ThemeManager,
        config: JobConfig,
        on_apply: CategoryCallback,
    ) -> None:
        super().__init__(
            parent,
            title="Preferences",
            size=(780, 560),
            style=wx.DEFAULT_FRAME_STYLE & ~(wx.RESIZE_BORDER | wx.MAXIMIZE_BOX),
        )
        self.theme = theme
        self.on_apply = on_apply
        self.form = SettingsForm(theme)
        self.theme.apply_to_window(self)
        self._build(config)
        self.CentreOnParent()
        self.Bind(wx.EVT_CLOSE, self._on_close)

    def _build(self, config: JobConfig) -> None:
        root = wx.Panel(self)
        self.theme.apply_to_panel(root)
        layout = wx.BoxSizer(wx.VERTICAL)

        body = wx.BoxSizer(wx.HORIZONTAL)

        side_wrap = wx.Panel(root)
        side_wrap.SetBackgroundColour(self.theme.sidebar_bg)
        self.theme.apply_to_panel(side_wrap)
        side_sizer = wx.BoxSizer(wx.VERTICAL)
        self.sidebar = SidebarList(side_wrap, self.CATEGORIES, self.theme)
        self.sidebar.Bind(wx.EVT_LISTBOX, self._on_category)
        self.sidebar.Bind(wx.EVT_SET_FOCUS, self._on_sidebar_focus)
        self.sidebar.Bind(wx.EVT_KILL_FOCUS, self._on_sidebar_focus)
        side_sizer.Add(self.sidebar, 1, wx.EXPAND | wx.TOP | wx.BOTTOM, 8)
        side_wrap.SetSizer(side_sizer)
        side_wrap.SetMinSize((_SIDEBAR_WIDTH + 8, -1))
        body.Add(side_wrap, 0, wx.EXPAND)

        divider = wx.Panel(root, size=(1, -1))
        divider.SetBackgroundColour(self.theme.separator_color)
        body.Add(divider, 0, wx.EXPAND)

        self.pages = wx.Simplebook(root)
        for name in self.CATEGORIES:
            self.pages.AddPage(self.form.build_page(self.pages, name), name)
        body.Add(self.pages, 1, wx.EXPAND)
        layout.Add(body, 1, wx.EXPAND)

        footer = wx.BoxSizer(wx.HORIZONTAL)
        footer.AddStretchSpacer(1)
        done = wx.Button(root, wx.ID_OK, "Done")
        if wx.Platform == "__WXMAC__":
            done.SetDefault()
        done.Bind(wx.EVT_BUTTON, self._on_done)
        footer.Add(done, 0)
        layout.Add(footer, 0, wx.EXPAND | wx.ALL, 16)

        root.SetSizer(layout)
        frame_sizer = wx.BoxSizer(wx.VERTICAL)
        frame_sizer.Add(root, 1, wx.EXPAND)
        self.SetSizer(frame_sizer)

        self.form.set_config(config)
        self.sidebar.SetSelection(0)
        self.pages.SetSelection(0)

    def _on_category(self, _event: wx.CommandEvent) -> None:
        index = self.sidebar.GetSelection()
        if index != wx.NOT_FOUND:
            self.pages.SetSelection(index)
            self.sidebar.Refresh()

    def _on_sidebar_focus(self, event: wx.FocusEvent) -> None:
        self.sidebar.Refresh()
        event.Skip()

    def _on_done(self, _event: wx.CommandEvent) -> None:
        config = self.form.config()
        errors = config.validate()
        if errors:
            wx.MessageBox("\n".join(errors), "Invalid settings", wx.OK | wx.ICON_WARNING, self)
            return
        self.on_apply(config)
        self.Close()

    def _on_close(self, event: wx.CloseEvent) -> None:

        event.Skip()
