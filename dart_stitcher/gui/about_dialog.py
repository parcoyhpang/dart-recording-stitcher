from __future__ import annotations

import math
import random
import webbrowser
from datetime import UTC, datetime

import wx

from ..resources import load_app_icon
from .theme_manager import ThemeManager

APP_NAME = "DART Recording Stitcher"
APP_VERSION = "0.1.0"
AUTHOR_NAME = "Parco Y.H. Pang"
WEBSITE_URL = "https://parcopang.com"
GITHUB_URL = "https://github.com/parcoyhpang"

TAGLINE = (
    "Built with ❤️ by a Hong Kong law student who is fed up with dealing "
    "the awful recording CDs from court"
)

MIT_LICENSE = """MIT License

Copyright (c) {year} {author}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

_CONFETTI_COLOURS = (
    wx.Colour(255, 99, 132),
    wx.Colour(54, 210, 180),
    wx.Colour(255, 206, 86),
    wx.Colour(75, 180, 255),
    wx.Colour(255, 140, 90),
    wx.Colour(180, 140, 255),
    wx.Colour(100, 230, 140),
)

_about_window: AboutWindow | None = None

class ConfettiPiece:
    __slots__ = ("colour", "h", "rot", "shape", "spin", "vx", "vy", "w", "x", "y")

    def __init__(self, width: int, height: int) -> None:
        self.x = random.uniform(0, max(width, 1))
        self.y = random.uniform(-height * 0.4, height * 0.15)
        self.vx = random.uniform(-0.6, 0.6)
        self.vy = random.uniform(0.8, 2.4)
        self.w = random.uniform(4, 9)
        self.h = random.uniform(3, 7)
        self.rot = random.uniform(0, math.pi * 2)
        self.spin = random.uniform(-0.12, 0.12)
        self.colour = random.choice(_CONFETTI_COLOURS)
        self.shape = random.choice(("rect", "circle"))

    def step(self, width: int, height: int) -> None:
        self.x += self.vx
        self.y += self.vy
        self.rot += self.spin
        self.vx += math.sin(self.y * 0.02) * 0.02
        if self.y > height + 12:
            self.y = -10
            self.x = random.uniform(0, max(width, 1))
            self.vy = random.uniform(0.8, 2.4)

class ConfettiBanner(wx.Panel):

    def __init__(self, parent: wx.Window, *, dark: bool = False) -> None:
        super().__init__(parent, size=(-1, 120))
        self._dark = dark
        self._pieces: list[ConfettiPiece] = []
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda _e: None)
        self.Bind(wx.EVT_SIZE, self._on_size)
        self._timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_tick, self._timer)
        self._timer.Start(28)
        wx.CallAfter(self._spawn)

    def Destroy(self) -> bool:
        if self._timer.IsRunning():
            self._timer.Stop()
        return super().Destroy()

    def _spawn(self) -> None:
        width, height = self.GetClientSize()
        self._pieces = [ConfettiPiece(width, height) for _ in range(42)]

    def _on_size(self, event: wx.SizeEvent) -> None:
        if not self._pieces:
            self._spawn()
        self.Refresh(False)
        event.Skip()

    def _on_tick(self, _event: wx.TimerEvent) -> None:
        width, height = self.GetClientSize()
        for piece in self._pieces:
            piece.step(width, height)
        self.Refresh(False)

    def _on_paint(self, _event: wx.PaintEvent) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        width, height = self.GetClientSize()
        if width <= 0 or height <= 0:
            return
        for y in range(height):
            t = y / max(height - 1, 1)
            if self._dark:

                r = int(210 - 50 * t)
                g = int(90 + 55 * t)
                b = int(95 + 75 * t)
            else:
                r = int(255 - 70 * t)
                g = int(120 + 70 * t)
                b = int(110 + 90 * t)
            dc.SetPen(wx.Pen(wx.Colour(r, g, b)))
            dc.DrawLine(0, y, width, y)

        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return
        wash_top = wx.Colour(255, 255, 255, 40 if self._dark else 50)
        wash = gc.CreateLinearGradientBrush(
            0, 0, 0, height, wash_top, wx.Colour(255, 255, 255, 0)
        )
        gc.SetBrush(wash)
        gc.SetPen(wx.NullPen)
        gc.DrawRectangle(0, 0, width, height)

        for piece in self._pieces:
            gc.PushState()
            gc.Translate(piece.x, piece.y)
            gc.Rotate(piece.rot)
            gc.SetBrush(wx.Brush(piece.colour))
            gc.SetPen(wx.NullPen)
            if piece.shape == "circle":
                gc.DrawEllipse(-piece.w / 2, -piece.h / 2, piece.w, piece.h)
            else:
                gc.DrawRoundedRectangle(-piece.w / 2, -piece.h / 2, piece.w, piece.h, 1.2)
            gc.PopState()

        font = wx.Font(16, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD)
        gc.SetFont(font, wx.Colour(255, 255, 255))
        tw, th = gc.GetTextExtent(APP_NAME)
        gc.DrawText(APP_NAME, (width - tw) / 2, (height - th) / 2 - 6)
        small = wx.Font(11, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL)
        gc.SetFont(small, wx.Colour(255, 255, 255, 220))
        label = f"v{APP_VERSION}  ·  local only"
        tw2, _th2 = gc.GetTextExtent(label)
        gc.DrawText(label, (width - tw2) / 2, (height - th) / 2 + th)

class AboutWindow(wx.Frame):

    def __init__(
        self,
        parent: wx.Window | None = None,
        theme: ThemeManager | None = None,
    ) -> None:
        style = wx.DEFAULT_FRAME_STYLE & ~(wx.RESIZE_BORDER | wx.MAXIMIZE_BOX | wx.MINIMIZE_BOX)
        super().__init__(parent, title="About this app", size=(480, 640), style=style)
        preference = "system"
        if theme is not None:
            preference = theme.preference
        elif parent is not None and hasattr(parent, "theme"):
            preference = parent.theme.preference
        self.theme = ThemeManager(preference)
        self._secret = 0
        icon = load_app_icon()
        if icon is not None:
            self.SetIcon(icon)
        self._build()
        if parent:
            self.CentreOnParent()
        else:
            self.Centre()
        self.Bind(wx.EVT_CLOSE, self._on_close)

    def _paint(self, window: wx.Window) -> None:
        window.SetBackgroundColour(self.theme.bg_color)
        window.SetForegroundColour(self.theme.fg_color)

    def _label(self, parent: wx.Window, text: str, *, bold: bool = False, muted: bool = False) -> wx.StaticText:
        ctrl = wx.StaticText(parent, label=text, style=wx.ALIGN_CENTER_HORIZONTAL)
        ctrl.SetBackgroundColour(self.theme.bg_color)
        ctrl.SetForegroundColour(
            self.theme.muted_fg_color if muted else self.theme.fg_color
        )
        try:
            ctrl.SetThemeEnabled(False)
        except Exception:
            pass
        if bold:
            ctrl.SetFont(
                wx.Font(12, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD)
            )
        return ctrl

    def _build(self) -> None:
        self._paint(self)
        root = wx.Panel(self)
        self._paint(root)
        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(ConfettiBanner(root, dark=self.theme.is_dark_mode), 0, wx.EXPAND)

        body = wx.Panel(root)
        self._paint(body)
        body_sizer = wx.BoxSizer(wx.VERTICAL)

        blurb = self._label(
            body,
            "Rebuild segmented DART/FTR court recordings on your Mac.\n"
            "Nothing is uploaded. Ever.",
        )
        body_sizer.Add(blurb, 0, wx.EXPAND | wx.TOP, 18)

        tag = self._label(body, TAGLINE, muted=True)
        tag.Wrap(400)
        body_sizer.Add(tag, 0, wx.EXPAND | wx.TOP, 12)

        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.AddStretchSpacer(1)
        github = wx.Button(body, label="GitHub")
        website = wx.Button(body, label="Website")
        github.Bind(wx.EVT_BUTTON, lambda _e: webbrowser.open(GITHUB_URL))
        website.Bind(wx.EVT_BUTTON, lambda _e: webbrowser.open(WEBSITE_URL))
        buttons.Add(github, 0, wx.RIGHT, 8)
        buttons.Add(website, 0)
        buttons.AddStretchSpacer(1)
        body_sizer.Add(buttons, 0, wx.EXPAND | wx.TOP, 16)

        license_label = self._label(body, "MIT License", bold=True)
        body_sizer.Add(license_label, 0, wx.TOP, 18)

        year = datetime.now(UTC).year
        self.license_text = wx.TextCtrl(
            body,
            value=MIT_LICENSE.format(year=year, author=AUTHOR_NAME),
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_DONTWRAP | wx.BORDER_THEME,
        )
        self.license_text.SetMinSize((-1, 180))
        self.license_text.SetFont(
            wx.Font(11, wx.FONTFAMILY_TELETYPE, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL)
        )
        self.license_text.SetBackgroundColour(self.theme.grid_bg_color)
        self.license_text.SetForegroundColour(self.theme.grid_fg_color)
        body_sizer.Add(self.license_text, 1, wx.EXPAND | wx.TOP, 8)

        year_line = self._label(body, f"© {year} {AUTHOR_NAME}", muted=True)
        year_line.SetCursor(wx.Cursor(wx.CURSOR_HAND))
        year_line.Bind(wx.EVT_LEFT_UP, self._on_secret)
        body_sizer.Add(year_line, 0, wx.EXPAND | wx.TOP, 12)

        body.SetSizer(body_sizer)
        outer.Add(body, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 24)

        done = wx.Button(root, wx.ID_OK, "Done")
        done.Bind(wx.EVT_BUTTON, lambda _e: self.Close())
        if wx.Platform == "__WXMAC__":
            done.SetDefault()
        outer.Add(done, 0, wx.ALIGN_CENTER | wx.TOP | wx.BOTTOM, 14)

        root.SetSizer(outer)
        frame_sizer = wx.BoxSizer(wx.VERTICAL)
        frame_sizer.Add(root, 1, wx.EXPAND)
        self.SetSizer(frame_sizer)
        self.Layout()
        wx.CallAfter(self._rewrap, tag)

    def _rewrap(self, tag: wx.StaticText) -> None:
        tag.SetLabel(TAGLINE)
        tag.Wrap(max(self.GetClientSize().GetWidth() - 64, 280))
        self.Layout()

    def _on_secret(self, _event: wx.MouseEvent) -> None:
        self._secret += 1
        if self._secret < 5:
            return
        self._secret = 0
        wx.MessageBox(
            "Still better than waiting for the court CD to spin up.",
            "You found it",
            wx.OK | wx.ICON_INFORMATION,
            self,
        )

    def _on_close(self, event: wx.CloseEvent) -> None:
        global _about_window
        _about_window = None
        event.Skip()

def show_about(parent: wx.Window | None = None, theme: ThemeManager | None = None) -> None:
    global _about_window
    if _about_window is not None:
        _about_window.Raise()
        return
    if theme is None and parent is not None and hasattr(parent, "theme"):
        theme = parent.theme
    _about_window = AboutWindow(parent, theme=theme)
    _about_window.Show()
