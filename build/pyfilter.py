"""Spolecne filtry pro PyInstaller build. Cil: mensi EXE a AppImage.

Qt nosi spoustu modulu, ktere aplikace nepouziva (Quick, Qml, Pdf, Designer...).
Ty se do buildu dostanou pres zavislosti PySide6. Tady je vyhodime.
"""

import re

# Qt knihovny, ktere aplikace nikdy nenacte (index widgety, QPainter, QMediaPlayer).
QT_LIB_SKIP = re.compile(
    r"PySide6/Qt/lib/libQt6("
    r"Quick|Qml|Quick3D|QuickControls2|QuickTemplates2|QuickWidgets|QuickDialogs2|"
    r"QuickDialogs2QuickImpl|QuickLayouts|QuickEffects|QuickParticles|QuickShapes|"
    r"QuickTest|QuickTimeline|QuickVectorImage|Pdf|Designer|ShaderTools|Help|Svg|"
    r"Test|Sql|Xml|NetworkAuth|WebEngine\w*|WebChannel|Bluetooth|Nfc|Positioning|"
    r"Location|Sensors|SerialPort|SerialBus|TextToSpeech|MultimediaQuick|"
    r"3DCore|3DRender|3DInput|3DLogic|3DAnimation|3DExtras|Svg|RemoteObjects|"
    r"Scxml|StateMachine|Languageserver|VirtualKeyboard|Charts|DataVisualization|"
    r"Grpc|HttpServer|OpcUa)\w*\.so"
)

# Windows ma knihovny jako PySide6\\Qt6Quick.dll (jina jmena nez Linux).
QT_DLL_SKIP = re.compile(
    r"PySide6[\\/]Qt6(Quick|Qml|QmlModels|QmlWorkerScript|QmlMeta|Pdf|Designer|DesignerComponents|"
    r"ShaderTools|VirtualKeyboard|VirtualKeyboardSettings|LabsStyleKit|Graphs|Charts|"
    r"3DCore|3DRender|3DInput|3DLogic|3DAnimation|3DExtras|WebEngine\w*|WebChannel|"
    r"Bluetooth|Nfc|Positioning|Location|Sensors|SerialPort|Test|Help|Sql|Xml|"
    r"TextToSpeech|MultimediaQuick)\.dll|"
    r"PySide6[\\/]opengl32sw\.dll",
    re.IGNORECASE,
)

# Pluginy a data, ktere k nicemu nejsou: qml tooling, preklady, qml moduly,
# nepouzite formaty obrazku (tiff, pdf, icns, tga, wbmp) a platformy/pluginy
# pro embedded a jine systemy (linuxfb, vnc, eglfs, evdev, certonly TLS...).
# Oddelovac je / i \ (Windows ma v TOC backslash). Windows nema Qt/ ve ceste
# k pluginum (PySide6\plugins\...), Linux ano (PySide6/Qt/plugins/...).
_Q = r"PySide6[/\\](?:Qt[/\\])?"
PATH_SKIP = re.compile(
    r"(" + _Q + r"qml/|" + _Q + r"translations/|"
    + _Q + r"plugins[/\\]qmltooling/|"
    + _Q + r"plugins[/\\]designer/|" + _Q + r"plugins[/\\]sqldrivers/|"
    + _Q + r"plugins[/\\]iconengines/|"
    + _Q + r"plugins[/\\]imageformats[/\\](libqsvg|qsvg)\.|"
    r"PySide6[/\\]translations/|" + _Q + r"lib[/\\]cmake/|"
    + _Q + r"plugins[/\\]platformthemes/|"
    + _Q + r"plugins[/\\]egldeviceintegrations/|"
    + _Q + r"plugins[/\\]generic/|"
    + _Q + r"plugins[/\\]networkinformation/|"
    + _Q + r"plugins[/\\]xcbglintegrations/|"
    + _Q + r"plugins[/\\]platforms[/\\](libqlinuxfb|libqvnc|libqvkkhrdisplay|"
    r"libqeglfs|libqminimalegl|libqminimal|qlinuxfb|qvnc|qvkkhrdisplay|"
    r"qeglfs|qminimalegl|qminimal|qdirect2d)\.|"
    + _Q + r"plugins[/\\]imageformats[/\\](libqtiff|libqpdf|libqicns|libqtga|libqwbmp|"
    r"qtiff|qpdf|qicns|qtga|qwbmp)\.|"
    + _Q + r"plugins[/\\]tls[/\\](libqcertonlybackend|qcertonlybackend)\.|"
    + _Q + r"plugins[/\\]platformthemes/libqgtk3)"
)

# Systemove knihovny, ktere do buildu tahne jen plugin qgtk3 (GTK tema).
# Aplikace ma vlastni vzhled, GTK tema nepotrebuje. ICU 78 patri GTK, Qt ma sve ICU 73.
SYS_SKIP = re.compile(
    r"(^|/)(libgtk-3|libgdk-3|libgdk_pixbuf-2\.0|libglycin-[0-9]|libatk-1\.0|libatk-bridge-2\.0|"
    r"libatspi|libasyncns|libcolord|libgraphene-1\.0|libepoxy-[0-9]|libcairo-gobject|"
    r"libicuuc\.so\.78|libicudata\.so\.78|libicui18n\.so\.78|libgmime|"
    r"libgtk4|libgdk4|libxkbcommon-gtk)[^/]*$"
)

# Python moduly, ktere aplikace nepouziva.
PY_EXCLUDES = [
    "tkinter", "turtle", "turtledemo", "unittest", "doctest", "pydoc", "pdb",
    "test", "lib2to3", "idlelib", "ensurepip", "pip", "setuptools", "pkg_resources",
    "wheel", "distutils", "curses", "libarchive", "pygments", "setuptools_scm",
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.QtQuickWidgets",
    "PySide6.QtQuickControls2", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "PySide6.QtDesigner", "PySide6.QtShaderTools", "PySide6.QtTest",
    "PySide6.QtHelp", "PySide6.QtSql", "PySide6.QtXml", "PySide6.QtSvg", "PySide6.QtSvgWidgets",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebChannel",
    "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtPositioning",
    "PySide6.QtLocation", "PySide6.QtSensors", "PySide6.QtSerialPort",
    "PySide6.QtTextToSpeech", "PySide6.QtMultimediaWidgets", "PySide6.QtQmlModels",
    # numpy: vizualizer ma vlastni FFT v cistem Pythonu (35 MB uvnitr buildu)
    "numpy",
]


def filter_toc(toc):
    """Vrati jen polozky, ktere neodpovidaji preskakovanym vzorum."""
    kept = []
    for entry in toc:
        name = entry[0]
        if (QT_LIB_SKIP.search(name) or PATH_SKIP.search(name)
                or SYS_SKIP.search(name) or QT_DLL_SKIP.search(name)):
            continue
        kept.append(entry)
    return kept


# yt-dlp umi 900+ webu. Aplikace pouziva jen YouTube.
YTDLP_KEEP = re.compile(
    r"^yt_dlp\.extractor\.(youtube(\..*)?|generic|genericembeds|common|"
    r"commonmistakes|commonprotocols|extractors|lazy_extractors|__init__)$"
)

def filter_ytdlp_hiddenimports(hiddenimports):
    """Nech jen YouTube extraktory a jejich zavislosti."""
    out = []
    for name in hiddenimports:
        if name.startswith("yt_dlp.extractor.") and not YTDLP_KEEP.match(name):
            continue
        out.append(name)
    return out

YTDLP_DATA_SKIP = re.compile(
    r"^yt_dlp[/\\]extractor[/\\](?!"
    r"(youtube[/\\.]|youtube$|generic\.py$|genericembeds\.py$|common\.py$|"
    r"commonmistakes\.py$|commonprotocols\.py$|extractors\.py$|lazy_extractors\.py$|"
    r"__init__\.py$))"
)

def filter_ytdlp_datas(toc):
    """Vyhod zdrojove soubory ostatnich extraktoru."""
    return [e for e in toc if not YTDLP_DATA_SKIP.search(e[0].replace("\\", "/"))]
