from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from .prayer import PrayerTimesService
from .resources import load_app_icon
from .storage import ProfileStore
from .ui import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("FocusFlow")
    app.setDesktopFileName("focusflow")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(load_app_icon())
    window = MainWindow(ProfileStore(), PrayerTimesService())
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
