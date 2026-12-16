# -*- mode: python ; coding: utf-8 -*-
# Jeden soubor (Windows EXE). Filtry jsou v pyfilter.py.
import os
import sys

sys.path.insert(0, SPECPATH)
from pyfilter import PY_EXCLUDES, filter_toc  # noqa: E402
from PyInstaller.utils.hooks import collect_all  # noqa: E402

ICON = os.path.join(SPECPATH, 'ytplayer.png')

datas = []
binaries = []
hiddenimports = []
for pkg in ('yt_dlp', 'certifi'):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h


a = Analysis(
    [os.path.join(SPECPATH, 'main.py')],
    pathex=[SPECPATH],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=PY_EXCLUDES,
    noarchive=False,
    optimize=1,
)

a.binaries = filter_toc(a.binaries)
a.datas = filter_toc(a.datas)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='YTPlayer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=True,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[ICON],
)
