"""Vytvori zmenseny PySide6 wheel pro Android.

Aplikace pouziva jen QtCore, QtGui, QtWidgets, QtNetwork, QtConcurrent,
QtMultimedia, QtSvg a jejich zavislosti. Vse ostatni (Quick, Qml, 3D, Designer,
Pdf, preklady, qml moduly, nepouzite python moduly) se z wheelu smaze.

Dulezite: knihovny se pocitaji vcetne zavislosti zachovanych pluginu.
Qt na Androidu nacita pluginy a FFmpegStub knihovny pres System.loadLibrary,
takze kdyz chybi, aplikace hned po startu spadne (UnsatisfiedLinkError).
Proto se zachovava i cela zavislostni vetev pluginu (libav* atd.).

Pouziti: python3 make_trimmed_wheel.py <vstup.whl> <vystup.whl>
"""

import os
import re
import subprocess
import sys
import tempfile
import zipfile

QT_MODULES = ['Core', 'Gui', 'Widgets', 'Concurrent', 'Network', 'Multimedia', 'Svg']

KEEP_ABI3 = {
    'QtCore.abi3.so', 'QtGui.abi3.so', 'QtWidgets.abi3.so',
    'QtNetwork.abi3.so', 'QtMultimedia.abi3.so', 'QtConcurrent.abi3.so',
    'libpyside6.abi3.so',
}

# Pluginy, ktere APK potrebuje:
#   platforms/ - start aplikace (qtforandroid)
#   multimedia/ - prehravani (androidmedia + ffmpeg backend)
#   tls/ - HTTPS (OpenSSL backend) pro stahovani a hledani
#   networkinformation/ - stav site
#   imageformats/ - JPEG/PNG/GIF obaly alb
KEEP_PLUGIN_DIRS = ('platforms/', 'multimedia/', 'tls/',
                    'networkinformation/', 'imageformats/')

# Knihovny, ktere QtLoader nacita rucne (viz --load-local-libs v buildozer.spec).
EXTRA_ROOTS = ('libQt6FFmpegStub-crypto_arm64-v8a.so',
               'libQt6FFmpegStub-ssl_arm64-v8a.so')

# Pluginy, ktere zachovavat nechceme (tahnou velke knihovny).
SKIP_PLUGIN_FILES = ('_qpdf_',)


def needed(path):
    out = subprocess.run(['readelf', '-d', path], capture_output=True, text=True).stdout
    return {m.group(1) for m in re.finditer(r'NEEDED.*\[(.+?)\]', out)}


def main(src, dst):
    work = tempfile.mkdtemp(prefix='pyside-trim-')
    with zipfile.ZipFile(src) as z:
        names = z.namelist()
        z.extractall(work)

    libdir = os.path.join(work, 'PySide6', 'Qt', 'lib')
    libs = {n: needed(os.path.join(libdir, n))
            for n in os.listdir(libdir) if n.endswith('.so')}

    # koreny: Qt moduly, rucne nacitane knihovny a pluginy, ktere zustavaji
    roots = [f'libQt6{m}_arm64-v8a.so' for m in QT_MODULES]
    roots += [r for r in EXTRA_ROOTS if r in libs]
    plugindir = os.path.join(work, 'PySide6', 'Qt', 'plugins')
    for sub in os.listdir(plugindir) if os.path.isdir(plugindir) else []:
        if not (sub + '/').startswith(KEEP_PLUGIN_DIRS):
            continue
        full = os.path.join(plugindir, sub)
        for f in os.listdir(full):
            if f.endswith('.so') and not any(t in f for t in SKIP_PLUGIN_FILES):
                roots.extend(d for d in needed(os.path.join(full, f)) if d in libs)

    keep = set()
    stack = roots[:]
    while stack:
        name = stack.pop()
        if name in keep or name not in libs:
            continue
        keep.add(name)
        stack.extend(d for d in libs[name] if d in libs)

    removed = 0
    for name in names:
        path = os.path.join(work, name)
        parts = name.split('/')
        drop = False
        if name.startswith('PySide6/Qt/lib/'):
            base = parts[-1]
            if base.endswith('.so'):
                drop = base not in keep
            elif base.endswith('-android-dependencies.xml'):
                stem = base.replace('-android-dependencies.xml', '') + '.so'
                drop = stem not in keep
        elif name.startswith('PySide6/Qt/qml/') or name.startswith('PySide6/Qt/translations/'):
            drop = True
        elif name.startswith('PySide6/Qt/plugins/'):
            rel = name[len('PySide6/Qt/plugins/'):]
            drop = (not rel.startswith(KEEP_PLUGIN_DIRS)
                    or any(t in parts[-1] for t in SKIP_PLUGIN_FILES))
        elif name.startswith('PySide6/') and name.count('/') == 1 and name.endswith('.abi3.so'):
            drop = parts[-1] not in KEEP_ABI3
        if drop and os.path.isfile(path):
            removed += os.path.getsize(path)
            os.remove(path)

    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for root, _dirs, files in os.walk(work):
            for f in files:
                full = os.path.join(root, f)
                rel = os.path.relpath(full, work).replace(os.sep, '/')
                z.write(full, rel)

    print('smazano %.1f MB, novy wheel %.1f MB' % (removed / 1e6, os.path.getsize(dst) / 1e6))
    print('zachovane Qt knihovny (%d):' % len(keep))
    for k in sorted(keep):
        print('  ', k)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
