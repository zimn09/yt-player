#!/bin/bash
# Postavi Windows EXE pres wine. Zdroj pravdy je yt_library_player.py.
# Filtry Qt modulu jsou v pyfilter.py (spec YTPlayer.spec).
set -e
SRC=/home/roman/projects/python
APP=$SRC/desktop_app
BUILD=/home/roman/build-desktop

cp "$SRC/yt_library_player.py" "$APP/yt_library_player.py"
cd "$APP"

export WINEPREFIX="$BUILD/wine"
export WINEDEBUG=-all

wine C:\\\\Python312\\\\python.exe -m PyInstaller --noconfirm --clean \
  --distpath 'Z:\\home\\roman\\projects\\python\\desktop_app\\dist_win' \
  --workpath 'Z:\\home\\roman\\build-desktop\\build_win' \
  'Z:\\home\\roman\\projects\\python\\desktop_app\\YTPlayer.spec'

cp dist_win/YTPlayer.exe "$APP/YTPlayer.exe"
echo "Hotovo: $APP/YTPlayer.exe"
