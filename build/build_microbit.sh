#!/bin/bash
# Postavi Linux AppImage pro verzi s micro:bitem. Zdroj: ../microbit/yt_library_player.py
set -e
ROOT=/home/roman/projects/ytplayer
BUILD=$ROOT/build
VENV=/home/roman/build-desktop/venv
APPIMAGETOOL=/home/roman/build-desktop/dl/squashfs-root/AppRun
DIST=/home/roman/projects/dist
OUT=$DIST/YTPlayer-microbit-linux-x86_64.AppImage

mkdir -p "$DIST"
cp "$ROOT/microbit/yt_library_player.py" "$BUILD/yt_library_player.py"
cd "$BUILD"
rm -rf out-microbit work-microbit

YTP_APP=YTPlayer-microbit YTP_MAIN=launcher_microbit.py YTP_ONEDIR=1 \
  "$VENV/bin/pyinstaller" --noconfirm --clean \
  --distpath "$BUILD/out-microbit" --workpath "$BUILD/work-microbit" app.spec

APPDIR=/tmp/ytp-appdir-microbit
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/icons/hicolor/256x256/apps"
cp -a out-microbit/YTPlayer-microbit "$APPDIR/usr/bin/YTPlayer-microbit"
cp ytplayer.png "$APPDIR/ytplayer-microbit.png"
cp ytplayer.png "$APPDIR/usr/share/icons/hicolor/256x256/apps/ytplayer-microbit.png"
cat > "$APPDIR/ytplayer-microbit.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=YT Player (micro:bit)
Comment=Přehrávač hudby s micro:bitem
Exec=YTPlayer-microbit
Icon=ytplayer-microbit
Categories=AudioVideo;Audio;Player;
Terminal=false
EOF
printf '#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\nexec "$HERE/usr/bin/YTPlayer-microbit/YTPlayer-microbit" "$@"\n' > "$APPDIR/AppRun"
chmod +x "$APPDIR/AppRun"
chmod -R a+rX "$APPDIR"

ARCH=x86_64 "$APPIMAGETOOL" --comp zstd \
  --mksquashfs-opt -Xcompression-level --mksquashfs-opt 22 \
  --mksquashfs-opt -b --mksquashfs-opt 1M \
  --no-appstream "$APPDIR" "$OUT"
chmod +x "$OUT"
rm -rf "$APPDIR"
echo "Hotovo: $OUT"
