from __future__ import annotations

from typing import ClassVar

import wx
import wx.grid

from ..models import Section, Segment
from .theme_manager import ThemeManager

class PreviewTable(wx.grid.Grid):

    COL_USE: ClassVar[str] = "use"
    COL_SECTION: ClassVar[str] = "section"
    COL_ROOM: ClassVar[str] = "room"
    COL_START: ClassVar[str] = "start"
    COL_END: ClassVar[str] = "end"
    COL_DURATION: ClassVar[str] = "duration"
    COL_GAP: ClassVar[str] = "gap"
    COL_FILE: ClassVar[str] = "file"

    LABELS: ClassVar[dict[str, str]] = {
        COL_USE: "Use",
        COL_SECTION: "Section",
        COL_ROOM: "Room",
        COL_START: "Start",
        COL_END: "End",
        COL_DURATION: "Duration",
        COL_GAP: "Gap after",
        COL_FILE: "File",
    }

    def __init__(self, parent: wx.Window, theme: ThemeManager) -> None:
        super().__init__(parent)
        self.theme = theme
        self._segments: list[Segment] = []
        self._columns: list[str] = [
            self.COL_USE,
            self.COL_START,
            self.COL_END,
            self.COL_DURATION,
            self.COL_GAP,
            self.COL_FILE,
        ]
        self.CreateGrid(0, len(self._columns))
        self._apply_headers()
        self.SetRowLabelSize(0)
        self.SetDefaultRowSize(26, resizeExistingRows=True)
        self.SetColLabelSize(28)
        self.EnableEditing(True)
        self.SetSelectionMode(wx.grid.Grid.SelectRows)
        self.SetGridLineColour(theme.grid_line_color)
        self.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self._on_cell_changed)
        self.Bind(wx.grid.EVT_GRID_CELL_LEFT_CLICK, self._on_cell_click)
        theme.apply_to_grid(self)

    def _apply_headers(self) -> None:
        for index, key in enumerate(self._columns):
            self.SetColLabelValue(index, self.LABELS[key])

    def _rebuild_columns(self, columns: list[str]) -> None:
        if columns == self._columns:
            return
        current_cols = self.GetNumberCols()
        needed = len(columns)
        if current_cols < needed:
            self.AppendCols(needed - current_cols)
        elif current_cols > needed:
            self.DeleteCols(0, current_cols - needed)
        self._columns = columns
        self._apply_headers()

    def set_sections(self, sections: list[Section]) -> None:
        self._segments = [segment for section in sections for segment in section.segments]
        columns = self._visible_columns(self._segments, sections)
        self._rebuild_columns(columns)

        current = self.GetNumberRows()
        needed = len(self._segments)
        if current < needed:
            self.AppendRows(needed - current)
        elif current > needed:
            self.DeleteRows(0, current - needed)

        previous_section = None
        use_col = self._columns.index(self.COL_USE)
        for row, segment in enumerate(self._segments):
            values = self._row_values(segment)
            break_row = previous_section is not None and previous_section != segment.section_id
            for column, value in enumerate(values):
                self.SetReadOnly(row, column, column != use_col)
                if column == use_col:
                    self.SetCellEditor(row, column, wx.grid.GridCellBoolEditor())
                    self.SetCellRenderer(row, column, wx.grid.GridCellBoolRenderer())
                    self.SetCellValue(row, column, "1" if segment.included else "")
                else:
                    self.SetCellValue(row, column, value)
                bg = (
                    self.theme.section_break_color
                    if break_row
                    else self.theme.grid_bg_color
                )
                self.SetCellBackgroundColour(row, column, bg)
                self.SetCellTextColour(row, column, self.theme.grid_fg_color)
            previous_section = segment.section_id

        self.AutoSizeColumns(False)
        if self.COL_USE in self._columns:
            self.SetColSize(self._columns.index(self.COL_USE), 44)
        if self.COL_FILE in self._columns:
            file_col = self._columns.index(self.COL_FILE)
            self.SetColSize(file_col, max(self.GetColSize(file_col), 200))

    def _visible_columns(self, segments: list[Segment], sections: list[Section]) -> list[str]:
        columns = [self.COL_USE]
        if len(sections) > 1:
            columns.append(self.COL_SECTION)
        rooms = {segment.room for segment in segments}
        if len(rooms) > 1:
            columns.append(self.COL_ROOM)
        columns.extend(
            [self.COL_START, self.COL_END, self.COL_DURATION, self.COL_GAP, self.COL_FILE]
        )
        return columns

    def _row_values(self, segment: Segment) -> list[str]:
        mapping = {
            self.COL_USE: "1" if segment.included else "",
            self.COL_SECTION: str(segment.section_id),
            self.COL_ROOM: segment.room,
            self.COL_START: segment.started_at.strftime("%Y-%m-%d %H:%M:%S"),
            self.COL_END: segment.ended_at.strftime("%H:%M:%S") if segment.ended_at else "—",
            self.COL_DURATION: _duration(segment.duration_seconds),
            self.COL_GAP: _duration(segment.gap_after_seconds),
            self.COL_FILE: segment.path.name,
        }
        return [mapping[key] for key in self._columns]

    def selected_location(self) -> tuple[int, int] | None:
        rows = self.GetSelectedRows()
        if not rows:
            cell = self.GetGridCursorRow()
            if cell < 0 or cell >= len(self._segments):
                return None
            rows = [cell]
        segment = self._segments[rows[0]]
        same_section = [item for item in self._segments if item.section_id == segment.section_id]
        return segment.section_id - 1, same_section.index(segment)

    def summary_bits(self) -> list[str]:
        if not self._segments:
            return []
        bits: list[str] = []
        rooms = {segment.room for segment in self._segments}
        if len(rooms) == 1:
            room = next(iter(rooms))
            if room and room != "Unknown":
                bits.append(room)
        channels = {segment.channels for segment in self._segments if segment.channels}
        if len(channels) == 1:
            ch = next(iter(channels))
            bits.append("Mono" if ch == 1 else "Stereo" if ch == 2 else f"{ch} ch")
        formats = {segment.extension.lstrip(".").upper() for segment in self._segments}
        if len(formats) == 1:
            bits.append(next(iter(formats)))
        return bits

    def _on_cell_click(self, event: wx.grid.GridEvent) -> None:
        use_col = self._columns.index(self.COL_USE) if self.COL_USE in self._columns else -1
        if event.GetCol() == use_col and event.GetRow() < len(self._segments):
            row = event.GetRow()
            included = not self._segments[row].included
            self._segments[row].included = included
            self.SetCellValue(row, use_col, "1" if included else "")
            return
        event.Skip()

    def _on_cell_changed(self, event: wx.grid.GridEvent) -> None:
        use_col = self._columns.index(self.COL_USE) if self.COL_USE in self._columns else -1
        if event.GetCol() != use_col or event.GetRow() >= len(self._segments):
            event.Skip()
            return
        value = self.GetCellValue(event.GetRow(), use_col)
        self._segments[event.GetRow()].included = value in {"1", "True", "true", "Yes"}
        event.Skip()

def _duration(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    sign = "-" if seconds < 0 else ""
    total = int(abs(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{sign}{hours:02d}:{minutes:02d}:{secs:02d}"
