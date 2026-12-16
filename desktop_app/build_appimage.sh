#!/bin/bash
# Postavi AppImage (Linux x86_64). Zdroj pravdy je yt_library_player.py.
# Build je slozka (onedir) + squashfs zstd: vyjde mensi a startuje rychleji.
set -e
SRC=/home/roman/projects/python
APP=$SRC/desktop_app
BUILD=/home/roman/build-desktop

cp "$SRC/yt_library_player.py" "$APP/yt_library_player.py"
cd "$APP"

# 1) slozka s programem (filtry Qt modulu jsou v pyfilter.py)
"$BUILD/venv/bin/pyinstaller" --noconfirm --clean \
  --distpath "$APP/dist_linux" --workpath "$BUILD/build_linux" YTPlayer-onedir.spec

# 2) AppDir (stavi se v /tmp, na domovskem disku appimagetool padá)
rm -rf /tmp/ADApp
mkdir -p /tmp/ADApp/usr/bin /tmp/ADApp/usr/share/icons/hicolor/256x256/apps
cp -a dist_linux/YTPlayer /tmp/ADApp/usr/bin/YTPlayer
cp ytplayer.png /tmp/ADApp/
cp ytplayer.png /tmp/ADApp/usr/share/icons/hicolor/256x256/apps/
cat > /tmp/ADApp/ytplayer.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=YT Player
Comment=Přehrávač hudby s karaoke textem
Exec=YTPlayer
Icon=ytplayer
Categories=AudioVideo;Audio;Player;
Terminal=false
EOF
printf '#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\nexec "$HERE/usr/bin/YTPlayer/YTPlayer" "$@"\n' > /tmp/ADApp/AppRun
chmod +x /tmp/ADApp/AppRun
chmod -R a+rX /tmp/ADApp

# 3) AppImage (zstd je vychozi, uvedeno kvuli jistote)
ARCH=x86_64 "$BUILD/dl/squashfs-root/AppRun" --comp zstd --no-appstream /tmp/ADApp /tmp/YTPlayer.AppImage
cp /tmp/YTPlayer.AppImage "$APP/YTPlayer-x86_64.AppImage"
chmod +x "$APP/YTPlayer-x86_64.AppImage"
rm -rf /tmp/ADApp /tmp/YTPlayer.AppImage
echo "Hotovo: $APP/YTPlayer-x86_64.AppImage"
