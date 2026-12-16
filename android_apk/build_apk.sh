#!/bin/bash
# Postavi APK pro Android (arm64). Zdroj pravdy je yt_library_player.py.
#
# APK je maly diky zmensenemu PySide6 wheelu. Ten se vyrobi takto:
#   python3 make_trimmed_wheel.py \
#     ~/android-build/wheels-orig/pyside6-6.12.1-...-android_aarch64.whl \
#     ~/android-build/wheels/pyside6-6.12.1-...-android_aarch64.whl
# Po vymene wheelu je nutne smazat cache: build/other_builds/PySide6,
# build/python-installs/YTPlayer, build/libs_collections/YTPlayer,
# dists/YTPlayer (cely). Kdyz se maze jen cast dists/YTPlayer, gradle
# nema vsechny Qt6Android*.jar a Java kompilace spadne.
set -e
SRC=/home/roman/projects/python
APK=$SRC/android_apk
BUILD=/home/roman/android-build
WHEELS=$BUILD/wheels
NDK=/home/roman/Android/sdk/ndk/28.2.13676358
SDK=/home/roman/Android/sdk

cp "$SRC/yt_library_player.py" "$APK/yt_library_player.py"
cd "$APK"

source "$BUILD/venv/bin/activate"
export JAVA_HOME="$BUILD/jdk-21.0.13.1+2"
export PATH="$BUILD/bin:$JAVA_HOME/bin:$PATH"

# 1) nechá nástroj vygenerovat buildozer.spec a recepty
pyside6-android-deploy --name YTPlayer \
  --wheel-pyside "$WHEELS/pyside6-6.12.1-6.12.1-cp310-abi3-android_aarch64.whl" \
  --wheel-shiboken "$WHEELS/shiboken6-6.12.1-6.12.1-cp310-abi3-android_aarch64.whl" \
  --ndk-path "$NDK" --sdk-path "$SDK" --keep-deployment-files -f || true

# 2) oprava spec: nepouzivat nejnovejsi build-tools (v SDK chybi), pouzit 35.0.0
python3 - <<'EOF'
from pathlib import Path
p = Path('buildozer.spec')
s = p.read_text()
if 'android.skip_update' not in s:
    s = s.replace('android.api = 35',
                  'android.api = 35\nandroid.build_tools = 35.0.0\n'
                  'android.skip_update = True\nandroid.accept_sdk_license = True')
    p.write_text(s)
EOF

# 2a) recept se pri kazdem behu generuje znovu, tak do nej dopsat kopirovani
# pluginu do adresare knihoven (HTTPS a JPEG obaly bez nich nefunguji)
RECIPE=$APK/deployment/recipes/PySide6/__init__.py
if [ -f "$RECIPE" ] && ! grep -q 'libs_out' "$RECIPE"; then
  python3 - "$RECIPE" <<'EOF'
import sys
from pathlib import Path
p = Path(sys.argv[1])
s = p.read_text()
snippet = '''
        # Qt hleda pluginy v adresari knihoven aplikace. Bez nich nefunguje
        # HTTPS (tls) ani JPEG obaly alb (imageformats).
        libs_out = Path(self.ctx.get_libs_dir(arch.arch))
        for sub in ('platforms', 'multimedia', 'tls', 'imageformats',
                    'networkinformation'):
            src_dir = lib_dir.parent / "plugins" / sub
            if not src_dir.is_dir():
                continue
            for so in sorted(src_dir.glob('*.so')):
                shutil.copyfile(so, libs_out / so.name)


'''
s = s.replace('\nrecipe = PySideRecipe()', snippet + 'recipe = PySideRecipe()')
p.write_text(s)
EOF
fi

# 2b) doplnit vsechny Qt Java knihovny (generator pise jen Bindings)
JARS=$APK/deployment/jar/PySide6/jar
JARLIST=$(printf '%s,' \
  $JARS/Qt6AndroidBindings.jar $JARS/Qt6Android.jar \
  $JARS/Qt6AndroidNetworkInformationBackend.jar $JARS/Qt6AndroidNetwork.jar \
  $JARS/Qt6AndroidMultimedia.jar | sed 's/,$//')
if ! grep -q 'Qt6AndroidMultimedia.jar' buildozer.spec; then
  sed -i "s|^android.add_jars = .*|android.add_jars = $JARLIST|" buildozer.spec
fi

# 3) OpenSSL 4 uz nema TLSv1_method; host python se musi malinko opravit
HS=$APK/.buildozer/android/platform/build-arm64-v8a/build/other_builds/hostpython3/desktop/hostpython3/Modules/_ssl.c
patch_ssl() {
  [ -f "$HS" ] || return 0
  sed -i -E 's/^extern const SSL_METHOD \*(SSLv3|TLSv1|TLSv1_1|TLSv1_2)_method\(void\);$//; s/method = (SSLv3|TLSv1|TLSv1_1|TLSv1_2)_method\(\);/method = TLS_method();/' "$HS"
}
patch_ssl
# 4) samotny build APK (prvni pokus muze spadnout, pak uz zdroj existuje)
python -m buildozer android debug || { patch_ssl; python -m buildozer android debug; }
