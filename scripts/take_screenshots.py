"""Capture README screenshots on macOS (no Screen Recording permission needed).

Usage:
    scripts/make_sample_data.sh
    pip install pyobjc-framework-Cocoa pillow
    python scripts/take_screenshots.py && python scripts/make_hero.py
"""
import wx, objc, AppKit
from pathlib import Path
from dart_stitcher.gui.main_window import MainWindow
from dart_stitcher.gui import about_dialog
D = "docs/screenshots/"
app = wx.App(False)
w = MainWindow(); w.SetSize((1180, 720)); w.Centre(); w.Show()
w._apply_theme("dark")
def cap(win, out):
    v = objc.objc_object(c_void_p=win.GetHandle()).window().contentView().superview()
    r = v.bounds(); rep = v.bitmapImageRepForCachingDisplayInRect_(r)
    v.cacheDisplayInRect_toBitmapImageRep_(r, rep)
    rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(D+out, True)
def go():
    w._add_sources([Path("/tmp/Sample Hearings")]); wx.CallLater(4000, s1)
def s1():
    w.preview.SetFocus(); cap(w, "main.png"); w._open_preferences(); wx.CallLater(1500, s2)
def s2():
    cap(w._prefs, "preferences.png"); w._prefs.Destroy(); w._prefs=None
    about_dialog.show_about(w); wx.CallLater(2500, s3)
def s3():
    cap(about_dialog._about_window, "about.png"); app.ExitMainLoop(); import os; os._exit(0)
wx.CallLater(1500, go); app.MainLoop()
