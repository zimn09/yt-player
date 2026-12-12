"""Vytvori zmenseny PySide6 wheel pro Android.

Aplikace pouziva jen QtCore, QtGui, QtWidgets, QtNetwork, QtConcurrent,
QtMultimedia a jejich zavislosti. Vse ostatni (Quick, Qml, 3D, Designer, Pdf,
preklady, qml moduly, nepouzite python moduly) se z wheelu smaze.
Tim se zmensi jak kopirovane knihovny v APK, tak python bundle.

Pouziti: python3 make_trimmed_wheel.py <vstup.whl> <vystup.whl>
"""

import os
import re
import subprocess
import sys
import tempfile
import zipfile

QT_MODULES = ['Core', 'Gui', 'Widgets', 'Concurrent', 'Network', 'Multimedia']

KEEP_ABI3 = {
    'QtCore.abi3.so', 'QtGui.abi3.so', 'QtWidgets.abi3.so',
    'QtNetwork.abi3.so', 'QtMultimedia.abi3.so', 'QtConcurrent.abi3.so',
    'libpyside6.abi3.so',
}

# Pluginy, ktere APK potrebuje (platforma Android + multimedia).
KEEP_PLUGIN_DIRS = ('platforms/', 'multimedia/')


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

    keep = set()
    stack = [f'libQt6{m}_arm64-v8a.so' for m in QT_MODULES]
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
                stem = base.replace('-android-dependencies.xml', '')
                drop = stem + '.so' not in keep and stem + '.so' not in [k for k in keep]
        elif name.startswith('PySide6/Qt/qml/') or name.startswith('PySide6/Qt/translations/'):
            drop = True
        elif name.startswith('PySide6/Qt/plugins/'):
            rel = name[len('PySide6/Qt/plugins/'):]
            drop = not rel.startswith(KEEP_PLUGIN_DIRS)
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


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
