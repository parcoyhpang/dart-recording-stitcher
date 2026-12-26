from __future__ import annotations

import sys

def main() -> int:
    try:
        import wx
    except ImportError:
        print(
            "wxPython is required. Install dependencies with: pip install -e .",
            file=sys.stderr,
        )
        return 1

    from .gui.main_window import MainWindow

    app = wx.App(False)
    window = MainWindow()
    window.Show()
    return app.MainLoop()

if __name__ == "__main__":
    raise SystemExit(main())
