#!/bin/bash
# Postavi Windows EXE (jeden soubor) pres wine. Zdroj: ../python/yt_library_player.py
set -e
ROOT=/home/roman/projects/ytplayer
BUILD=$ROOT/build
DIST=$ROOT/dist
OUT=$DIST/YTPlayer-windows-x64.exe

mkdir -p "$DIST"
cp "$ROOT/python/yt_library_player.py" "$BUILD/yt_library_player.py"
cd "$BUILD"
rm -rf out-win

export WINEPREFIX=/home/roman/build-desktop/wine
export WINEDEBUG=-all

YTP_APP=YTPlayer YTP_MAIN=launcher.py YTP_ONEDIR=0 \
  wine 'C:\Python312\python.exe' -m PyInstaller --noconfirm --clean \
  --distpath 'Z:\home\roman\projects\ytplayer\build\out-win' \
  --workpath 'Z:\home\roman\build-desktop\build_win_ytp' \
  'Z:\home\roman\projects\ytplayer\build\app.spec'

cp out-win/YTPlayer.exe "$OUT"
chmod +x "$OUT"
echo "Hotovo: $OUT"
