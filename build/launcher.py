"""Vstupni bod pro desktop build (AppImage / EXE). Kod je v yt_library_player.py."""
import os
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

import yt_library_player


def selftest(path):
    """Rychla kontrola, ze zabalena knihovna yt-dlp funguje."""
    try:
        import yt_dlp
        text = "yt_dlp ok " + yt_dlp.version.__version__
        try:
            from yt_dlp.extractor import gen_extractors
            from yt_dlp.extractor.youtube import YoutubeIE
            text += f", extraktoru: {len(gen_extractors())}, youtube: {bool(YoutubeIE._VALID_URL)}"
        except Exception as e:
            text += f", extraktory FAIL {e!r}"
    except Exception as e:
        text = "yt_dlp FAIL " + repr(e)
    Path(path).write_text(text, encoding="utf8")


def main():
    sel = os.environ.get("YTP_SELFTEST")
    if sel:
        selftest(sel)
        return 0
    app = QApplication(sys.argv)
    app.setApplicationName("YTPlayer")
    app.setApplicationDisplayName("YT Player")
    w = yt_library_player.Main()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
