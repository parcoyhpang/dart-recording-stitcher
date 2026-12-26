from __future__ import annotations

import wx
import wx.grid

class ThemeManager:

    def __init__(self, preference: str = "system") -> None:
        self.preference = preference
        self._apply_app_appearance(preference)
        self.is_dark_mode = self._resolve_dark(preference)
        self._build_palette()

    def refresh(self, preference: str | None = None) -> None:
        if preference is not None:
            self.preference = preference
        self._apply_app_appearance(self.preference)
        self.is_dark_mode = self._resolve_dark(self.preference)
        self._build_palette()

    def _resolve_dark(self, preference: str) -> bool:
        if preference == "dark":
            return True
        if preference == "light":
            return False
        return self._detect_system_dark()

    @staticmethod
    def _apply_app_appearance(preference: str) -> None:
        """Switch native controls to match the chosen theme.

        Without this, forcing Light while the OS is in Dark Mode (or vice versa)
        leaves native labels and fields drawing light text on a light background.
        """
        app = wx.GetApp()
        if app is None or not hasattr(app, "SetAppearance"):
            return
        appearance = {
            "light": wx.App.Appearance.Light,
            "dark": wx.App.Appearance.Dark,
        }.get(preference, wx.App.Appearance.System)
        try:
            app.SetAppearance(appearance)
        except Exception:
            pass

    @staticmethod
    def _detect_system_dark() -> bool:
        try:
            if wx.SystemSettings.GetAppearance().IsDark():
                return True
        except Exception:
            pass
        bg = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW)
        return (bg.Red() + bg.Green() + bg.Blue()) / 3 < 128

    def _build_palette(self) -> None:
        if self.preference == "light":
            self.bg_color = wx.Colour(246, 246, 248)
            self.fg_color = wx.Colour(28, 28, 30)
            self.muted_fg_color = wx.Colour(110, 110, 115)
            self.separator_color = wx.Colour(210, 210, 215)
            self.grid_bg_color = wx.Colour(255, 255, 255)
            self.grid_fg_color = wx.Colour(28, 28, 30)
            self.grid_header_bg_color = wx.Colour(242, 242, 244)
            self.grid_header_fg_color = wx.Colour(28, 28, 30)
            self.grid_line_color = wx.Colour(220, 220, 225)
            self.grid_selection_bg_color = wx.Colour(0, 122, 255)
            self.grid_selection_fg_color = wx.Colour(255, 255, 255)
            self.section_break_color = wx.Colour(232, 242, 248)
            self.sidebar_bg = wx.Colour(236, 236, 238)
            return
        if self.preference == "dark":
            self.bg_color = wx.Colour(30, 30, 32)
            self.fg_color = wx.Colour(235, 235, 240)
            self.muted_fg_color = wx.Colour(150, 150, 155)
            self.separator_color = wx.Colour(70, 70, 75)
            self.grid_bg_color = wx.Colour(40, 40, 42)
            self.grid_fg_color = wx.Colour(235, 235, 240)
            self.grid_header_bg_color = wx.Colour(45, 45, 48)
            self.grid_header_fg_color = wx.Colour(235, 235, 240)
            self.grid_line_color = wx.Colour(60, 60, 65)
            self.grid_selection_bg_color = wx.Colour(0, 122, 255)
            self.grid_selection_fg_color = wx.Colour(255, 255, 255)
            self.section_break_color = wx.Colour(40, 55, 68)
            self.sidebar_bg = wx.Colour(45, 45, 48)
            return

        self.bg_color = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW)
        self.fg_color = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT)
        self.muted_fg_color = wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT)
        self.separator_color = wx.SystemSettings.GetColour(wx.SYS_COLOUR_3DSHADOW)
        self.grid_bg_color = wx.SystemSettings.GetColour(wx.SYS_COLOUR_LISTBOX)
        self.grid_fg_color = wx.SystemSettings.GetColour(wx.SYS_COLOUR_LISTBOXTEXT)
        self.grid_header_bg_color = wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNFACE)
        self.grid_header_fg_color = wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNTEXT)
        self.grid_line_color = wx.SystemSettings.GetColour(wx.SYS_COLOUR_3DLIGHT)
        self.grid_selection_bg_color = wx.SystemSettings.GetColour(wx.SYS_COLOUR_HIGHLIGHT)
        self.grid_selection_fg_color = wx.SystemSettings.GetColour(wx.SYS_COLOUR_HIGHLIGHTTEXT)
        if self.is_dark_mode:
            self.section_break_color = wx.Colour(40, 55, 68)
            self.sidebar_bg = wx.Colour(45, 45, 48)
        else:
            self.section_break_color = wx.Colour(232, 242, 248)
            self.sidebar_bg = wx.Colour(236, 236, 238)

    def apply_to_window(self, window: wx.Window) -> None:

        if self.preference == "system":
            return
        window.SetBackgroundColour(self.bg_color)
        window.SetForegroundColour(self.fg_color)

    def apply_to_panel(self, panel: wx.Window) -> None:
        self.apply_to_window(panel)

    def apply_to_grid(self, grid: wx.grid.Grid) -> None:
        grid.SetDefaultCellBackgroundColour(self.grid_bg_color)
        grid.SetDefaultCellTextColour(self.grid_fg_color)
        grid.SetLabelBackgroundColour(self.grid_header_bg_color)
        grid.SetLabelTextColour(self.grid_header_fg_color)
        grid.SetGridLineColour(self.grid_line_color)
        grid.SetSelectionBackground(self.grid_selection_bg_color)
        grid.SetSelectionForeground(self.grid_selection_fg_color)
