#!/bin/bash
# Postavi Windows EXE (jeden soubor) pres wine. Zdroj: ../python/yt_library_player.py
set -e
ROOT=/home/roman/projects/ytplayer
BUILD=$ROOT/build
DIST=/home/roman/projects/dist
OUT=$DIST/YTPlayer-windows-x64.exe

mkdir -p "$DIST"
cp "$ROOT/python/yt_library_player.py" "$BUILD/yt_library_player.py"
cd "$BUILD"
rm -rf out-win

export WINEPREFIX=/home/roman/build-desktop/wine
export WINEDEBUG=-all
UPX_DIR=/home/roman/build-desktop/tools/upx
if [ -x "$UPX_DIR/upx.exe" ] || [ -f "$UPX_DIR/upx.exe" ]; then
  export WINEPATH="Z:${UPX_DIR//\//\\}"
  export YTP_UPX=1
  export YTP_UPX_DIR="Z:${UPX_DIR//\//\\}"
fi

YTP_APP=YTPlayer YTP_MAIN=launcher.py YTP_ONEDIR=0 \
  wine 'C:\Python312\python.exe' -m PyInstaller --noconfirm --clean \
  --distpath 'Z:\home\roman\projects\ytplayer\build\out-win' \
  --workpath 'Z:\home\roman\build-desktop\build_win_ytp' \
  'Z:\home\roman\projects\ytplayer\build\app.spec'

cp out-win/YTPlayer.exe "$OUT"
chmod +x "$OUT"
echo "Hotovo: $OUT"
