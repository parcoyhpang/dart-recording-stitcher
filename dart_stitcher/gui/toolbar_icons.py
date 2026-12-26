from __future__ import annotations

import math

import wx

def toolbar_bitmap(kind: str, size: int = 18, *, dark: bool = False) -> wx.Bitmap:
    colour = wx.Colour(230, 230, 235) if dark else wx.Colour(45, 45, 50)
    accent = wx.Colour(90, 200, 120) if dark else wx.Colour(30, 140, 70)
    image = wx.Image(size, size, clear=True)
    image.InitAlpha()
    for i in range(size * size):
        image.SetAlpha(i % size, i // size, 0)

    bmp = wx.Bitmap(image)
    dc = wx.MemoryDC(bmp)
    try:
        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return wx.ArtProvider.GetBitmap(wx.ART_NORMAL_FILE, wx.ART_TOOLBAR, wx.Size(size, size))
        _set_pen(gc, colour, 2)
        gc.SetBrush(gc.CreateBrush(wx.Brush(wx.Colour(0, 0, 0, 0))))
        s = float(size)
        pad = s * 0.18
        drawers = {
            "add_files": _draw_add_files,
            "add_folder": _draw_add_folder,
            "clear": _draw_clear,
            "scan": _draw_scan,
            "output": _draw_output,
            "prefs": _draw_prefs,
            "cancel": _draw_cancel,
            "reveal": _draw_reveal,
            "stitch": _draw_stitch,
        }
        drawers.get(kind, _draw_scan)(gc, s, pad, colour, accent)
    finally:
        dc.SelectObject(wx.NullBitmap)
    return bmp

def _set_pen(gc: wx.GraphicsContext, colour: wx.Colour, width: int) -> None:

    gc.SetPen(gc.CreatePen(wx.Pen(colour, int(width), wx.PENSTYLE_SOLID)))

def _draw_add_files(gc, s, pad, colour, _accent) -> None:
    gc.DrawRoundedRectangle(pad, pad * 0.9, s - 2 * pad, s - 1.8 * pad, 2)
    mid = s / 2
    gc.StrokeLine(mid, pad + 3, mid, s - pad - 3)
    gc.StrokeLine(pad + 3, mid, s - pad - 3, mid)

def _draw_add_folder(gc, s, pad, colour, _accent) -> None:
    tab_w = (s - 2 * pad) * 0.42
    gc.DrawRoundedRectangle(pad, pad + 2, tab_w, 4, 1)
    gc.DrawRoundedRectangle(pad, pad + 5, s - 2 * pad, s - 2 * pad - 5, 2)
    mid_x, mid_y = s * 0.62, s * 0.62
    gc.StrokeLine(mid_x, mid_y - 3.5, mid_x, mid_y + 3.5)
    gc.StrokeLine(mid_x - 3.5, mid_y, mid_x + 3.5, mid_y)

def _draw_clear(gc, s, pad, colour, _accent) -> None:
    gc.StrokeLine(pad + 2, pad + 2, s - pad - 2, s - pad - 2)
    gc.StrokeLine(s - pad - 2, pad + 2, pad + 2, s - pad - 2)

def _draw_scan(gc, s, pad, colour, _accent) -> None:
    r = s * 0.28
    cx, cy = s * 0.42, s * 0.42
    gc.DrawEllipse(cx - r, cy - r, 2 * r, 2 * r)
    gc.StrokeLine(cx + r * 0.72, cy + r * 0.72, s - pad - 1, s - pad - 1)

def _draw_output(gc, s, pad, colour, _accent) -> None:
    gc.DrawRoundedRectangle(pad, pad + 3, s - 2 * pad, s - 2 * pad - 3, 2)
    gc.StrokeLine(s / 2, pad + 1, s / 2, s * 0.55)
    gc.StrokeLine(s / 2, s * 0.55, s / 2 - 3.5, s * 0.55 - 3.5)
    gc.StrokeLine(s / 2, s * 0.55, s / 2 + 3.5, s * 0.55 - 3.5)

def _draw_prefs(gc, s, pad, colour, _accent) -> None:
    cx = cy = s / 2
    gc.DrawEllipse(cx - 2.2, cy - 2.2, 4.4, 4.4)
    for angle in range(0, 360, 45):
        rad = math.radians(angle)
        x1 = cx + math.cos(rad) * 4.2
        y1 = cy + math.sin(rad) * 4.2
        x2 = cx + math.cos(rad) * 6.4
        y2 = cy + math.sin(rad) * 6.4
        gc.StrokeLine(x1, y1, x2, y2)

def _draw_cancel(gc, s, pad, colour, _accent) -> None:
    gc.DrawEllipse(pad, pad, s - 2 * pad, s - 2 * pad)
    inset = pad + 4
    gc.StrokeLine(inset, inset, s - inset, s - inset)
    gc.StrokeLine(s - inset, inset, inset, s - inset)

def _draw_reveal(gc, s, pad, colour, accent) -> None:
    _set_pen(gc, accent, 2)
    gc.StrokeLine(pad + 2, s - pad - 2, s - pad - 2, pad + 2)
    gc.StrokeLine(s - pad - 2, pad + 2, s - pad - 2, pad + 8)
    gc.StrokeLine(s - pad - 2, pad + 2, s - pad - 8, pad + 2)

def _draw_stitch(gc, s, pad, colour, accent) -> None:
    _set_pen(gc, accent, 2)
    gc.SetBrush(gc.CreateBrush(wx.Brush(accent)))
    path = gc.CreatePath()
    path.MoveToPoint(pad + 2, pad + 1)
    path.AddLineToPoint(s - pad - 1, s / 2)
    path.AddLineToPoint(pad + 2, s - pad - 1)
    path.CloseSubpath()
    gc.FillPath(path)
