# -*- mode: python ; coding: utf-8 -*-
# Jeden spec pro vsechny buildy. Co se postavi, rikaji promenne prostredi:
#   YTP_APP    = jmeno vystupu (default YTPlayer)
#   YTP_MAIN   = launcher v teto slozce (default launcher.py)
#   YTP_ONEDIR = 1 slozka (Linux AppImage), 0 jeden soubor (Windows EXE)
import os
import sys

sys.path.insert(0, SPECPATH)
from pyfilter import (PY_EXCLUDES, filter_toc, filter_ytdlp_hiddenimports,  # noqa: E402
                      filter_ytdlp_datas)
from PyInstaller.utils.hooks import collect_all  # noqa: E402

APP = os.environ.get("YTP_APP", "YTPlayer")
MAIN = os.path.join(SPECPATH, os.environ.get("YTP_MAIN", "launcher.py"))
ONEDIR = os.environ.get("YTP_ONEDIR", "1") == "1"
UPX = os.environ.get("YTP_UPX", "0") == "1"
UPX_DIR = os.environ.get("YTP_UPX_DIR") or None
ICON = os.path.join(SPECPATH, "ytplayer.png")

datas = []
binaries = []
hiddenimports = []
for pkg in ("yt_dlp", "yt_dlp_ejs", "certifi"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h
hiddenimports = filter_ytdlp_hiddenimports(hiddenimports)

a = Analysis(
    [MAIN],
    pathex=[SPECPATH],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=PY_EXCLUDES,
    noarchive=False,
    optimize=2,
)

a.binaries = filter_toc(a.binaries)
a.datas = filter_ytdlp_datas(filter_toc(a.datas))

pyz = PYZ(a.pure)

if ONEDIR:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name=APP,
        debug=False,
        bootloader_ignore_signals=False,
        strip=True,
        upx=False,
        console=False,
        disable_windowed_traceback=True,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=[ICON],
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=True,
        upx=False,
        name=APP,
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name=APP,
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=UPX,
        upx_exclude=[],
        upx_dir=UPX_DIR,
        runtime_tmpdir=None,
        console=False,
        disable_windowed_traceback=True,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=[ICON],
    )
