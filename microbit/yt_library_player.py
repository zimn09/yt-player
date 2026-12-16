import sys, os, re, json, random, math, time, array, urllib.request, urllib.parse, urllib.error
from pathlib import Path
from string import Template
from itertools import zip_longest
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import (Qt, QUrl, QObject, Signal, QRunnable, QThread, QThreadPool, QSize, QTimer,
                            QRect, QEvent, QRectF, QVariantAnimation, QPropertyAnimation, QEasingCurve)
from PySide6.QtGui import (QPixmap, QColor, QIcon, QPainter, QPainterPath, QLinearGradient, QPen,
                           QFont, QFontMetrics, QFontDatabase)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QMediaDevices, QAudioBufferOutput, QAudioFormat

try:
    import serial  # pyserial: potreba jen pro micro:bit
except ImportError:
    serial = None

from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                               QListWidget, QListWidgetItem, QTableWidget, QTableWidgetItem,
                               QLineEdit, QLabel, QPushButton, QSlider, QHeaderView,
                               QAbstractItemView, QMenu, QInputDialog, QMessageBox, QGraphicsBlurEffect,
                               QGraphicsDropShadowEffect, QStyledItemDelegate, QStyleOptionViewItem,
                               QStyle, QScrollArea, QGraphicsOpacityEffect, QComboBox, QDialog,
                               QFormLayout, QDialogButtonBox, QCheckBox, QSizePolicy, QLayout)

# Android: data musi byt v soukromem adresari aplikace, ne v ~/Music
ANDROID = sys.platform == "android" or bool(os.environ.get("ANDROID_ARGUMENT"))
if ANDROID:
    ROOT = Path(os.environ.get("ANDROID_PRIVATE") or (Path.home() / "YTPlayer"))
else:
    ROOT = Path.home() / "Music" / "YTPlayer"
COV = ROOT / "covers"
INDEX = ROOT / "library.json"
UA = {"User-Agent": "Mozilla/5.0"}
BAD = re.compile(r"playlist|megamix|mixtape|compilation|full album|non[- ]?stop|best of|top\s?\d+|\b\d+\s*(hours?|hrs?)\b|\bhour\b", re.I)

SECTIONS = [
    ("Domů", ["top hits 2026", "top songs this week", "new music official video"]),
    ("Pop", ["pop hits", "best pop songs", "new pop songs 2026"]),
    ("Rock", ["rock hits", "classic rock songs", "new rock songs 2026"]),
    ("Hip-hop", ["hip hop hits", "rap songs", "new rap songs 2026"]),
    ("Electronic", ["electronic dance hits", "edm songs", "house music official"]),
    ("Alternative", ["alternative hits", "indie songs", "alternative rock songs"]),
    ("R&B / Soul", ["r&b hits", "soul songs", "new r&b songs"]),
    ("Country", ["country hits", "country songs", "new country songs"]),
    ("Reggae", ["reggae hits", "reggae songs", "dancehall hits"]),
    ("Latin", ["latin hits", "reggaeton songs", "spanish pop songs"]),
    ("K-pop", ["kpop hits", "kpop songs", "new kpop music video"]),
    ("Jazz", ["jazz songs", "smooth jazz tracks", "jazz classics"]),
    ("Classical", ["classical music piece", "piano classical", "orchestral classical"]),
    ("Metal", ["metal hits", "heavy metal songs", "thrash metal songs", "Metallica songs", "Megadeth songs", "Pantera songs"]),
    ("Ambient", ["ambient music", "chill ambient", "ambient electronic"]),
    ("Lo-Fi", ["lofi hip hop song", "lofi beats track", "chill lofi"]),
    ("80. léta", ["80s hits", "80s songs", "80s pop rock"]),
    ("90. léta", ["90s hits", "90s songs", "90s rock"]),
    ("2000s", ["2000s hits", "2000s songs", "2000s pop rock"]),
    ("České hity", ["česká hudba hity", "česká písnička", "čeští zpěváci hity"]),
    ("Český a slovenský rap", ["český rap", "slovenský rap", "cz sk rap hity"]),
]
SECTIONS = [(n, qs + [f"{qs[0]} best songs ever", f"{qs[0]} official music video"]) for n, qs in SECTIONS]

# ---------------------------------------------------------------- Glassify
# Designove tokeny. Tady se ladi cely vzhled.
# CSS promenne zde nahrazuje dict GLASS:
#   --glass-blur      -> GLASS["glass_blur"]    rozmazani pozadi (px)
#   --glass-opacity   -> GLASS["glass_opacity"] pruhlednost panelu (0-1)
#   --glass-border    -> GLASS["glass_border"]  sila bileho ramecku (0-1)
#   --glass-radius    -> GLASS["glass_radius"]  zaobleni rohu (px)
#   --bg-brightness   -> GLASS["bg_brightness"] jas pozadi (0-1)
GLASS = {
    "glass_blur": 45,        # rozmazani pozadi
    "glass_opacity": 0.45,   # pruhlednost panelu
    "glass_border": 0.08,    # sila bileho ramecku
    "glass_radius": 16,      # zaobleni panelu
    "bg_brightness": 0.45,   # jas pozadi (0-1)
    "bg_scale": 1.10,        # mirne zvetseni pozadi, aby nebyly prazdne okraje
    "fade_ms": 600,          # delka prechodu pri zmene obalu
    "panel_gap": 18,         # mezera mezi panely
    "page_pad": 18,          # vnejsi okraj okna
    "accent": "#35e08c",
    "accent_2": "#7c5cff",
    "text": "#ece9f5",
    "text_dim": "#a49fba",
}


def _rgba(hexcol, alpha):
    h = hexcol.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


if ANDROID:  # telefon: mensi rozmazani a kratsi prechody
    GLASS["glass_blur"] = 16
    GLASS["fade_ms"] = 250

GL_R = GLASS["glass_radius"]
GL_PANEL = _rgba("#12141a", GLASS["glass_opacity"])
GL_PANEL_SOFT = _rgba("#12141a", min(1.0, GLASS["glass_opacity"] * 1.5))
GL_PANEL_STRONG = _rgba("#12141a", min(1.0, GLASS["glass_opacity"] + 0.13))
GL_BORDER = f"1px solid rgba(255, 255, 255, {GLASS['glass_border']:.2f})"

# QSS neumi CSS promenne, proto je sablona plnena z GLASS pres $placeholdery.
QSS = Template("""
QMainWindow, QWidget { background: transparent; color: $text; font-size: 13px; }
QLabel { background: transparent; }
QDialog, QMessageBox, QInputDialog { background: #12121a; border-radius: $r; }
QDialog QLabel, QMessageBox QLabel, QInputDialog QLabel { color: $text; }

/* sklenene panely: bocni panel, hlavni plocha, spodni prehravac */
QWidget#glass, QWidget#main, QWidget#bar {
    background: $panel;
    border: $border;
    border-radius: $r;
}
/* prehravac: o neco hustsi sklo + svetly odlesk nahore */
QWidget#bar {
    background: $panel_strong;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-top: 1px solid rgba(255, 255, 255, 0.20);
}
QWidget#glassSoft { background: $panel_soft; border: $border; border-radius: $r; }
QWidget#hdr {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 rgba(76, 42, 99, 140), stop:0.45 rgba(43, 47, 99, 115),
        stop:1 rgba(18, 18, 26, 140));
    border: $border;
    border-radius: $r;
}

QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: rgba(255, 255, 255, 0.18); border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: rgba(255, 255, 255, 0.30); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

/* panel s textem skladby */
QScrollArea { background: transparent; border: none; }

/* seznam v bocnim panelu = sklenene polozky */
QListWidget { background: transparent; border: none; padding: 4px 6px; outline: none; }
QListWidget::item { padding: 13px 14px; margin: 2px 2px; border-radius: 10px; color: $dim; border: 1px solid transparent; }
QListWidget::item:hover { background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.08); color: #fff; }
QListWidget::item:selected { background: rgba(53, 224, 140, 0.14); border: 1px solid rgba(53, 224, 140, 0.38); color: $accent; font-weight: bold; }

/* hledani */
QLineEdit { background: rgba(255, 255, 255, 0.06); border: $border; border-radius: 999px; padding: 12px 22px; color: $text; selection-background-color: $accent2; }
QLineEdit:hover { background: rgba(255, 255, 255, 0.09); }
QLineEdit:focus { border: 1px solid rgba(53, 224, 140, 0.55); background: rgba(255, 255, 255, 0.10); }

/* tabulka skladeb */
QTableWidget { background: transparent; border: none; gridline-color: transparent; outline: none; }
QTableWidget::item { padding: 8px 12px; border-radius: 10px; color: $text; background: transparent; }
QTableWidget::item:hover { background: transparent; }
QTableWidget::item:selected { background: transparent; color: $text; }
QHeaderView::section { background: transparent; color: $dim; border: none; border-bottom: 1px solid rgba(255, 255, 255, 0.08); padding: 10px; font-size: 10px; font-weight: bold; letter-spacing: 1.2px; }

/* kontextove menu */
QMenu { background: rgba(20, 20, 28, 0.98); border: 1px solid rgba(255, 255, 255, 0.12); border-radius: $r; padding: 6px; }
QMenu::item { padding: 8px 22px; border-radius: 8px; }
QMenu::item:selected { background: rgba(124, 92, 255, 0.85); color: #fff; }
QMenu::separator { height: 1px; background: rgba(255, 255, 255, 0.10); margin: 6px 4px; }

/* tlacitka jako vrstvene sklo */
QPushButton { background: rgba(255, 255, 255, 0.06); border: $border; border-radius: 12px; font-size: 18px; padding: 6px 10px; color: $dim; }
QPushButton:hover { background: rgba(255, 255, 255, 0.12); border: 1px solid rgba(255, 255, 255, 0.20); color: #fff; }
QPushButton:pressed { background: rgba(255, 255, 255, 0.16); }
QPushButton#play { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #52efaa, stop:1 $accent); color: #04120b; border: 1px solid rgba(255, 255, 255, 0.30); border-radius: 24px; min-width: 48px; max-width: 48px; min-height: 48px; max-height: 48px; font-size: 19px; font-weight: bold; }
QPushButton#play:hover { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #7df7bf, stop:1 #46eda0); border: 1px solid rgba(255, 255, 255, 0.60); }
QPushButton#accent { background: $accent; color: #04120b; border: 1px solid rgba(255, 255, 255, 0.25); border-radius: 19px; padding: 9px 24px; font-size: 12px; font-weight: bold; }
QPushButton#accent:hover { background: #5ceba4; }
QPushButton#ghost { background: rgba(255, 255, 255, 0.07); color: $text; border: 1px solid rgba(255, 255, 255, 0.16); border-radius: 19px; padding: 8px 20px; font-size: 12px; font-weight: bold; }
QPushButton#ghost:hover { background: rgba(255, 255, 255, 0.12); border: 1px solid rgba(255, 255, 255, 0.28); }

/* posuvnik prubehu: tenka lista, gradient, uchyt jen pri najeti mysi */
QSlider { background: transparent; }
QSlider::groove:horizontal { height: 3px; background: rgba(255, 255, 255, 0.12); border: none; border-radius: 2px; }
QSlider::add-page:horizontal { background: transparent; }
QSlider::sub-page:horizontal { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 $accent, stop:1 #46e6c0); border-radius: 2px; }
QSlider::handle:horizontal { background: transparent; width: 12px; height: 12px; margin: -5px 0px; border-radius: 6px; }
QSlider:hover::sub-page:horizontal { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 $accent, stop:1 $accent2); }
QSlider:hover::handle:horizontal { background: #ffffff; }
""").substitute(text=GLASS["text"], dim=GLASS["text_dim"], accent=GLASS["accent"],
                accent2=GLASS["accent_2"], panel=GL_PANEL, panel_soft=GL_PANEL_SOFT,
                panel_strong=GL_PANEL_STRONG, border=GL_BORDER, r=f"{GL_R}px")


def ytdlp():
    try:
        import yt_dlp
    except ImportError:
        raise RuntimeError("pip install yt-dlp")
    return yt_dlp


def search_one(yt, q):
    opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True, "noplaylist": True}
    with yt.YoutubeDL(opts) as y:
        info = y.extract_info(q if q.startswith("http") else f"ytsearch80:{q}", download=False)
    entries = info.get("entries")
    single = entries is None
    out = []
    for e in entries or [info]:
        if not e or not e.get("id"):
            continue
        d = int(e.get("duration") or 0)
        if not single and (not 60 <= d <= 600 or BAD.search(e.get("title") or "")):
            continue
        out.append({"id": e["id"], "title": e.get("title") or e["id"],
                    "artist": e.get("channel") or e.get("uploader") or "", "dur": d,
                    "cover": f"https://i.ytimg.com/vi/{e['id']}/mqdefault.jpg", "file": ""})
    return out


def norm(v):
    return re.sub(r"\W+", "", re.sub(r"[\(\[].*?[\)\]]", "", v.lower()))


def f_search(queries):
    yt = ytdlp()
    if isinstance(queries, str):
        queries = [queries]

    def one(q):
        try:
            return search_one(yt, q), None
        except Exception as e:
            return [], e

    with ThreadPoolExecutor(max_workers=len(queries)) as ex:
        res = list(ex.map(one, queries))
    if not any(r for r, _ in res):
        err = next((e for _, e in res if e), None)
        if err:
            raise err
    ids, names, out = set(), set(), []
    for grp in zip_longest(*[r for r, _ in res]):
        for t in grp:
            if not t:
                continue
            k = norm(t["title"]) + "|" + norm(t["artist"])
            if t["id"] in ids or k in names:
                continue
            ids.add(t["id"])
            names.add(k)
            out.append(t)
    return out


def download(t, cb):
    yt = ytdlp()
    ROOT.mkdir(parents=True, exist_ok=True)
    COV.mkdir(parents=True, exist_ok=True)

    def hook(d):
        if d.get("status") == "downloading":
            tot = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if tot:
                cb(d["downloaded_bytes"] * 100 / tot)

    opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "progress_hooks": [hook],
            "format": "bestaudio[ext=m4a]/bestaudio/best", "outtmpl": str(ROOT / "%(id)s.%(ext)s")}
    with yt.YoutubeDL(opts) as y:
        info = y.extract_info(f"https://www.youtube.com/watch?v={t['id']}", download=True)
        path = (info.get("requested_downloads") or [{}])[0].get("filepath") or y.prepare_filename(info)
    if not path or not Path(path).exists() or Path(path).stat().st_size == 0:
        raise RuntimeError("yt-dlp nestáhl žádný audio soubor")
    cover = t["cover"]
    try:
        p = COV / f"{t['id']}.jpg"
        p.write_bytes(fetch_bytes(t["cover"]))
        cover = str(p)
    except Exception:
        pass
    return {"id": t["id"], "title": info.get("title") or t["title"],
            "artist": info.get("channel") or info.get("uploader") or t["artist"],
            "dur": int(info.get("duration") or t["dur"] or 0), "cover": cover, "file": path}


def fetch_bytes(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
        return r.read()


def read_cover(src):
    return fetch_bytes(src) if src.startswith("http") else Path(src).read_bytes()


# ---------------------------------------------------------------- text pisne
# Texty hledame v LRCLIB (zdarma, bez API klice). Vysledek se cachuje na disk.
LRCLIB = "https://lrclib.net"
LRC_UA = {"User-Agent": "YTPlayer 1.0 (PySide6, lokalni aplikace)"}
LYR = ROOT / "lyrics"
PLAYS = ROOT / "plays.json"  # kolikrat se ktera skladba hrala (karta Objevovat)
def audio_mono(buf):
    """Vzorky zvuku jako mono pole -1..1 (nebo None)."""
    fmt = buf.format()
    ch = max(1, fmt.channelCount())
    sf = fmt.sampleFormat()
    raw = bytes(buf.constData())
    if not raw:
        return None
    if sf == QAudioFormat.UInt8:
        a = array.array('B'); a.frombytes(raw)
        off, inv = 128.0, 1.0 / 128.0
    elif sf == QAudioFormat.Int16:
        n = len(raw) & ~1
        if n < 2:
            return None
        a = array.array('h'); a.frombytes(raw[:n])
        off, inv = 0.0, 1.0 / 32768.0
    elif sf == QAudioFormat.Int32:
        n = len(raw) & ~3
        if n < 4:
            return None
        a = array.array('i'); a.frombytes(raw[:n])
        off, inv = 0.0, 1.0 / 2147483648.0
    elif sf == QAudioFormat.Float:
        n = len(raw) & ~3
        if n < 4:
            return None
        a = array.array('f'); a.frombytes(raw[:n])
        off, inv = 0.0, 1.0
    else:
        return None
    n = (len(a) // ch) * ch
    if n < 64:
        return None
    if ch == 1:
        return [(a[i] - off) * inv for i in range(n)]
    return [(sum(a[i:i + ch]) / ch - off) * inv for i in range(0, n, ch)]


# FFT bez numpy: velikost 4096 (3072 vzorku + doplneni nulami), 2,5 ms na volani.
_FFT_N = 4096
_FFT_PLAN = None
_HANN = {}
_BANDS = {}


def _fft_plan():
    global _FFT_PLAN
    if _FFT_PLAN is None:
        n = _FFT_N
        bits = n.bit_length() - 1
        rev = [0] * n
        for i in range(1, n):
            rev[i] = (rev[i >> 1] >> 1) | ((i & 1) << (bits - 1))
        tw, length = [], 2
        while length <= n:
            ang = -2.0 * math.pi / length
            tw.append([complex(math.cos(ang * k), math.sin(ang * k)) for k in range(length // 2)])
            length <<= 1
        _FFT_PLAN = (rev, tw)
    return _FFT_PLAN


def _fft(x):
    n = len(x)
    rev, tw = _fft_plan()
    x = [x[rev[i]] for i in range(n)]
    length = 2
    for ws in tw:
        half = length >> 1
        for i in range(0, n, length):
            for k in range(half):
                u = x[i + k]
                t = x[i + k + half] * ws[k]
                x[i + k] = u + t
                x[i + k + half] = u - t
        length <<= 1
    return x


def _hann(n):
    w = _HANN.get(n)
    if w is None:
        w = _HANN[n] = [0.5 - 0.5 * math.cos(2.0 * math.pi * i / (n - 1)) for i in range(n)]
    return w


def _band_ranges(sr, bands):
    key = (sr, bands)
    r = _BANDS.get(key)
    if r is None:
        ratio = (min(16000.0, sr / 2.0) / 45.0) ** (1.0 / bands)
        r = []
        for i in range(bands):
            e0 = 45.0 * (ratio ** i)
            e1 = e0 * ratio
            k0 = max(1, int(math.ceil(e0 * _FFT_N / sr)))
            k1 = min(_FFT_N // 2 + 1, int(math.ceil(e1 * _FFT_N / sr)))
            r.append((k0, k1, e0))
        _BANDS[key] = r
    return r


def spectrum_of(mono, sr, bands=44):
    """Uroven pasem 0..1 z mono vzorku (pro sloupce vizualizeru)."""
    if mono is None:
        return [0.0] * bands
    mono = mono[-3072:]
    n = len(mono)
    if n < 512:
        return [0.0] * bands
    sr = max(8000, sr)
    mean = sum(mono) / n
    win = _hann(n)
    x = [complex((mono[i] - mean) * win[i], 0.0) for i in range(n)]
    x += [0j] * (_FFT_N - n)
    X = _fft(x)
    scale = 1.0 / (sum(win) * 0.5)
    mag = [abs(X[k]) * scale for k in range(_FFT_N // 2 + 1)]
    out = []
    for k0, k1, e0 in _band_ranges(sr, bands):
        if k1 <= k0:
            out.append(0.0)
            continue
        # RMS pasma: mene skace nez jedina spicka
        s = 0.0
        for k in range(k0, k1):
            s += mag[k] * mag[k]
        e = math.sqrt(s / (k1 - k0))
        db = 20.0 * math.log10(e + 1e-9)
        # vyssi pasma maji mene energie, pridame sklon +4,5 dB za oktavu
        tilt = 4.5 * math.log2(max(1.0, e0 / 45.0))
        v = (db + tilt + 66.0) / 60.0
        out.append(max(0.0, min(1.0, v)))
    return out


def synth_levels(t, bands=44):
    """Nahradni sloupce, kdyz telefon neposila zvukova data."""
    out = []
    for i in range(bands):
        x = i / bands
        a = 0.5 + 0.5 * math.sin(t * 2.1 + i * 0.42)
        b = 0.5 + 0.5 * math.sin(t * 3.7 + i * 0.17 + 1.3)
        v = (0.55 * a + 0.45 * b) * (1.0 - 0.55 * x)
        out.append(max(0.02, min(1.0, v)))
    return out


def spectrum(buf, bands=44):
    """Uroven pasem 0..1 z jednoho bloku zvuku (pro sloupce vizualizeru)."""
    mono = audio_mono(buf)
    if mono is None:
        return [0.0] * bands
    return spectrum_of(mono, buf.format().sampleRate(), bands)


class Bars(QWidget):
    """Sloupce podle hudby, jako v cava."""

    N = 44
    RISE = 30.0        # jak rychle sloupec roste (1/s)
    FALL = 5.5         # jak rychle sloupec klesa (1/s)
    MIN_V = 0.045      # nejmensi uroven: cara je videt vzdy

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.levels = [self.MIN_V] * self.N
        self.targets = [self.MIN_V] * self.N
        self.hist = []
        self.gain = 1.0
        self.last_t = time.monotonic()
        # 60 snimku za sekundu: kresba je plynula i mezi bloky zvuku
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def set_levels(self, vals):
        """Novy blok zvuku: jen novy cil, kresba se k nemu plynule dojede."""
        vals = list(vals)[: self.N]
        vals += [0.0] * (self.N - len(vals))
        # filtr sumu: prumer poslednich tri bloku (prostredni vazi nejvic)
        self.hist = (self.hist + [vals])[-3:]
        w = [0.25, 0.5, 1.0][-len(self.hist):]
        tot = sum(w)
        # automaticka hlasitost (jako cava): nejhlasitejsi pasmo je vzdy plne
        top = max(vals) if vals else 0.0
        if top > 0.02:
            g = 1.0 / top
            self.gain += (g - self.gain) * 0.20
        for i in range(self.N):
            v = sum(k * row[i] for k, row in zip(w, self.hist)) / tot
            # sousedni pasma: prechod mezi sloupci je plynuly, ne skokovy
            a = vals[max(0, i - 1)]
            b = vals[min(self.N - 1, i + 1)]
            v = (0.70 * v + 0.15 * a + 0.15 * b) * self.gain
            self.targets[i] = max(self.MIN_V, min(1.0, v))
        self.update()

    def tick(self):
        now = time.monotonic()
        dt = min(0.10, max(0.0, now - self.last_t))
        self.last_t = now
        if not self.isVisible():
            return
        # plynuly prechod k cili: rychle nahoru, pomaleji dolu (jako cava)
        k_up = 1.0 - math.exp(-self.RISE * dt)
        k_dn = 1.0 - math.exp(-self.FALL * dt)
        moved = False
        for i in range(self.N):
            cur, tgt = self.levels[i], self.targets[i]
            k = k_up if tgt > cur else k_dn
            new = cur + (tgt - cur) * k
            if abs(new - cur) > 0.0005:
                self.levels[i] = new
                moved = True
        if moved:
            self.update()

    def paintEvent(self, e):
        w, h = self.width(), self.height()
        if w < 8 or h < 8:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = self.N
        gap = max(3.0, w * 0.009)
        bw = max(2.0, (w - gap * (n - 1)) / n)
        g = QLinearGradient(0, h, 0, 0)
        g.setColorAt(0.0, QColor(70, 200, 150, 215))
        g.setColorAt(0.55, QColor(120, 190, 240, 215))
        g.setColorAt(1.0, QColor(176, 162, 240, 215))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        cy = h * 0.5
        half = (cy - 6) * 0.86
        for i in range(n):
            # sloupec je videt vzdy: i v tichu zustane mala cara
            lv = max(self.MIN_V, min(1.0, self.levels[i]))
            bh = max(3.0, lv * half)
            x = i * (bw + gap)
            p.drawRoundedRect(QRectF(x, cy - bh, bw, bh * 2), bw * 0.5, bw * 0.5)
        p.end()


LYR_NORMAL = "color:#a49fba;font-size:15px;font-weight:600;background:transparent"
LYR_ACTIVE = "color:#ffffff;font-size:17px;font-weight:800;background:transparent"
# mala kulata ikona (karaoke rezim, zavreni) - bez velkeho paddingu
ICON_BTN = ("QPushButton{background:rgba(255,255,255,0.07);color:%s;border:1px solid rgba(255,255,255,0.16);"
            "border-radius:19px;font-size:15px;font-weight:bold;padding:0;}"
            "QPushButton:hover{background:rgba(255,255,255,0.13);}")


def icon_btn_style(color, d=40, fs=None):
    return ("QPushButton{background:rgba(255,255,255,0.07);color:%s;border:1px solid rgba(255,255,255,0.16);"
            "border-radius:%dpx;font-size:%dpx;font-weight:bold;padding:0;}"
            "QPushButton:hover{background:rgba(255,255,255,0.13);}") % (color, d // 2, fs or max(14, d // 3))


def scaled_css(css, s):
    """Zmensi vsechny hodnoty v px ve stylu podle faktoru s (1.0 = puvodni)."""
    if not css or abs(s - 1.0) < 0.004:
        return css

    def rep(m):
        v = float(m.group(1))
        if abs(v) < 1.0:
            return f"{v * s:.2f}px"
        n = max(1, int(round(abs(v) * s)))
        return f"{-n if v < 0 else n}px"

    return re.sub(r"(-?\d+(?:\.\d+)?)px", rep, css)


# ---------------------------------------------------------------- karaoke nastaveni
# Volby textoveho rezimu se ukladaji do ROOT/focus.json.
FOCUS_JSON = ROOT / "focus.json"
GRADIENTS = {
    "Fialová noc": ((76, 42, 99), (43, 47, 99), (11, 9, 16)),
    "Modrá noc": ((30, 52, 120), (22, 38, 82), (8, 10, 20)),
    "Černá": ((34, 34, 40), (18, 18, 24), (8, 8, 10)),
    "Růžová": ((110, 40, 90), (52, 30, 72), (10, 8, 14)),
    "Zelená": ((24, 86, 74), (20, 52, 60), (8, 12, 14)),
}
FOCUS = {"font": "", "weight": 900, "italic": False, "color": "#ffffff",
         "bg": "Fialová noc", "size": 100, "style": "Více řádků"}
TEXT_STYLES = ("Více řádků", "Dva řádky", "Jeden řádek")


def load_focus():
    try:
        d = json.loads(FOCUS_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    for k in list(FOCUS):
        if k in d:
            FOCUS[k] = d[k]
    if FOCUS["bg"] not in GRADIENTS:
        FOCUS["bg"] = "Fialová noc"
    if FOCUS.get("style") not in TEXT_STYLES:
        FOCUS["style"] = TEXT_STYLES[0]


def save_focus():
    try:
        ROOT.mkdir(parents=True, exist_ok=True)
        FOCUS_JSON.write_text(json.dumps(FOCUS, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def _clean(s):
    """Odstrani zavorky typu (Official Music Video) [4K] z nazvu."""
    s = re.sub(r"[\(\[\{][^\)\]\}]*[\)\]\}]", " ", s or "")
    return re.sub(r"\s+", " ", s).strip(" -–—|")


def _artist(s):
    s = re.sub(r"\s*-\s*topic$", "", s or "", flags=re.I)
    s = re.sub(r"\s*(vevo|official|music|records|channel)$", "", s, flags=re.I)
    return s.strip(" -–—|")


def lrc_parse(text):
    """[00:17.12] radek  ->  [[17120, "radek"], ...]"""
    out = []
    for line in (text or "").splitlines():
        m = re.match(r"\[(\d+):(\d+(?:\.\d+)?)\]\s*(.*)", line.strip())
        if not m:
            continue
        ms = int(int(m.group(1)) * 60000 + float(m.group(2)) * 1000)
        txt = m.group(3).strip()
        if txt:
            out.append([ms, txt])
    return out


def _api(path, params):
    url = f"{LRCLIB}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers=LRC_UA)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def fetch_lyrics(t):
    """Najde text skladby. Vraci dict: status, lines, plain."""
    LYR.mkdir(parents=True, exist_ok=True)
    cache = LYR / f"{t['id']}.json"
    if cache.exists():
        try:
            return json.loads(cache.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass

    title, artist = _clean(t["title"]), _artist(t["artist"])
    dur = int(t.get("dur") or 0)
    # zkus "Interpret - Skladba" i druhou stranu
    pairs = [(title, artist)]
    m = re.match(r"^(.{1,60}?)\s+[-–—]\s+(.{1,120})$", title)
    if m:
        pairs.append((_clean(m.group(2)), _clean(m.group(1))))

    rec = None
    for name, art in pairs:
        if not name or not art:
            continue
        params = {"track_name": name, "artist_name": art}
        if dur:
            params["duration"] = dur
        try:
            rec = _api("/api/get", params)
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            if e.code == 429:
                raise RuntimeError("LRCLIB je zaneprázdněn, zkuste to za chvíli")
            raise

    if rec is None:
        try:
            hits = _api("/api/search", {"q": f"{artist} {title}".strip()}) or []
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            hits = []
        hits = [h for h in hits if h.get("syncedLyrics") or h.get("plainLyrics")]
        if hits:
            rec = min(hits, key=lambda h: abs((h.get("duration") or 0) - dur) if dur else 0)

    res = {"status": "none", "lines": [], "plain": ""}
    if rec:
        if rec.get("instrumental"):
            res["status"] = "instrumental"
        elif rec.get("syncedLyrics") and lrc_parse(rec["syncedLyrics"]):
            res["status"] = "synced"
            res["lines"] = lrc_parse(rec["syncedLyrics"])
        elif rec.get("plainLyrics"):
            res["status"] = "plain"
            res["plain"] = rec["plainLyrics"]
    try:
        cache.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return res


def square(pm, n, r=6):
    pm = pm.scaled(n, n, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    pm = pm.copy((pm.width() - n) // 2, (pm.height() - n) // 2, n, n)
    out = QPixmap(n, n)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, n, n, r, r)
    p.setClipPath(path)
    p.drawPixmap(0, 0, pm)
    p.end()
    return out


def eq_icon(phase, size=44):
    """Animovany ekvalizer pro radek, ktery prave hraje."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    bars, bw, gap = 4, 4, 3
    x = (size - (bars * bw + (bars - 1) * gap)) // 2
    shapes = (0.35, 0.75, 0.5, 0.9)
    for i in range(bars):
        k = (phase / 10.0 + i * 0.31) % 1.0
        f = abs(1.0 - 2.0 * k)
        hh = size * (0.16 + 0.62 * shapes[i] * (0.3 + 0.7 * f))
        r = QRectF(x + i * (bw + gap), (size - hh) / 2, bw, hh)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(GLASS["accent"]))
        p.drawRoundedRect(r, 2, 2)
    p.end()
    return pm


def fmt(ms):
    s = max(0, int(ms // 1000))
    return f"{s // 60}:{s % 60:02d}"


class Bus(QObject):
    result = Signal(object, object)
    error = Signal(object, str)
    progress = Signal(str, float)


class Job(QRunnable):
    def __init__(self, bus, tag, fn, *args):
        super().__init__()
        self.bus, self.tag, self.fn, self.args = bus, tag, fn, args

    def run(self):
        try:
            self.bus.result.emit(self.tag, self.fn(*self.args))
        except Exception as e:
            self.bus.error.emit(self.tag, str(e))


class Slider(QSlider):
    """Posuvník, který skočí tam, kam klikneš, a dá se táhnout."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setCursor(Qt.PointingHandCursor)

    def _jump(self, x):
        v = QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), int(x), max(1, self.width()))
        if v != self.value():
            self.setValue(v)
            self.sliderMoved.emit(v)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.maximum() > self.minimum():
            self.setSliderDown(True)
            self._jump(e.position().x())
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.isSliderDown():
            self._jump(e.position().x())
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self.isSliderDown():
            self._jump(e.position().x())
            self.setSliderDown(False)
            self.sliderReleased.emit()
        else:
            super().mouseReleaseEvent(e)


class RowDelegate(QStyledItemDelegate):
    """Zaoblene radky tabulky: hover a zvyrazneny radek, ktery prave hraje."""

    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.playing = -1
        self.hover = -1

    def paint(self, p, opt, idx):
        row = idx.row()
        p.save()
        p.setRenderHint(QPainter.Antialiasing, True)
        # jeden zaobleny tvar pro cely radek, kazda bunka vykresli svuj vyrez
        s = float(getattr(self, "scale", 1.0))
        full = QRectF(4.0 * s, opt.rect.top() + 3.0 * s,
                      max(10.0, self.view.viewport().width() - 8.0 * s), opt.rect.height() - 6.0 * s)
        path = QPainterPath()
        path.addRoundedRect(full, 10 * s, 10 * s)
        p.setClipRect(opt.rect)
        if row == self.playing:
            p.fillPath(path, QColor(45, 212, 170, 48))
            pen = QPen(QColor(140, 255, 215, 95))
            pen.setWidthF(1.0)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        elif row == self.hover:
            p.fillPath(path, QColor(255, 255, 255, 16))
        elif row % 2 == 1:  # zebra: liche radky o neco svetlejsi
            p.fillPath(path, QColor(255, 255, 255, 12))
        p.restore()
        o = QStyleOptionViewItem(opt)
        o.state &= ~(QStyle.State_Selected | QStyle.State_MouseOver)
        super().paint(p, o, idx)


class FocusSettings(QDialog):
    """Nastaveni textoveho rezimu: styl pisma a podklad."""

    COLORS = (("Bílá", "#ffffff"), ("Zelená", "#35e08c"), ("Fialová", "#b6a6ff"),
              ("Žlutá", "#ffd166"), ("Růžová", "#ff7ab6"))

    def __init__(self, parent):
        super().__init__(parent)
        self.main = parent
        self.setWindowTitle("Nastavení")
        self.setMinimumWidth(480)
        form = QFormLayout(self)
        form.setContentsMargins(26, 26, 26, 26)
        form.setSpacing(18)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.cb_font = QComboBox()
        self.cb_font.addItem("Výchozí")
        for fam in sorted(QFontDatabase.families()):
            self.cb_font.addItem(fam)
        self.cb_font.setCurrentText(FOCUS["font"] or "Výchozí")

        self.cb_style = QComboBox()
        for name in TEXT_STYLES:
            self.cb_style.addItem(name)
        self.cb_style.setCurrentText(FOCUS.get("style", TEXT_STYLES[0]))

        self.cb_weight = QComboBox()
        for name, val in (("Normální", 400), ("Polotučné", 600), ("Tučné", 700), ("Černé", 900)):
            self.cb_weight.addItem(name, val)
        self.cb_weight.setCurrentIndex(max(0, self.cb_weight.findData(FOCUS["weight"])))

        self.chk_italic = QCheckBox("Kurzíva")
        self.chk_italic.setChecked(bool(FOCUS["italic"]))

        self.cb_color = QComboBox()
        for name, val in self.COLORS:
            self.cb_color.addItem(name, val)
        self.cb_color.setCurrentIndex(max(0, self.cb_color.findData(FOCUS["color"])))

        self.cb_bg = QComboBox()
        for name in GRADIENTS:
            self.cb_bg.addItem(name)
        self.cb_bg.setCurrentText(FOCUS["bg"])

        self.sl_size = Slider(Qt.Horizontal)
        self.sl_size.setStyleSheet("background: transparent;")
        self.sl_size.setRange(60, 140)
        self.sl_size.setValue(int(FOCUS["size"]))
        self.lb_size = QLabel(f"{FOCUS['size']} %")
        size_row = QHBoxLayout()
        size_row.addWidget(self.sl_size, 1)
        size_row.addWidget(self.lb_size)

        form.addRow("Styl textu", self.cb_style)
        form.addRow("Písmo", self.cb_font)
        form.addRow("Tloušťka", self.cb_weight)
        form.addRow("", self.chk_italic)
        form.addRow("Barva textu", self.cb_color)
        form.addRow("Pozadí", self.cb_bg)
        form.addRow("Velikost", size_row)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

        self.cb_font.currentTextChanged.connect(self.apply)
        self.cb_style.currentTextChanged.connect(self.apply)
        self.cb_weight.currentIndexChanged.connect(self.apply)
        self.chk_italic.toggled.connect(self.apply)
        self.cb_color.currentIndexChanged.connect(self.apply)
        self.cb_bg.currentTextChanged.connect(self.apply)
        self.sl_size.valueChanged.connect(self.apply)

    def apply(self):
        fam = self.cb_font.currentText()
        FOCUS["font"] = "" if fam == "Výchozí" else fam
        FOCUS["weight"] = self.cb_weight.currentData() or 900
        FOCUS["italic"] = self.chk_italic.isChecked()
        FOCUS["color"] = self.cb_color.currentData() or "#ffffff"
        FOCUS["bg"] = self.cb_bg.currentText()
        FOCUS["size"] = self.sl_size.value()
        FOCUS["style"] = self.cb_style.currentText()
        self.lb_size.setText(f"{FOCUS['size']} %")
        self.main.f_apply()


MICROBIT_BAUD = 115200


def microbit_port():
    """Najde seriovy port micro:bitu. Vraci None, kdyz port neni."""
    if serial is None or ANDROID:
        return None
    try:
        from serial.tools import list_ports
        for p in list_ports.comports():
            desc = (p.description or "").lower()
            if (p.vid, p.pid) in ((0x0D28, 0x0204), (0x0D28, 0x0205)) or "micro:bit" in desc:
                return p.device
    except Exception:
        pass
    for c in ("/dev/ttyACM0", "/dev/ttyACM1", "/dev/ttyUSB0"):
        if os.path.exists(c):
            return c
    return None


class MicrobitWorker(QThread):
    """Cte radky ze seriove linky micro:bitu a posila je jako signal."""
    event_received = Signal(str)
    failed = Signal(str)

    def __init__(self, port=None, baud=MICROBIT_BAUD, parent=None):
        super().__init__(parent)
        self.port = port
        self.baud = baud
        self.running = True

    def stop(self):
        self.running = False

    def run(self):
        while self.running:
            port = self.port or microbit_port()
            if not port:
                self.msleep(2000)
                continue
            try:
                with serial.Serial(port, self.baud, timeout=0.5) as ser:
                    while self.running:
                        line = ser.readline()
                        if not line:
                            continue
                        raw = line.decode("utf-8", "ignore")
                        # micro:bit posila pri startu i sum; bereme posledni slovo
                        parts = re.split(r"[^A-Za-z0-9_]+", raw)
                        cmd = next((p for p in reversed(parts) if p), "")
                        if cmd:
                            self.event_received.emit(cmd)
            except Exception as e:
                self.failed.emit(f"{port}: {e}")
                self.msleep(3000)


class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self._sc = 1.0
        self._dyn_css = {}
        self._scale_timer = None
        self.setWindowTitle("YT Library Player")
        if ANDROID:
            scr = QApplication.primaryScreen()
            g = scr.availableGeometry() if scr else None
            self.resize(g.width(), g.height()) if g else self.resize(1080, 1920)
        else:
            self.resize(1200, 760)
            self.setAttribute(Qt.WA_TranslucentBackground, True)  # pruhledne okno
        ROOT.mkdir(parents=True, exist_ok=True)
        self.pool = QThreadPool.globalInstance()
        self.tpool = QThreadPool()
        self.tpool.setMaxThreadCount(4)
        self.bus = Bus()
        self.bus.result.connect(self.on_result)
        self.bus.error.connect(self.on_error)
        self.bus.progress.connect(self.on_progress)
        load_focus()
        self.lib, self.pls = self.load_lib()
        self.plays, self.disc = self.load_plays(), False
        self.tracks, self.mode, self.cur_pl, self.view = [], "lib", None, ["lib"]
        self.cur, self.key, self.req = -1, None, 0
        self.dl, self.prog, self.want, self.shuffle = set(), {}, {}, False
        self.loop = False
        self.hist, self.thumbs, self.treq = [], {}, set()
        self.f_covers, self.f_next_id = {}, None

        self.player = QMediaPlayer()
        self.audio = QAudioOutput()
        self.audio.setVolume(0.6)
        self.player.setAudioOutput(self.audio)
        try:
            self.md = QMediaDevices()
            self.md.audioOutputsChanged.connect(self.sync_audio_device)
        except Exception:
            self.md = None
        self.player.positionChanged.connect(self.on_pos)
        self.player.durationChanged.connect(self.on_dur)
        self.player.playbackStateChanged.connect(self.on_state)
        self.player.mediaStatusChanged.connect(self.on_media)
        self.player.errorOccurred.connect(lambda e, msg: self.status.setText(f"Chyba přehrávání: {msg}"))
        self.vis_mode, self.vis_last = False, 0.0
        self.ahist = None
        # QAudioBufferOutput je jen na FFmpeg backendu; na Androidu nemusi byt
        self.abuf = None
        try:
            self.abuf = QAudioBufferOutput()
            self.abuf.audioBufferReceived.connect(self.on_audio)
            self.player.setAudioBufferOutput(self.abuf)
        except Exception:
            self.abuf = None

        brand = QLabel("♪  YT Player")
        brand.setStyleSheet("font-size:20px;font-weight:800;color:#fff;padding:8px 8px 14px 8px;letter-spacing:0.3px")
        brand.setText(f"<span style='color:{GLASS['accent']}'>♪</span>  YT Player")
        self.brand = brand
        self.side = QListWidget()
        self.side.currentRowChanged.connect(self.on_section)
        self.side.setContextMenuPolicy(Qt.CustomContextMenu)
        self.side.customContextMenuRequested.connect(self.on_side_menu)
        sidel = QVBoxLayout()
        sidel.setContentsMargins(12, 14, 12, 12)
        sidel.setSpacing(12)
        sidel.addWidget(brand)
        sidel.addWidget(self.side)
        self.b_settings = QPushButton("⚙   Nastavení")
        self.b_settings.setObjectName("ghost")
        self.b_settings.setToolTip("Nastavení vzhledu a textu")
        self.b_settings.setCursor(Qt.PointingHandCursor)
        self.b_settings.clicked.connect(self.open_focus_settings)
        sidel.addWidget(self.b_settings)
        sidew = QWidget()
        sidew.setObjectName("glass")
        sidew.setAttribute(Qt.WA_StyledBackground, True)
        sidew.setLayout(sidel)
        sidew.setFixedWidth(150 if ANDROID else 232)
        sidew.setGraphicsEffect(self.panel_shadow(sidew))
        self.sidew = sidew

        self.search = QLineEdit()
        self.search.setPlaceholderText("Hledat písničku nebo vložit odkaz na video…")
        self.search.returnPressed.connect(self.do_search)

        self.h_cover = QLabel()
        hs = 76 if ANDROID else 112
        self.h_cover.setFixedSize(hs, hs)
        self.h_cover.setStyleSheet(
            "background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.12);"
            f"border-radius: 14px; color: rgba(255,255,255,0.28); font-size: {hs // 3}px;")
        self.h_cover.setAlignment(Qt.AlignCenter)
        self.h_cover.setText("♪")
        self.h_kind = QLabel("KNIHOVNA")
        self.h_kind.setStyleSheet("color:rgba(255,255,255,0.72);font-size:10px;font-weight:bold;letter-spacing:1.6px")
        self.h_title = QLabel("Knihovna")
        self.h_title.setStyleSheet(f"font-size:{20 if ANDROID else 30}px;font-weight:800;color:#fff;letter-spacing:-0.3px")
        self.status = QLabel("")
        self.status.setStyleSheet("color:rgba(255,255,255,0.66);font-size:12px")
        self.b_playall = QPushButton("▶   Přehrát")
        self.b_playall.setObjectName("accent")
        self.b_shuffleall = QPushButton("⤮   Náhodně")
        self.b_shuffleall.setObjectName("ghost")
        self.b_playall.clicked.connect(lambda: self.play_all(False))
        self.b_shuffleall.clicked.connect(lambda: self.play_all(True))
        for b in (self.b_playall, self.b_shuffleall):
            b.setCursor(Qt.PointingHandCursor)
        # zelene tlacitko dostane jemny zeleny stin
        self.b_playall.setGraphicsEffect(
            self.panel_shadow(self.b_playall, blur=16, dy=4, color=QColor(30, 215, 96, 90)))
        htext = QVBoxLayout()
        htext.setSpacing(8)
        htext.addStretch()
        htext.addWidget(self.h_kind)
        htext.addWidget(self.h_title)
        htext.addWidget(self.status)
        htext.addStretch()
        hrow = QHBoxLayout()
        hrow.setSpacing(22)
        self.b_side = QPushButton("☰")
        self.b_side.setFixedSize(40, 40)
        self.b_side.setToolTip("Menu")
        self.b_side.setCursor(Qt.PointingHandCursor)
        self.b_side.clicked.connect(self.toggle_side)
        if ANDROID:
            hrow.addWidget(self.b_side, 0, Qt.AlignVCenter)
        hrow.addWidget(self.h_cover, 0, Qt.AlignVCenter)
        hrow.addLayout(htext, 1)
        hrow.addWidget(self.b_playall, 0, Qt.AlignVCenter)
        hrow.addWidget(self.b_shuffleall, 0, Qt.AlignVCenter)
        head = QWidget()
        head.setObjectName("hdr")
        head.setAttribute(Qt.WA_StyledBackground, True)
        head.setLayout(hrow)
        head.setFixedHeight(hs + 40)
        hrow.setContentsMargins(24, 20, 24, 20)
        self.head = head
        # ostrejsi nahled obalu v hlavicce, dole prechazi do skla
        self.h_bg = QLabel(head)
        self.h_bg.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.h_bg.setGeometry(head.rect())
        self.h_bg.lower()

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["NÁZEV", "INTERPRET", "STAŽENO", "DÉLKA"])
        for i in (0, 1):
            self.table.horizontalHeaderItem(i).setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.horizontalHeaderItem(2).setTextAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        self.table.horizontalHeaderItem(3).setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setIconSize(QSize(44, 44))
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(58 if ANDROID else 70)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        hh.setHighlightSections(False)
        self.table.cellDoubleClicked.connect(lambda r, c: self.play(r))
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.on_menu)
        self.rowdelegate = RowDelegate(self.table)
        self.table.setItemDelegate(self.rowdelegate)
        self.table.setMouseTracking(True)
        self.table.viewport().setMouseTracking(True)
        self.table.viewport().installEventFilter(self)

        # panel s textem skladby: prekryje seznam, otevira se tlacitkem Text
        self.lyr_lines, self.lyr_lbls, self.lyr_active = [], [], -1
        self.lyr_key, self.lyr_synced, self.lyr_cache = None, False, {}
        self.lyr = QWidget()
        llay = QVBoxLayout(self.lyr)
        llay.setContentsMargins(8, 6, 8, 6)
        llay.setSpacing(12)
        self.lyr_status = QLabel("")
        self.lyr_status.setWordWrap(True)
        self.lyr_status.setStyleSheet("color:#a49fba;font-size:12px")
        self.lyr_scroll = QScrollArea()
        self.lyr_scroll.setWidgetResizable(True)
        self.lyr_scroll.setFrameShape(QScrollArea.NoFrame)
        self.lyr_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lyr_scroll.setStyleSheet("background: transparent; border: none;")
        self.lyr_scroll.viewport().setStyleSheet("background: transparent;")
        self.lyr_body = QWidget()
        self.lyr_box = QVBoxLayout(self.lyr_body)
        self.lyr_box.setContentsMargins(0, 0, 8, 28)
        self.lyr_box.setSpacing(12)
        self.lyr_box.addStretch()
        self.lyr_scroll.setWidget(self.lyr_body)
        llay.addWidget(self.lyr_status)
        llay.addWidget(self.lyr_scroll, 1)
        self.lyr.hide()

        main = QVBoxLayout()
        main.setContentsMargins(20, 20, 20, 16)
        main.setSpacing(GLASS["panel_gap"])
        main.addWidget(self.search)
        main.addWidget(head)
        main.addWidget(self.table)
        main.addWidget(self.lyr, 1)
        mainw = QWidget()
        mainw.setObjectName("main")
        mainw.setAttribute(Qt.WA_StyledBackground, True)
        mainw.setLayout(main)
        mainw.setGraphicsEffect(self.panel_shadow(mainw))

        self.cover = QLabel()
        self.cover.setFixedSize(60, 60)
        self.cover.setStyleSheet(
            "background:rgba(255,255,255,0.06); border:1px solid rgba(255,255,255,0.12);"
            "border-radius:12px; color:rgba(255,255,255,0.28); font-size:24px")
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setText("♪")
        self.title = QLabel("—")
        self.title.setStyleSheet("font-weight:bold")
        self.artist = QLabel("")
        self.artist.setStyleSheet("color:#9d97b3;font-size:12px")
        info = QVBoxLayout()
        info.addStretch()
        info.addWidget(self.title)
        info.addWidget(self.artist)
        info.addStretch()
        left = QHBoxLayout()
        left.addWidget(self.cover)
        left.addLayout(info)
        leftw = QWidget()
        leftw.setLayout(left)
        leftw.setFixedWidth(300)
        leftw.setVisible(not ANDROID)

        self.b_loop = QPushButton("∞")
        self.b_loop.setStyleSheet(icon_btn_style(GLASS["text"], 40, 19))
        self.b_loop.setFixedSize(40, 40)
        self.b_loop.setToolTip("Opakovat skladbu pořád dokola")
        self.b_loop.clicked.connect(self.toggle_loop)
        self.b_prev = QPushButton("⏮")
        self.b_play = QPushButton("▶")
        self.b_play.setObjectName("play")
        self.b_next = QPushButton("⏭")
        for b in (self.b_prev, self.b_next):
            b.setStyleSheet(icon_btn_style(GLASS["text"], 40, 16))
            b.setFixedSize(40, 40)
        self.b_vis = QPushButton("📊 Vizualizér")
        self.b_vis.setObjectName("ghost")
        self.b_vis.setToolTip("Vizualizér: sloupce podle hudby")
        self.b_vis.clicked.connect(lambda: self.toggle_focus(True))
        self.b_focus = QPushButton("🎤")
        self.b_focus.setStyleSheet(icon_btn_style(GLASS["text"], 40, 15))
        self.b_focus.setToolTip("Karaoke režim: jen text, název a časová osa")
        self.b_focus.setFixedSize(40, 40)
        self.b_focus.clicked.connect(self.toggle_focus)
        self.b_prev.clicked.connect(self.prev)
        self.b_play.clicked.connect(self.toggle)
        self.b_next.clicked.connect(self.next)
        btns = QHBoxLayout()
        btns.setSpacing(18)
        btns.addStretch()
        for b in (self.b_loop, self.b_prev, self.b_play, self.b_next, self.b_vis, self.b_focus):
            b.setCursor(Qt.PointingHandCursor)
            btns.addWidget(b)
        btns.addStretch()

        self.t_cur = QLabel("0:00")
        self.t_tot = QLabel("0:00")
        for t in (self.t_cur, self.t_tot):
            t.setFixedWidth(38)
            t.setStyleSheet("color:#8f89a6;font-size:11px;font-weight:600")
        self.t_cur.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.t_tot.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.seek = Slider(Qt.Horizontal)
        self.seek.setRange(0, 1)
        self.seek.setMinimumHeight(18)
        self.seek.setStyleSheet("background: transparent;")  # aby neprosvitalo bile pozadi
        self.seek.sliderMoved.connect(self.player.setPosition)
        seekrow = QHBoxLayout()
        seekrow.addWidget(self.t_cur)
        seekrow.addWidget(self.seek)
        seekrow.addWidget(self.t_tot)
        center = QVBoxLayout()
        center.setSpacing(10)
        center.addLayout(btns)
        center.addLayout(seekrow)

        self.vol = Slider(Qt.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setValue(60)
        self.vol.setFixedWidth(130)
        self.vol.setMinimumHeight(18)
        self.vol.setStyleSheet("background: transparent;")
        self.vol.valueChanged.connect(lambda v: self.audio.setVolume(v / 100))
        right = QHBoxLayout()
        right.addStretch()
        vic = QLabel("Hlasitost")
        vic.setStyleSheet("font-size:12px")
        right.addWidget(vic)
        right.addWidget(self.vol)
        rightw = QWidget()
        rightw.setLayout(right)
        rightw.setFixedWidth(170 if ANDROID else 240)

        bar = QHBoxLayout()
        bar.setContentsMargins(20, 14, 20, 14)
        bar.addWidget(leftw)
        bar.addLayout(center, 1)
        bar.addWidget(rightw)
        barw = QWidget()
        self.barw = barw
        barw.setObjectName("bar")
        barw.setAttribute(Qt.WA_StyledBackground, True)
        barw.setLayout(bar)
        barw.setGraphicsEffect(self.panel_shadow(barw))

        top = QHBoxLayout()
        top.setSpacing(GLASS["panel_gap"])
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(sidew)
        top.addWidget(mainw, 1)
        topw = QWidget()
        topw.setLayout(top)
        self.topw = topw

        pad = GLASS["page_pad"]
        root = QVBoxLayout()
        root.setSpacing(GLASS["panel_gap"])
        root.setContentsMargins(pad, pad, pad, pad)
        root.addWidget(topw, 1)
        root.addWidget(barw)
        c = QWidget()
        c.setLayout(root)
        self.setCentralWidget(c)

        # pozadi = rozostreny obal prave hrane skladby
        self.bg_pm = None
        self.bg_prev = None
        self.bg_mix = 1.0
        self.bg = QLabel(c)
        self.bg.setScaledContents(True)
        self.bg.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        if not ANDROID:  # rozmazani je na telefonu drahe
            blur = QGraphicsBlurEffect()
            blur.setBlurRadius(GLASS["glass_blur"])
            self.bg.setGraphicsEffect(blur)
        self.bg.lower()

        # plynuly prechod pri zmene obalu (krizove prolnuti stareho a noveho pozadi)
        self.fade = QVariantAnimation(self)
        self.fade.setDuration(GLASS["fade_ms"])
        self.fade.setStartValue(0.0)
        self.fade.setEndValue(1.0)
        self.fade.setEasingCurve(QEasingCurve.OutCubic)
        self.fade.valueChanged.connect(self.on_fade)

        # male animace po akcich: napis se prolnutim objevi a zase zmizi
        self.toast = QLabel(c)
        self.toast.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.toast.setAlignment(Qt.AlignCenter)
        self.toast.setStyleSheet(
            "background: rgba(12,10,20,170); color: white; border-radius: 20px;"
            "padding: 8px 20px; font-size: 20px; font-weight: 600;")
        self.toast_fx = QGraphicsOpacityEffect(self.toast)
        self.toast_fx.setOpacity(0.0)
        self.toast.setGraphicsEffect(self.toast_fx)
        self.toast.hide()
        self.toast_anim = QPropertyAnimation(self.toast_fx, b"opacity", self)
        self.toast_anim.setDuration(950)
        self.toast_anim.setKeyValueAt(0.0, 0.0)
        self.toast_anim.setKeyValueAt(0.15, 1.0)
        self.toast_anim.setKeyValueAt(0.70, 1.0)
        self.toast_anim.setKeyValueAt(1.0, 0.0)
        self.toast_anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toast_anim.finished.connect(self.toast.hide)

        # karaoke rezim: jen gradient, uprostred aktualni radek, dole nazev a casova osa
        self.focus = QWidget(c)
        self.focus.setStyleSheet("background: transparent;")
        fv = QVBoxLayout(self.focus)
        pad_x = 18 if ANDROID else 48
        fv.setContentsMargins(pad_x, 18, pad_x, 22)
        fv.setSpacing(14)
        ftop = QHBoxLayout()
        ftop.addStretch(1)
        self.b_mode = QPushButton("📊")
        self.b_mode.setStyleSheet(icon_btn_style(GLASS["text"], 40, 15))
        self.b_mode.setFixedSize(40, 40)
        self.b_mode.setToolTip("Vizualizér: sloupce podle hudby")
        self.b_mode.setCursor(Qt.PointingHandCursor)
        self.b_mode.clicked.connect(self.toggle_vis)
        ftop.addWidget(self.b_mode)
        ftop.addSpacing(8)
        b_set = QPushButton("⚙")
        b_set.setStyleSheet(icon_btn_style(GLASS["text"], 40, 15))
        b_set.setFixedSize(40, 40)
        b_set.setToolTip("Nastavení text režimu")
        b_set.setCursor(Qt.PointingHandCursor)
        b_set.clicked.connect(self.open_focus_settings)
        ftop.addWidget(b_set)
        ftop.addSpacing(8)
        b_close = QPushButton("✕")
        b_close.setStyleSheet(ICON_BTN % GLASS["text"])
        b_close.setFixedSize(40, 40)
        b_close.setCursor(Qt.PointingHandCursor)
        b_close.clicked.connect(self.toggle_focus)
        ftop.addWidget(b_close)
        fv.addLayout(ftop)
        fv.addStretch(1)
        self.f_line = QLabel("")
        self.f_raw = ""
        self.f_line.setWordWrap(True)
        self.f_line.setAlignment(Qt.AlignCenter)
        self.f_line.setStyleSheet("color:#ffffff;font-size:74px;font-weight:900;background:transparent")
        self.f_line.setMinimumHeight(10)
        self.f_fx = QGraphicsOpacityEffect(self.f_line)
        self.f_fx.setOpacity(1.0)
        self.f_line.setGraphicsEffect(self.f_fx)
        self.f_fade = QPropertyAnimation(self.f_fx, b"opacity", self)
        self.f_fade.setDuration(280)
        self.f_fade.setStartValue(0.0)
        self.f_fade.setEndValue(1.0)
        self.f_fade.setEasingCurve(QEasingCurve.OutCubic)
        fv.addWidget(self.f_line)
        self.f_note = QLabel("")
        self.f_note.setAlignment(Qt.AlignCenter)
        self.f_note.setStyleSheet("color:#a49fba;font-size:18px;font-weight:600;background:transparent")
        fv.addWidget(self.f_note)
        self.bars = Bars(self.focus)
        self.bars.setVisible(False)
        fv.addWidget(self.bars, 3)
        fv.addStretch(1)
        # ovladani v karaoke rezimu: opakovani, prehrat/pauza, zastavit
        self.f_shuf = QPushButton("⤮")
        self.f_shuf.setFixedSize(44, 44)
        self.f_shuf.setToolTip("Zamíchat playlist")
        self.f_shuf.setStyleSheet(icon_btn_style(GLASS["text"], 44, 20))
        self.f_shuf.clicked.connect(self.toggle_shuffle)
        self.f_play = QPushButton("▶")
        self.f_play.setFixedSize(60, 60)
        self.f_play.setToolTip("Přehrát / pauza")
        self.f_play.setStyleSheet(icon_btn_style(GLASS["text"], 60))
        self.f_play.clicked.connect(self.toggle)
        self.f_stop = QPushButton("⏹")
        self.f_stop.setFixedSize(44, 44)
        self.f_stop.setToolTip("Zastavit přehrávání")
        self.f_stop.setStyleSheet(icon_btn_style(GLASS["text"], 44))
        self.f_stop.clicked.connect(self.stop)
        fctl = QHBoxLayout()
        fctl.setSpacing(22)
        self.f_loop = QPushButton("∞")
        self.f_loop.setFixedSize(44, 44)
        self.f_loop.setToolTip("Opakovat skladbu pořád dokola")
        self.f_loop.setStyleSheet(icon_btn_style(GLASS["text"], 44, 24))
        self.f_loop.clicked.connect(self.toggle_loop)
        fctl.addStretch(1)
        for b in (self.f_shuf, self.f_loop, self.f_play, self.f_stop):
            b.setCursor(Qt.PointingHandCursor)
            fctl.addWidget(b)
        fctl.addStretch(1)
        fv.addLayout(fctl)
        fv.addSpacing(26)
        self.f_title = QLabel("—")
        self.f_title.setStyleSheet("color:#ffffff;font-size:18px;font-weight:800;background:transparent")
        self.f_artist = QLabel("")
        self.f_artist.setStyleSheet("color:#a49fba;font-size:13px;background:transparent")
        self.f_cur = QLabel("0:00")
        self.f_tot = QLabel("0:00")
        for lb in (self.f_cur, self.f_tot):
            lb.setStyleSheet("color:#a49fba;font-size:12px;background:transparent")
        self.f_seek = Slider(Qt.Horizontal)
        self.f_seek.setRange(0, 1)
        self.f_seek.setMinimumHeight(16)
        self.f_seek.setStyleSheet("background: transparent;")
        self.f_seek.sliderMoved.connect(self.f_seek_to)
        fseek = QHBoxLayout()
        fseek.addWidget(self.f_cur)
        fseek.addWidget(self.f_seek, 1)
        fseek.addWidget(self.f_tot)
        fv.addWidget(self.f_title)
        fv.addWidget(self.f_artist)
        fv.addLayout(fseek)
        # nahled dalsi skladby: obal + nazev + interpret
        self.f_next_box = QWidget()
        self.f_next_box.setStyleSheet("background:transparent;")
        nrow = QHBoxLayout(self.f_next_box)
        nrow.setContentsMargins(0, 0, 0, 0)
        nrow.setSpacing(14)
        self.f_next_cover = QLabel()
        self.f_next_cover.setFixedSize(76, 76)
        self.f_next_cover.setStyleSheet(
            "background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.10);border-radius:10px")
        ncol = QVBoxLayout()
        ncol.setSpacing(3)
        ncol.addStretch()
        self.f_next_kind = QLabel("DÁLE")
        self.f_next_kind.setStyleSheet(
            "color:rgba(255,255,255,0.55);font-size:11px;font-weight:bold;letter-spacing:1.6px;background:transparent")
        self.f_next_title = QLabel("")
        self.f_next_title.setStyleSheet("color:#ffffff;font-size:21px;font-weight:800;background:transparent")
        self.f_next_artist = QLabel("")
        self.f_next_artist.setStyleSheet("color:#a49fba;font-size:14px;background:transparent")
        ncol.addWidget(self.f_next_kind)
        ncol.addWidget(self.f_next_title)
        ncol.addWidget(self.f_next_artist)
        ncol.addStretch()
        nrow.addWidget(self.f_next_cover, 0, Qt.AlignVCenter)
        nrow.addLayout(ncol, 1)
        fv.addWidget(self.f_next_box)
        self.focus.hide()

        self.setStyleSheet(QSS)

        # zmensene okno: vsechno se zmensi umerne podle velikosti okna
        if not ANDROID:
            self.setMinimumSize(700, 450)
            self._collect_scale()
            self._scale_timer = QTimer(self)
            self._scale_timer.setSingleShot(True)
            self._scale_timer.setInterval(40)
            self._scale_timer.timeout.connect(self._resize_scale)

        # animovany ekvalizer u prave hrajici skladby
        self.eq_phase = 0
        self.eq_timer = QTimer(self)
        self.eq_timer.setInterval(140)
        self.eq_timer.timeout.connect(self.tick_eq)
        self.eq_timer.start()

        # kdyz Android neposila zvukove buffery, sloupce se hybou aspon dekorativne
        self.vis_timer = QTimer(self)
        self.vis_timer.setInterval(60)
        self.vis_timer.timeout.connect(self.poke_bars)
        self.vis_timer.start()

        self.rebuild_side(["lib"], True)
        try:
            if not QMediaDevices.audioOutputs():
                self.status.setText("Systém nenahlásil žádné výstupní audio zařízení")
        except Exception:
            pass

        # micro:bit: texty z index.py -> akce prehravace (bez zavorek za nazvem!)
        self.command_map = {
            "Pause": self.toggle,
            "Previous": self.prev,
            "Next": self.next,
            "Shuffle": self.toggle_shuffle,
            "Volume_down": lambda: self.nudge_volume(-5),
            "Volume_up": lambda: self.nudge_volume(5),
        }
        self.microbit = None
        port = microbit_port()
        if port:
            self.microbit = MicrobitWorker(port)
            self.microbit.event_received.connect(self.on_microbit_command)
            self.microbit.failed.connect(self.on_microbit_failed)
            self.microbit.start()

    def on_microbit_command(self, command):
        """Spusti akci podle textu z micro:bitu."""
        if command == "Pause":
            # tlacitka drzena soucasne posilaji Pause opakovane
            now = time.time()
            if getattr(self, "mb_pause_t", 0) and now - self.mb_pause_t < 0.5:
                return
            self.mb_pause_t = now
        self.mb_err = False
        action = self.command_map.get(command)
        if action:
            self.status.setText(f"micro:bit: {command}")
            action()
        else:
            print(f"Unknown command from micro:bit: {command}")

    def on_microbit_failed(self, msg):
        """Port nejde otevrit (chybi opravneni nebo kabel)."""
        if not getattr(self, "mb_err", False):
            self.mb_err = True
            self.status.setText("micro:bit: port nelze otevřít (chybí oprávnění)")
            print("micro:bit port error:", msg)

    def flash(self, text):
        """Kratka animace po akci: napis se prolnutim objevi a zmizi."""
        self.toast.setText(text)
        self.toast.adjustSize()
        c = self.centralWidget()
        self.toast.move(max(0, (c.width() - self.toast.width()) // 2),
                        int(c.height() * 0.70))
        self.toast.show()
        self.toast.raise_()
        self.toast_anim.stop()
        self.toast_anim.start()

    def nudge_volume(self, delta):
        """Zmena hlasitosti o krok + animace s cislem."""
        v = max(0, min(100, self.vol.value() + delta))
        self.vol.setValue(v)
        self.flash(f"Hlasitost {v} %")

    def closeEvent(self, e):
        if self.microbit:
            self.microbit.stop()
            self.microbit.wait(800)
        super().closeEvent(e)

    @staticmethod
    def panel_shadow(w, blur=32, dy=8, color=None):
        """Mekky stin (Qt neumi box-shadow v QSS)."""
        eff = QGraphicsDropShadowEffect(w)
        eff.setBlurRadius(blur)
        eff.setOffset(0, dy)
        eff.setColor(color or QColor(0, 0, 0, 90))
        return eff

    def _collect_scale(self):
        """Zapise puvodni velikosti a styly, aby se daly zmensit pri zmensenem okne."""
        skip = {self.b_loop, self.f_shuf, self.f_loop, self.b_shuffleall,
                self.b_vis, self.b_focus, self.f_line}
        self._style_w, self._geom_w, self._lays = [], [], []
        ws = [self.centralWidget()] + self.findChildren(QWidget)
        for w in ws:
            css = w.styleSheet()
            if not css:
                continue
            if w in skip:
                self._dyn_css[w] = css
            else:
                self._style_w.append((w, css))
        for w in ws:
            if w.isWindow():
                continue
            rec = {}
            if w.minimumWidth() == w.maximumWidth() and w.minimumWidth() > 0:
                rec["w"] = w.minimumWidth()
            if w.minimumHeight() == w.maximumHeight() and w.minimumHeight() > 0:
                rec["h"] = w.minimumHeight()
            if rec:
                self._geom_w.append((w, rec))
        own = self.layout()
        for lay in self.findChildren(QLayout):
            if lay is own:
                continue
            m = lay.contentsMargins()
            self._lays.append((lay, (m.left(), m.top(), m.right(), m.bottom()), lay.spacing()))

    def _style(self, w, css):
        """Nastavi styl widgetu a zapamatuje si ho pro skalovani."""
        self._dyn_css[w] = css
        w.setStyleSheet(scaled_css(css, self._sc))

    def _apply_scale(self, s):
        if abs(s - self._sc) < 0.004:
            return
        self._sc = s
        self.setStyleSheet(scaled_css(QSS, s))
        for w, css in self._style_w:
            w.setStyleSheet(scaled_css(css, s))
        for w, css in self._dyn_css.items():
            w.setStyleSheet(scaled_css(css, s))
        for w, rec in self._geom_w:
            if "w" in rec:
                w.setFixedWidth(max(1, round(rec["w"] * s)))
            if "h" in rec:
                w.setFixedHeight(max(1, round(rec["h"] * s)))
        for lay, m, sp in self._lays:
            lay.setContentsMargins(*(max(0, round(v * s)) for v in m))
            if sp and sp > 0:
                lay.setSpacing(max(1, round(sp * s)))
        px = max(24, round(44 * s))
        self.table.setIconSize(QSize(px, px))
        self.table.verticalHeader().setDefaultSectionSize(max(34, round(70 * s)))
        self.rowdelegate.scale = s
        self.bars.setMinimumHeight(max(110, round(220 * s)))

    def _resize_scale(self):
        if ANDROID:
            return
        s = max(0.5, min(1.0, self.width() / 1200.0, self.height() / 760.0))
        self._apply_scale(s)
        self.draw_head_bg()
        self.f_fit()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        c = self.centralWidget()
        if c and hasattr(self, "bg"):
            self.bg.setGeometry(c.rect())
            self.draw_bg()
            self.draw_head_bg()
            self.focus.setGeometry(c.rect())
            if hasattr(self, "f_line"):
                self.f_fit()
        if getattr(self, "_scale_timer", None) is not None:
            self._scale_timer.start()

    def draw_bg(self):
        w, h = self.bg.width(), self.bg.height()
        if w < 8 or h < 8:
            return
        pw, ph = max(1, w // 2), max(1, h // 2)
        out = QPixmap(pw, ph)
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        # pozadi je vzdy gradient, i kdyz hraje hudba (obal se ukazuje jen v hlavicce)
        bright = max(0.15, min(1.0, GLASS["bg_brightness"]))
        c1, c2, c3 = GRADIENTS.get(FOCUS["bg"], GRADIENTS["Fialová noc"])
        g = QLinearGradient(0, 0, pw, ph)
        g.setColorAt(0, QColor(*c1))
        g.setColorAt(0.5, QColor(*c2))
        g.setColorAt(1, QColor(*c3))
        p.fillRect(0, 0, pw, ph, g)
        # tmavy prekryv drzi texty citelne, jeho silu ridi GLASS["bg_brightness"]
        scrim = int((1.0 - bright) * 150)
        if scrim:
            p.fillRect(0, 0, pw, ph, QColor(10, 8, 16, scrim))
        p.end()
        self.bg.setPixmap(out)

    def on_fade(self, v):
        self.bg_mix = float(v)
        self.draw_bg()

    def set_bg_cover(self, pm):
        same = (pm is None and self.bg_pm is None) or (
            pm is not None and self.bg_pm is not None and pm.cacheKey() == self.bg_pm.cacheKey())
        if same:
            return
        self.bg_prev = self.bg_pm
        self.bg_pm = pm
        self.bg_mix = 0.0
        self.fade.stop()
        self.fade.start()
        self.draw_head_bg()

    def eventFilter(self, obj, ev):
        if hasattr(self, "rowdelegate") and obj is self.table.viewport():
            if ev.type() == QEvent.MouseMove:
                r = self.table.rowAt(int(ev.position().y()))
                if r != self.rowdelegate.hover:
                    self.rowdelegate.hover = r
                    self.table.viewport().update()
            elif ev.type() == QEvent.Leave:
                self.rowdelegate.hover = -1
                self.table.viewport().update()
        return super().eventFilter(obj, ev)

    def mark_playing(self):
        row = self.row_of(self.key) if self.key else -1
        self.cur = row
        if hasattr(self, "rowdelegate"):
            self.rowdelegate.playing = row
            self.table.viewport().update()
            self.update_eq_icons()

    def update_eq_icons(self):
        row = self.row_of(self.key) if self.key else -1
        for i, t in enumerate(self.tracks):
            it = self.table.item(i, 0)
            if it is None:
                continue
            if i == row:
                it.setIcon(QIcon(eq_icon(self.eq_phase)))
                continue
            pm = self.thumbs.get(t["id"])
            if pm:
                it.setIcon(QIcon(pm))

    def tick_eq(self):
        row = self.row_of(self.key) if self.key else -1
        if row < 0 or self.player.playbackState() != QMediaPlayer.PlayingState:
            return
        self.eq_phase = (self.eq_phase + 1) % 10
        it = self.table.item(row, 0)
        if it is not None:
            it.setIcon(QIcon(eq_icon(self.eq_phase)))

    def draw_head_bg(self):
        head, lab = getattr(self, "head", None), getattr(self, "h_bg", None)
        if head is None or lab is None:
            return
        lab.setGeometry(head.rect())
        w, h = head.width(), head.height()
        pm = self.bg_pm
        if w < 8 or h < 8 or pm is None or pm.isNull():
            lab.clear()
            return
        # mene rozmazany nahled: zmenseni a zpetne zvetseni
        small = pm.scaled(max(24, w // 8), max(24, h // 8),
                          Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        sc = small.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        out = QPixmap(w, h)
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        rr = GL_R * getattr(self, "_sc", 1.0)
        path.addRoundedRect(QRectF(0, 0, w, h), rr, rr)
        p.setClipPath(path)
        p.drawPixmap((w - sc.width()) // 2, (h - sc.height()) // 2, sc)
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0.0, QColor(18, 20, 26, 40))
        g.setColorAt(0.55, QColor(18, 20, 26, 155))
        g.setColorAt(1.0, QColor(18, 20, 26, 238))
        p.fillPath(path, g)
        p.end()
        lab.setPixmap(out)

    def load_lib(self):
        try:
            data = json.loads(INDEX.read_text(encoding="utf8"))
        except Exception:
            return [], {}
        songs, pls = (data, {}) if isinstance(data, list) else (data.get("songs", []), data.get("playlists", {}))
        if ANDROID:
            # knihovna z PC ma cesty z PC; na telefonu plati jmena souboru
            def fix(e):
                f = Path(e.get("file") or "").name
                c = e.get("cover") or ""
                out = {**e, "file": str(ROOT / f) if f else ""}
                if c and not c.startswith("http"):
                    out["cover"] = str(COV / Path(c).name)
                return out
            songs = [fix(e) for e in songs]
        songs = [e for e in songs if Path(e["file"]).exists()]
        ids = {e["id"] for e in songs}
        return songs, {n: [i for i in l if i in ids] for n, l in pls.items()}

    def save_lib(self):
        INDEX.write_text(json.dumps({"songs": self.lib, "playlists": self.pls}, ensure_ascii=False, indent=1),
                         encoding="utf8")

    def run(self, tag, fn, *args):
        self.pool.start(Job(self.bus, tag, fn, *args))

    def find_lib(self, tid):
        return next((e for e in self.lib if e["id"] == tid), None)

    def decorate(self, t):
        e = self.find_lib(t["id"])
        return {**t, "file": e["file"]} if e and Path(e["file"]).exists() else t

    def stav(self, t):
        if t["file"]:
            return "✓ Knihovna"
        if t["id"] in self.dl:
            return f"Stahuji {self.prog.get(t['id'], 0):.0f} %"
        return ""

    def row_of(self, key):
        return next((i for i, t in enumerate(self.tracks) if t["id"] == key), -1)

    def thumb_for(self, t):
        pm = self.thumbs.get(t["id"])
        if pm:
            return pm
        c = t["cover"]
        if not c:
            return None
        if not c.startswith("http"):
            if Path(c).exists():
                raw = QPixmap(c)
                if not raw.isNull():
                    self.thumbs[t["id"]] = square(raw, 44)
                    return self.thumbs[t["id"]]
            return None
        if t["id"] not in self.treq:
            self.treq.add(t["id"])
            self.tpool.start(Job(self.bus, ("thumb", t["id"]), read_cover, c))
        return None

    def refresh(self):
        self.table.setRowCount(len(self.tracks))
        for i, t in enumerate(self.tracks):
            it = QTableWidgetItem(t["title"])
            pm = self.thumb_for(t)
            if pm:
                it.setIcon(QIcon(pm))
            self.table.setItem(i, 0, it)
            st = self.stav(t)
            for j, v in enumerate((t["artist"], "✔" if st.startswith("✓") else st,
                                   fmt(t["dur"] * 1000) if t["dur"] else "—"), 1):
                cell = QTableWidgetItem(v)
                if j == 2 and v == "✔":
                    cell.setForeground(QColor(GLASS["accent"]))
                if j == 3:
                    cell.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(i, j, cell)
        self.cur = self.row_of(self.key)
        if self.cur >= 0:
            self.table.selectRow(self.cur)
        self.mark_playing()

    def reload_view(self):
        if self.mode == "lib":
            self.tracks = self.lib
        elif self.mode == "pl":
            self.tracks = [e for e in (self.find_lib(i) for i in self.pls.get(self.cur_pl, [])) if e]
        self.refresh()

    def rebuild_side(self, select, trigger=False):
        self.side.blockSignals(True)
        self.side.clear()

        def add(text, data):
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, data)
            self.side.addItem(it)

        def head(text):
            it = QListWidgetItem(text)
            it.setFlags(Qt.NoItemFlags)
            it.setForeground(QColor("#6a6a6a"))
            self.side.addItem(it)

        add("📚  Knihovna", ["lib"])
        add("🎧  Objevovat", ["discover"])
        head("PLAYLISTY")
        for n in self.pls:
            add(f"♫  {n}", ["pl", n])
        add("＋  Nový playlist", ["new"])
        row = -1
        for i in range(self.side.count()):
            if self.side.item(i).data(Qt.UserRole) == select:
                row = i
        self.side.setCurrentRow(row)
        self.side.blockSignals(False)
        if trigger and row >= 0:
            self.on_section(row)

    def on_section(self, row):
        if row < 0:
            return
        d = self.side.item(row).data(Qt.UserRole)
        if not d:
            return
        if d[0] == "lib":
            self.view = d
            self.show_library()
        elif d[0] == "discover":
            self.view = d
            self.show_discover()
        if ANDROID:
            self.sidew.hide()
        elif d[0] == "pl":
            self.view = d
            self.show_playlist(d[1])
        elif d[0] == "new":
            name = self.new_playlist()
            if name:
                self.rebuild_side(["pl", name], True)
            else:
                self.rebuild_side(self.view)

    def new_playlist(self):
        name, ok = QInputDialog.getText(self, "Nový playlist", "Název:")
        name = name.strip()
        if not ok or not name:
            return None
        self.pls.setdefault(name, [])
        self.save_lib()
        return name

    def on_side_menu(self, pos):
        it = self.side.itemAt(pos)
        d = it.data(Qt.UserRole) if it else None
        if not d or d[0] != "pl":
            return
        old = d[1]
        m = QMenu(self)
        a_ren = m.addAction("Přejmenovat")
        a_del = m.addAction("Smazat playlist")
        act = m.exec(self.side.viewport().mapToGlobal(pos))
        if act == a_ren:
            new, ok = QInputDialog.getText(self, "Přejmenovat", "Název:", text=old)
            new = new.strip()
            if ok and new and new != old and new not in self.pls:
                self.pls = {(new if k == old else k): v for k, v in self.pls.items()}
                self.save_lib()
                if self.view == ["pl", old]:
                    self.view = ["pl", new]
                    self.cur_pl = new
                    self.h_title.setText(new)
                self.rebuild_side(self.view)
        elif act == a_del:
            q = QMessageBox.question(self, "Smazat playlist", f"Smazat playlist „{old}“? Skladby zůstanou v knihovně.")
            if q == QMessageBox.Yes:
                del self.pls[old]
                self.save_lib()
                if self.view == ["pl", old]:
                    self.view = ["lib"]
                    self.rebuild_side(self.view, True)
                else:
                    self.rebuild_side(self.view)

    def show_library(self):
        self.mode = "lib"
        self.disc = False
        self.req += 1
        self.hist = []
        self.h_kind.setText("KNIHOVNA")
        self.h_title.setText("Knihovna")
        self.reload_view()
        self.status.setText(f"{len(self.lib)} skladeb" if self.lib
                            else "Knihovna je prázdná. Najdi skladbu a dvojklikem ji stáhni.")

    def show_playlist(self, name):
        self.mode, self.cur_pl = "pl", name
        self.disc = False
        self.req += 1
        self.hist = []
        self.h_kind.setText("PLAYLIST")
        self.h_title.setText(name)
        self.reload_view()
        self.status.setText(f"Playlist · {len(self.tracks)} skladeb" if self.tracks
                            else "Playlist je prázdný. Pravým tlačítkem na skladbu → Přidat do playlistu.")

    def show_discover(self):
        """Karta Objevovat: skladby podobne tem, ktere uzivatel posloucha."""
        self.mode, self.disc = "yt", True
        self.req += 1
        self.hist = []
        self.h_kind.setText("OBJEVOVAT")
        seeds = self.discover_seeds()
        if not seeds:
            self.h_title.setText("Objevovat")
            self.tracks = []
            self.refresh()
            self.status.setText("Knihovna je prázdná. Přidej pár skladeb a pak ti ukážu podobné.")
            return
        self.h_title.setText("Podobné tvému poslechu")
        self.tracks = []
        self.refresh()
        self.status.setText("Hledám skladby podobné: " + ", ".join(seeds) + "…")
        qs = []
        for a in seeds:
            qs += [f"{a} songs", f"{a} mix"]
        if len(seeds) == 1:
            qs.append(f"songs like {seeds[0]}")
        self.run(("search", self.req), f_search, qs)

    def load_plays(self):
        """Kolikrat se ktera skladba hrala."""
        try:
            data = json.loads(PLAYS.read_text(encoding="utf8"))
        except Exception:
            return {}
        if not isinstance(data, dict):
            return {}
        return {str(k): int(v) for k, v in data.items() if isinstance(v, (int, float))}

    def save_plays(self):
        try:
            PLAYS.write_text(json.dumps(self.plays, ensure_ascii=False, indent=1), encoding="utf8")
        except OSError:
            pass

    def note_play(self, tid):
        self.plays[tid] = self.plays.get(tid, 0) + 1
        self.save_plays()

    def discover_seeds(self):
        """Nejposlouchanější interpreti. Když ještě nic nehrálo, vezme interprety z knihovny."""
        heard = {}
        for tid, n in self.plays.items():
            e = self.find_lib(tid)
            if e and e.get("artist"):
                heard[e["artist"]] = heard.get(e["artist"], 0) + n
        if not heard:
            for e in self.lib:
                if e.get("artist"):
                    heard[e["artist"]] = heard.get(e["artist"], 0) + 1
        return [a for a, _ in sorted(heard.items(), key=lambda kv: -kv[1])[:3]]

    def do_search(self):
        q = self.search.text().strip()
        if q:
            self.disc = False
            self.view = ["search"]
            self.side.clearSelection()
            self.side.setCurrentRow(-1)
            qs = [q] if q.startswith("http") else [q, f"{q} official audio", f"{q} lyrics", f"{q} official music video"]
            self.run_search(qs, f"Hledání: {q}")

    def run_search(self, qs, title):
        self.mode = "yt"
        self.req += 1
        self.hist = []
        self.tracks = []
        self.h_kind.setText("YOUTUBE")
        self.h_title.setText(title)
        self.refresh()
        self.status.setText("Hledám na YouTube…")
        self.run(("search", self.req), f_search, qs)

    def start_dl(self, t):
        if t["id"] in self.dl:
            return
        self.dl.add(t["id"])
        self.prog[t["id"]] = 0
        self.run(("dl", t["id"]), download, t, lambda p, k=t["id"]: self.bus.progress.emit(k, p))
        self.set_stav(t["id"])

    def set_stav(self, key):
        row = self.row_of(key)
        if row >= 0 and self.table.item(row, 2):
            self.table.item(row, 2).setText(self.stav(self.tracks[row]))

    def on_progress(self, key, pct):
        self.prog[key] = pct
        self.set_stav(key)
        if key == self.key:
            self.status.setText(f"Stahuji: {pct:.0f} %")

    def on_result(self, tag, data):
        if tag[0] == "search":
            if tag[1] == self.req:
                tracks = [self.decorate(t) for t in data]
                if self.disc:
                    # co uz v knihovne je, nepatri mezi objevy
                    have = {e["id"] for e in self.lib}
                    tracks = [t for t in tracks if t["id"] not in have]
                self.tracks = tracks
                self.refresh()
                if self.disc:
                    self.status.setText(f"{len(self.tracks)} podobných skladeb · dvojklik = stáhnout a přehrát")
                else:
                    self.status.setText(f"{len(self.tracks)} výsledků · dvojklik = stáhnout a přehrát")
        elif tag[0] == "dl":
            self.finish_dl(data)
        elif tag[0] == "cover":
            if tag[1] == self.key:
                pm = QPixmap()
                if pm.loadFromData(data):
                    self.cover.setPixmap(square(pm, 56, 8))
                    self.h_cover.setPixmap(square(pm, 132, 12))
                    self.set_bg_cover(pm)
        elif tag[0] == "lyrics":
            self.lyr_cache[tag[1]] = data
            if tag[1] == self.lyr_key:
                self.lyr_show(data)
        elif tag[0] == "fcover":
            pm = QPixmap()
            if pm.loadFromData(data):
                self.f_covers[tag[1]] = square(pm, 76)
                if tag[1] == self.f_next_id:
                    self.f_next_cover.setPixmap(self.f_covers[tag[1]])
        elif tag[0] == "thumb":
            pm = QPixmap()
            if pm.loadFromData(data):
                self.thumbs[tag[1]] = square(pm, 44)
                row = self.row_of(tag[1])
                if row >= 0 and self.table.item(row, 0) and row != self.row_of(self.key):
                    self.table.item(row, 0).setIcon(QIcon(self.thumbs[tag[1]]))

    def on_error(self, tag, msg):
        if tag[0] == "search" and tag[1] == self.req:
            self.status.setText(f"Chyba hledání: {msg}")
        elif tag[0] == "dl":
            self.dl.discard(tag[1])
            self.prog.pop(tag[1], None)
            self.want.pop(tag[1], None)
            self.set_stav(tag[1])
            self.status.setText(f"Stažení selhalo: {msg}")
        elif tag[0] == "lyrics" and tag[1] == self.lyr_key:
            self.lyr_status.setText(f"Text se nepodařilo načíst: {msg}")

    def finish_dl(self, e):
        key = e["id"]
        self.dl.discard(key)
        self.prog.pop(key, None)
        self.lib[:] = [e] + [x for x in self.lib if x["id"] != key]
        for n in self.want.pop(key, ()):
            if n in self.pls and key not in self.pls[n]:
                self.pls[n].append(key)
        self.save_lib()
        if self.mode == "yt":
            for t in self.tracks:
                if t["id"] == key:
                    t["file"] = e["file"]
        self.reload_view()
        self.status.setText(f"Staženo: {e['title']}")
        if self.key == key:
            self.player.setSource(QUrl.fromLocalFile(e["file"]))
            self.player.play()

    def play(self, i):
        if not 0 <= i < len(self.tracks):
            return
        t = self.tracks[i]
        self.cur, self.key = i, t["id"]
        self.note_play(t["id"])
        if not self.hist or self.hist[-1] != t["id"]:
            self.hist.append(t["id"])
        self.player.stop()
        self.title.setText(t["title"])
        self.artist.setText(t["artist"])
        self.f_title.setText(t["title"])
        self.f_artist.setText(t["artist"])
        self.f_next_update()
        self.table.selectRow(i)
        self.mark_playing()
        self.load_lyrics(t)
        self.cover.clear()
        self.cover.setText("♪")
        self.h_cover.clear()
        self.h_cover.setText("♪")
        self.set_bg_cover(None)
        if t["cover"]:
            self.run(("cover", self.key), read_cover, t["cover"])
        if t["file"] and Path(t["file"]).exists():
            self.player.setSource(QUrl.fromLocalFile(t["file"]))
            self.player.play()
        else:
            self.status.setText(f"Stahuji: {t['title']}…")
            self.start_dl(t)

    def f_next_update(self):
        """Ukaze obal a nazev skladby, ktera prijde po teto."""
        if self.key is None or self.cur is None or not self.tracks:
            self.f_next_id = None
            self.f_next_title.setText("")
            self.f_next_artist.setText("")
            self.f_next_cover.clear()
            return
        if self.shuffle:
            self.f_next_id = None
            self.f_next_title.setText("Náhodná skladba")
            self.f_next_artist.setText("zamíchaný playlist")
            self.f_next_cover.clear()
            return
        n = self.tracks[(self.cur + 1) % len(self.tracks)] if len(self.tracks) > 1 else None
        if n is None:
            self.f_next_id = None
            self.f_next_title.setText("Konec seznamu")
            self.f_next_artist.setText("")
            self.f_next_cover.clear()
            return
        self.f_next_id = n["id"]
        self.f_next_title.setText(n["title"])
        self.f_next_artist.setText(n["artist"])
        self.f_next_cover_load(n)

    def f_next_cover_load(self, t):
        self.f_next_cover.clear()
        pm = self.f_covers.get(t["id"])
        if pm is not None:
            self.f_next_cover.setPixmap(pm)
            return
        c = t.get("cover") or ""
        if c.startswith("http"):
            self.run(("fcover", t["id"]), read_cover, c)
        elif c and Path(c).exists():
            raw = QPixmap(c)
            if not raw.isNull():
                self.f_covers[t["id"]] = square(raw, 76)
                self.f_next_cover.setPixmap(self.f_covers[t["id"]])

    def f_animate(self):
        """Novy radek textu se objevi plynulym prolnutim."""
        if not self.focus.isVisible():
            self.f_fx.setOpacity(1.0)
            return
        self.f_fade.stop()
        self.f_fade.start()

    def f_sync_ui(self):
        playing = self.player.playbackState() == QMediaPlayer.PlayingState
        self.f_play.setText("⏸" if playing else "▶")
        self._style(self.f_shuf, icon_btn_style(GLASS["accent"] if self.shuffle else GLASS["text"], 44, 20))
        self._style(self.b_loop,
                    icon_btn_style(GLASS["accent"] if self.loop else GLASS["text"], 40, 19))
        self._style(self.f_loop, icon_btn_style(GLASS["accent"] if self.loop else GLASS["text"], 44, 24))

    @staticmethod
    def _split_two(txt, fm, avail_w):
        """Rozdeli radek na dva vyvazene radky."""
        words = txt.split()
        if len(words) < 2:
            return " ".join(words)
        mid = len(words) / 2
        best = None
        for i in sorted(range(1, len(words)), key=lambda k: abs(k - mid)):
            if best is None:
                best = i
            a, b = " ".join(words[:i]), " ".join(words[i:])
            if fm.horizontalAdvance(a) <= avail_w and fm.horizontalAdvance(b) <= avail_w:
                return f"{a}\n{b}"
        return " ".join(words[:best]) + "\n" + " ".join(words[best:])

    def f_fit(self):
        """Text skoro pres celou obrazovku podle zvoleneho stylu."""
        w = self.focus.width() or self.width()
        h = self.focus.height() or self.height()
        if w < 200 or h < 200:
            return
        mode = FOCUS.get("style", TEXT_STYLES[0])
        self.f_line.setWordWrap(mode == "Více řádků")
        txt = (self.f_raw or self.f_line.text()).strip().replace("\n", " ")
        if not txt:
            self.f_line.setText("")
            return
        avail_w = max(200, w - 100)
        avail_h = max(120, int(h * 0.52))
        size = max(40, min(150, int(w * 0.105)))
        size = max(24, int(size * int(FOCUS["size"]) / 100))
        fam = FOCUS["font"] or self.f_line.font().family()
        try:
            weight = QFont.Weight(int(FOCUS["weight"]))
        except (ValueError, TypeError):
            weight = QFont.Black
        italic = bool(FOCUS["italic"])
        shown = txt
        while size > 24:
            f = QFont(fam)
            f.setPixelSize(size)
            f.setWeight(weight)
            f.setItalic(italic)
            fm = QFontMetrics(f)
            if mode == "Jeden řádek":
                shown = txt
                fits = fm.horizontalAdvance(shown) <= avail_w and fm.lineSpacing() <= avail_h
            elif mode == "Dva řádky":
                shown = self._split_two(txt, fm, avail_w)
                rows = shown.split("\n")
                fits = (fm.lineSpacing() * len(rows) <= avail_h and
                        all(fm.horizontalAdvance(r) <= avail_w for r in rows))
            else:
                shown = txt
                r = fm.boundingRect(QRect(0, 0, avail_w, 10000),
                                    Qt.TextWordWrap | Qt.AlignCenter, shown)
                fits = r.height() <= avail_h
            if fits:
                break
            size -= 4
        fam_css = f"font-family:'{FOCUS['font']}';" if FOCUS["font"] else ""
        ital = "font-style:italic;" if italic else ""
        self.f_line.setStyleSheet(
            f"color:{FOCUS['color']};font-size:{size}px;font-weight:{int(FOCUS['weight'])};"
            f"{fam_css}{ital}background:transparent")
        if self.f_line.text() != shown:
            self.f_line.setText(shown)

    def f_apply(self):
        """Promitne nastaveni textoveho rezimu hned do obrazovky."""
        self.f_fit()
        self.f_line.update()
        self.draw_bg()

    def open_focus_settings(self):
        old = dict(FOCUS)
        dlg = FocusSettings(self)
        if dlg.exec():
            save_focus()
        else:
            FOCUS.clear()
            FOCUS.update(old)
            self.f_apply()

    def toggle_shuffle(self):
        self.set_shuffle(not self.shuffle)

    def on_dur(self, d):
        self.seek.setRange(0, d)
        self.f_seek.setRange(0, d)
        self.t_tot.setText(fmt(d))
        self.f_tot.setText(fmt(d))

    def f_seek_to(self, v):
        self.player.setPosition(v)
        self.f_cur.setText(fmt(v))
        self.lyr_active = -1
        self.lyr_sync(v)

    def toggle_loop(self):
        self.loop = not self.loop
        self.f_sync_ui()

    def stop(self):
        self.player.stop()
        self.seek.setValue(0)
        self.f_seek.setValue(0)
        self.f_cur.setText("0:00")
        self.lyr_active = -1
        self.lyr_sync(0)

    def set_shuffle(self, on):
        self.shuffle = on
        self.f_next_update()
        self.f_sync_ui()
        self.flash("Náhodně" if on else "Po sobě")
        self._style(self.b_shuffleall,
                    f"border:1px solid {GLASS['accent']};color:{GLASS['accent']}" if on else "")

    def play_all(self, shuffle):
        if not self.tracks:
            return
        self.set_shuffle(shuffle)
        self.hist = []
        self.play(random.randrange(len(self.tracks)) if shuffle else 0)

    def add_to_playlist(self, name, t):
        e = self.find_lib(t["id"])
        if e and Path(e["file"]).exists():
            if t["id"] not in self.pls[name]:
                self.pls[name].append(t["id"])
                self.save_lib()
            if self.mode == "pl" and self.cur_pl == name:
                self.reload_view()
            self.status.setText(f"Přidáno do playlistu {name}")
        else:
            self.want.setdefault(t["id"], set()).add(name)
            self.status.setText(f"Stahuji a přidám do playlistu {name}…")
            self.start_dl(t)

    def move(self, tid, d):
        ids = self.pls[self.cur_pl]
        i = ids.index(tid)
        j = i + d
        if 0 <= j < len(ids):
            ids[i], ids[j] = ids[j], ids[i]
            self.save_lib()
            self.reload_view()
            self.table.selectRow(self.row_of(tid))

    def on_menu(self, pos):
        row = self.table.rowAt(pos.y())
        if row < 0:
            return
        t = self.tracks[row]
        m = QMenu(self)
        a_play = m.addAction("Přehrát")
        a_dl = m.addAction("Stáhnout do knihovny") if not t["file"] else None
        sub = m.addMenu("Přidat do playlistu")
        pl_acts = {sub.addAction(n): n for n in self.pls}
        a_new = sub.addAction("＋ Nový playlist…")
        a_rem = a_up = a_down = None
        if self.mode == "pl":
            m.addSeparator()
            a_rem = m.addAction("Odebrat z playlistu")
            a_up = m.addAction("Posunout nahoru")
            a_down = m.addAction("Posunout dolů")
        a_del = m.addAction("Smazat z knihovny") if t["file"] else None
        act = m.exec(self.table.viewport().mapToGlobal(pos))
        if act is None:
            return
        if act == a_play:
            self.play(row)
        elif act == a_dl:
            self.start_dl(t)
        elif act in pl_acts:
            self.add_to_playlist(pl_acts[act], t)
        elif act == a_new:
            name = self.new_playlist()
            if name:
                self.rebuild_side(self.view)
                self.add_to_playlist(name, t)
        elif act == a_rem:
            self.pls[self.cur_pl].remove(t["id"])
            self.save_lib()
            self.reload_view()
        elif act == a_up:
            self.move(t["id"], -1)
        elif act == a_down:
            self.move(t["id"], 1)
        elif act == a_del:
            self.delete(t["id"])

    def delete(self, tid):
        e = self.find_lib(tid)
        if not e:
            return
        if self.key == tid:
            self.player.stop()
            self.player.setSource(QUrl())
            self.key = None
            self.title.setText("—")
            self.artist.setText("")
            self.cover.clear()
            self.h_cover.clear()
            self.set_bg_cover(None)
            self.lyr_key = None
            self.lyr_show({"status": "none", "lines": [], "plain": ""})
            try:
                Path(f).unlink()
            except OSError:
                pass
        self.lib[:] = [x for x in self.lib if x["id"] != tid]
        for l in self.pls.values():
            if tid in l:
                l.remove(tid)
        self.save_lib()
        if self.mode == "yt":
            for t in self.tracks:
                if t["id"] == tid:
                    t["file"] = ""
        self.reload_view()
        self.status.setText("Smazáno z knihovny")

    def toggle_focus(self, vis=False):
        """Prekryv pres celou obrazovku: karaoke text, nebo vizualizer."""
        show = not self.focus.isVisible()
        self.focus.setGeometry(self.centralWidget().rect())
        if show:
            self.set_vis_mode(vis)
        self.focus.setVisible(show)
        if show:
            self.focus.raise_()
        self._style(self.b_focus, ICON_BTN % (GLASS["accent"] if show else GLASS["text"]))
        self.topw.setVisible(not show)
        self.barw.setVisible(not show)
        if show:
            self.f_fit()
            self.lyr_active = -1
            self.lyr_sync(self.player.position())
        else:
            self.set_vis_mode(False)

    def toggle_vis(self):
        self.set_vis_mode(not self.vis_mode)

    def set_vis_mode(self, on):
        """Prepne prekryv mezi textem a sloupci vizualizeru."""
        self.vis_mode = bool(on)
        self.f_line.setVisible(not on)
        self.f_note.setVisible(not on)
        self.bars.setVisible(on)
        self.b_mode.setText("Aa" if on else "📊")
        self.b_mode.setToolTip("Zpět na text" if on else "Vizualizér: sloupce podle hudby")
        self._style(self.b_vis, f"color:{GLASS['accent']}" if on else "")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.focus.isVisible():
            self.toggle_focus()
            return
        super().keyPressEvent(e)

    def poke_bars(self):
        """Bez zvukovych dat (Android) kresli sloupce aspon jako dekoraci."""
        if not (self.vis_mode and self.bars.isVisible()):
            return
        if self.player.playbackState() != QMediaPlayer.PlayingState:
            return
        if time.monotonic() - self.vis_last < 0.5:
            return
        self.bars.set_levels(synth_levels(time.monotonic(), self.bars.N))

    def toggle_side(self):
        self.sidew.setVisible(not self.sidew.isVisible())

    def on_audio(self, buf):
        """Zvuk z prehravace -> sloupce vizualizeru."""
        if not self.vis_mode or not self.bars.isVisible():
            return
        mono = audio_mono(buf)
        if mono is None:
            return
        # kratke okno FFT skace; spojime posledni kousky do delsiho okna
        self.ahist = mono if self.ahist is None else (self.ahist + mono)[-3072:]
        now = time.monotonic()
        if now - self.vis_last < 0.016:
            return
        self.vis_last = now
        self.bars.set_levels(spectrum_of(self.ahist, buf.format().sampleRate()))

    def load_lyrics(self, t):
        self.lyr_key = t["id"]
        if t["id"] in self.lyr_cache:
            self.lyr_show(self.lyr_cache[t["id"]])
            return
        self.lyr_show({"status": "loading", "lines": [], "plain": ""})
        self.run(("lyrics", t["id"]), fetch_lyrics, t)

    def lyr_show(self, res):
        while self.lyr_box.count() > 1:
            it = self.lyr_box.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()
        self.lyr_lines, self.lyr_lbls, self.lyr_active = [], [], -1
        kind = res.get("status")
        self.lyr_synced = kind == "synced"
        if kind == "loading":
            self.lyr_status.setText("Hledám text…")
            self.f_note.setText("Hledám text…")
        elif kind == "synced":
            self.lyr_status.setText("")
            self.f_note.setText("")
            self.lyr_lines = [(int(ms), txt) for ms, txt in res.get("lines") or []]
        elif kind == "plain":
            self.lyr_status.setText("Text není synchronizovaný s hudbou")
            self.f_note.setText("Text není synchronizovaný s hudbou")
            self.lyr_lines = [(0, ln.strip()) for ln in (res.get("plain") or "").splitlines() if ln.strip()]
        elif kind == "instrumental":
            self.lyr_status.setText("Instrumentální skladba – text nemá")
            self.f_note.setText("Instrumentální skladba – text nemá")
        else:
            self.lyr_status.setText("Text se nenašel")
            self.f_note.setText("Text se nenašel")
        if not self.lyr_synced:
            self.f_raw = ""
            self.f_line.setText("")
        for _, txt in self.lyr_lines:
            lab = QLabel(txt)
            lab.setWordWrap(True)
            self._style(lab, LYR_NORMAL)
            self.lyr_box.insertWidget(self.lyr_box.count() - 1, lab)
            self.lyr_lbls.append(lab)
        if self.lyr_lines:
            self.lyr_scroll.verticalScrollBar().setValue(0)

    def lyr_sync(self, p):
        """Zvyrazni radek, ktery prave zni."""
        if not self.lyr_synced or not self.lyr_lines:
            return
        idx = -1
        for i, (ms, _) in enumerate(self.lyr_lines):
            if ms <= p + 150:
                idx = i
            else:
                break
        if idx == self.lyr_active:
            return
        if self.lyr.isVisible() and 0 <= self.lyr_active < len(self.lyr_lbls):
            self._style(self.lyr_lbls[self.lyr_active], LYR_NORMAL)
        self.lyr_active = idx
        self.f_raw = self.lyr_lines[idx][1] if 0 <= idx < len(self.lyr_lines) else ""
        self.f_line.setText(self.f_raw)
        self.f_fit()
        self.f_animate()
        if self.lyr.isVisible() and 0 <= idx < len(self.lyr_lbls):
            lab = self.lyr_lbls[idx]
            self._style(lab, LYR_ACTIVE)
            self.lyr_scroll.ensureWidgetVisible(lab, 0, 90)

    def toggle(self):
        if self.key is None:
            self.play(max(0, self.table.currentRow()))
        elif self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
            self.flash("Pauza")
        else:
            self.player.play()
            self.flash("Přehrát")

    def next(self):
        if not self.tracks:
            return
        self.flash("Další")
        if self.shuffle:
            seen = set(self.hist)
            pool = [i for i, t in enumerate(self.tracks) if t["id"] not in seen]
            if not pool:
                self.hist = [self.key] if self.key else []
                pool = [i for i, t in enumerate(self.tracks) if t["id"] != self.key] or [0]
            self.play(random.choice(pool))
        else:
            self.play((self.cur + 1) % len(self.tracks))

    def replay(self):
        """Smycka: spusti stejnou skladbu znovu od zacatku."""
        self.player.setPosition(0)
        self.player.play()
        self.lyr_active = -1
        self.lyr_sync(0)

    def prev(self):
        if not self.tracks:
            return
        self.flash("Předchozí")
        if self.player.position() > 3000:
            self.player.setPosition(0)
        elif self.shuffle and len(self.hist) > 1:
            self.hist.pop()
            i = self.row_of(self.hist.pop())
            self.play(i if i >= 0 else 0)
        else:
            self.play((self.cur - 1) % len(self.tracks))

    def on_pos(self, p):
        if not self.seek.isSliderDown():
            self.seek.setValue(p)
        if not self.f_seek.isSliderDown():
            self.f_seek.setValue(p)
        self.f_cur.setText(fmt(p))
        self.f_tot.setText(fmt(self.player.duration()))
        self.t_cur.setText(fmt(p))
        self.t_tot.setText(fmt(self.player.duration()))
        self.lyr_sync(p)

    def sync_audio_device(self):
        """Zvuk vzdy na aktualni vychozi vystup (napr. po zapojeni repraku)."""
        dev = QMediaDevices.defaultAudioOutput()
        if dev.isNull() or dev.id() == self.audio.device().id():
            return
        pos = self.player.position()
        self.audio.setDevice(dev)
        if self.player.playbackState() != QMediaPlayer.StoppedState:
            self.player.setPosition(pos)
            self.player.play()
        self.status.setText(f"Zvuk: {dev.description()}")

    def on_state(self, s):
        self.b_play.setText("⏸" if s == QMediaPlayer.PlayingState else "▶")
        if hasattr(self, "f_play"):
            self.f_sync_ui()
        self.update_eq_icons()

    def on_media(self, s):
        if s == QMediaPlayer.EndOfMedia:
            if self.loop and self.key is not None:
                QTimer.singleShot(50, self.replay)
            else:
                self.next()
        elif s == QMediaPlayer.InvalidMedia:
            self.status.setText("Soubor nelze přehrát (nepodporovaný formát nebo chybí kodek)")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Main()
    w.show()
    sys.exit(app.exec())
