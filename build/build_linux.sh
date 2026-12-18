#!/bin/bash
# Postavi Linux AppImage pro desktop verzi. Zdroj: ../python/yt_library_player.py
set -e
ROOT=/home/roman/projects/ytplayer
BUILD=$ROOT/build
VENV=/home/roman/build-desktop/venv
APPIMAGETOOL=/home/roman/build-desktop/dl/squashfs-root/AppRun
DIST=/home/roman/projects/dist
OUT=$DIST/YTPlayer-linux-x86_64.AppImage

mkdir -p "$DIST"
cp "$ROOT/python/yt_library_player.py" "$BUILD/yt_library_player.py"
cd "$BUILD"
rm -rf out-linux work-linux

YTP_APP=YTPlayer YTP_MAIN=launcher.py YTP_ONEDIR=1 \
  "$VENV/bin/pyinstaller" --noconfirm --clean \
  --distpath "$BUILD/out-linux" --workpath "$BUILD/work-linux" app.spec

APPDIR=/tmp/ytp-appdir-linux
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/icons/hicolor/256x256/apps"
cp -a out-linux/YTPlayer "$APPDIR/usr/bin/YTPlayer"
cp ytplayer.png "$APPDIR/ytplayer.png"
cp ytplayer.png "$APPDIR/usr/share/icons/hicolor/256x256/apps/ytplayer.png"
cat > "$APPDIR/ytplayer.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=YT Player
Comment=Přehrávač hudby s karaoke textem
Exec=YTPlayer
Icon=ytplayer
Categories=AudioVideo;Audio;Player;
Terminal=false
EOF
printf '#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\nexec "$HERE/usr/bin/YTPlayer/YTPlayer" "$@"\n' > "$APPDIR/AppRun"
chmod +x "$APPDIR/AppRun"
chmod -R a+rX "$APPDIR"

ARCH=x86_64 "$APPIMAGETOOL" --comp zstd \
  --mksquashfs-opt -Xcompression-level --mksquashfs-opt 22 \
  --mksquashfs-opt -b --mksquashfs-opt 1M \
  --no-appstream "$APPDIR" "$OUT"
chmod +x "$OUT"
rm -rf "$APPDIR"
echo "Hotovo: $OUT"
