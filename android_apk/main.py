"""Vstupni bod pro Android APK. Kod aplikace je v yt_library_player.py."""
import sys

from PySide6.QtWidgets import QApplication

import yt_library_player


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("YTPlayer")
    app.setApplicationDisplayName("YT Player")
    w = yt_library_player.Main()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
