"""Vstupni bod pro build verze s micro:bitem."""
import os
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

import yt_library_player


def selftest(path):
    """Zkusi, ze jsou v buildu knihovny yt-dlp i pyserial."""
    parts = []
    try:
        import yt_dlp
        from yt_dlp.extractor.youtube import YoutubeIE
        parts.append("yt_dlp ok " + yt_dlp.version.__version__ + f", youtube: {bool(YoutubeIE._VALID_URL)}")
    except Exception as e:
        parts.append("yt_dlp FAIL " + repr(e))
    try:
        import serial
        parts.append("serial ok " + serial.__version__)
    except Exception as e:
        parts.append("serial FAIL " + repr(e))
    Path(path).write_text(", ".join(parts), encoding="utf8")


def main():
    sel = os.environ.get("YTP_SELFTEST")
    if sel:
        selftest(sel)
        return 0
    app = QApplication(sys.argv)
    app.setApplicationName("YTPlayerMicrobit")
    app.setApplicationDisplayName("YT Player (micro:bit)")
    w = yt_library_player.Main()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
