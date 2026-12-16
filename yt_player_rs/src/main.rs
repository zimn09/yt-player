//! YT Library Player – přepis programu `yt_library_player.py` (PySide6) do Rustu.
//!
//! GUI: egui/eframe, přehrávání: rodio, hledání a stahování: yt-dlp.
//! Knihovna se ukládá do stejného souboru jako u Python verze:
//! `~/Music/YTPlayer/library.json` a obaly do `~/Music/YTPlayer/covers/`.

use std::collections::{HashMap, HashSet};
use std::fs::{self, File};
use std::io::{BufRead, BufReader, Read};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::mpsc::{channel, Receiver, Sender};
use std::sync::{Arc, Mutex, OnceLock};
use std::thread;
use std::time::Duration;

use eframe::egui;
use regex::Regex;
use rodio::Source;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

// ---------------------------------------------------------------------------
// Konstanty a cesty
// ---------------------------------------------------------------------------

const GRAY: egui::Color32 = egui::Color32::from_rgb(0xb3, 0xb3, 0xb3);
const TEXT: egui::Color32 = egui::Color32::from_rgb(0xe6, 0xe6, 0xe6);
const GREEN: egui::Color32 = egui::Color32::from_rgb(0x1e, 0xd7, 0x60);
const BG: egui::Color32 = egui::Color32::from_rgb(0x12, 0x12, 0x12);
const BAD_PATTERN: &str = r"playlist|megamix|mixtape|compilation|full album|non[- ]?stop|best of|top\s?\d+|\b\d+\s*(hours?|hrs?)\b|\bhour\b";

fn root_dir() -> PathBuf {
    let home = std::env::var("HOME").unwrap_or_else(|_| ".".to_string());
    PathBuf::from(home).join("Music").join("YTPlayer")
}

fn cover_dir() -> PathBuf {
    root_dir().join("covers")
}

fn index_path() -> PathBuf {
    root_dir().join("library.json")
}

const RAW_SECTIONS: &[(&str, &[&str])] = &[
    ("Domů", &["top hits 2026", "top songs this week", "new music official video"]),
    ("Pop", &["pop hits", "best pop songs", "new pop songs 2026"]),
    ("Rock", &["rock hits", "classic rock songs", "new rock songs 2026"]),
    ("Hip-hop", &["hip hop hits", "rap songs", "new rap songs 2026"]),
    ("Electronic", &["electronic dance hits", "edm songs", "house music official"]),
    ("Alternative", &["alternative hits", "indie songs", "alternative rock songs"]),
    ("R&B / Soul", &["r&b hits", "soul songs", "new r&b songs"]),
    ("Country", &["country hits", "country songs", "new country songs"]),
    ("Reggae", &["reggae hits", "reggae songs", "dancehall hits"]),
    ("Latin", &["latin hits", "reggaeton songs", "spanish pop songs"]),
    ("K-pop", &["kpop hits", "kpop songs", "new kpop music video"]),
    ("Jazz", &["jazz songs", "smooth jazz tracks", "jazz classics"]),
    ("Classical", &["classical music piece", "piano classical", "orchestral classical"]),
    ("Metal", &["metal hits", "heavy metal songs", "thrash metal songs", "Metallica songs", "Megadeth songs", "Pantera songs"]),
    ("Ambient", &["ambient music", "chill ambient", "ambient electronic"]),
    ("Lo-Fi", &["lofi hip hop song", "lofi beats track", "chill lofi"]),
    ("80. léta", &["80s hits", "80s songs", "80s pop rock"]),
    ("90. léta", &["90s hits", "90s songs", "90s rock"]),
    ("2000s", &["2000s hits", "2000s songs", "2000s pop rock"]),
    ("České hity", &["česká hudba hity", "česká písnička", "čeští zpěváci hity"]),
    ("Český a slovenský rap", &["český rap", "slovenský rap", "cz sk rap hity"]),
];

fn build_sections() -> Vec<(String, Vec<String>)> {
    RAW_SECTIONS
        .iter()
        .map(|(name, qs)| {
            let mut v: Vec<String> = qs.iter().map(|s| s.to_string()).collect();
            v.push(format!("{} best songs ever", qs[0]));
            v.push(format!("{} official music video", qs[0]));
            (name.to_string(), v)
        })
        .collect()
}

fn bad_regex() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(BAD_PATTERN).unwrap())
}

// ---------------------------------------------------------------------------
// Skladba
// ---------------------------------------------------------------------------

#[derive(Clone, Default, Serialize, Deserialize)]
struct Track {
    id: String,
    title: String,
    artist: String,
    #[serde(default)]
    dur: u64,
    #[serde(default)]
    cover: String,
    #[serde(default)]
    file: String,
}

impl Track {
    fn dur_text(&self) -> String {
        if self.dur > 0 {
            fmt_secs(self.dur as f64)
        } else {
            "—".to_string()
        }
    }
}

fn fmt_secs(secs: f64) -> String {
    let s = secs.max(0.0) as u64;
    format!("{}:{:02}", s / 60, s % 60)
}

fn norm(v: &str) -> String {
    static BR: OnceLock<Regex> = OnceLock::new();
    static NW: OnceLock<Regex> = OnceLock::new();
    let br = BR.get_or_init(|| Regex::new(r"[\(\[].*?[\)\]]").unwrap());
    let nw = NW.get_or_init(|| Regex::new(r"\W+").unwrap());
    let low = v.to_lowercase();
    nw.replace_all(&br.replace_all(&low, ""), "").to_string()
}

// ---------------------------------------------------------------------------
// yt-dlp: hledání, stahování, HTTP
// ---------------------------------------------------------------------------

fn search_one(q: &str) -> Result<Vec<Track>, String> {
    let target = if q.starts_with("http") {
        q.to_string()
    } else {
        format!("ytsearch80:{q}")
    };
    let out = Command::new("yt-dlp")
        .args([
            "--dump-single-json",
            "--flat-playlist",
            "--no-warnings",
            "--ignore-errors",
            "--skip-download",
            "--no-playlist",
        ])
        .arg(&target)
        .output()
        .map_err(|e| format!("yt-dlp se nepodařilo spustit: {e}"))?;
    if !out.status.success() {
        let err = String::from_utf8_lossy(&out.stderr);
        let last = err.lines().last().unwrap_or("yt-dlp selhal").to_string();
        return Err(last);
    }
    let v: Value =
        serde_json::from_slice(&out.stdout).map_err(|e| format!("neplatná odpověď yt-dlp: {e}"))?;

    let entries = v.get("entries").and_then(|e| e.as_array());
    let single = entries.is_none();
    let items: Vec<&Value> = match entries {
        Some(a) => a.iter().collect(),
        None => vec![&v],
    };

    let bad = bad_regex();
    let mut out = Vec::new();
    for e in items {
        let Some(id) = e.get("id").and_then(|x| x.as_str()) else {
            continue;
        };
        if id.is_empty() {
            continue;
        }
        let title = e.get("title").and_then(|x| x.as_str()).unwrap_or(id);
        let artist = e
            .get("channel")
            .and_then(|x| x.as_str())
            .or_else(|| e.get("uploader").and_then(|x| x.as_str()))
            .unwrap_or("")
            .to_string();
        let dur = e.get("duration").and_then(|x| x.as_f64()).unwrap_or(0.0) as u64;
        if !single && (!(60..=600).contains(&dur) || bad.is_match(title)) {
            continue;
        }
        out.push(Track {
            id: id.to_string(),
            title: title.to_string(),
            artist,
            dur,
            cover: format!("https://i.ytimg.com/vi/{id}/mqdefault.jpg"),
            file: String::new(),
        });
    }
    Ok(out)
}

/// Hledá všechny dotazy paralelně a výsledky prokládá (jako `zip_longest` v Python verzi).
fn f_search(queries: Vec<String>) -> Result<Vec<Track>, String> {
    let handles: Vec<_> = queries
        .iter()
        .map(|q| {
            let q = q.clone();
            thread::spawn(move || search_one(&q))
        })
        .collect();

    let mut groups: Vec<Vec<Track>> = Vec::new();
    let mut errors: Vec<String> = Vec::new();
    for h in handles {
        match h.join() {
            Ok(Ok(v)) => groups.push(v),
            Ok(Err(e)) => {
                errors.push(e);
                groups.push(Vec::new());
            }
            Err(_) => {
                errors.push("vlákno hledání spadlo".to_string());
                groups.push(Vec::new());
            }
        }
    }
    if groups.iter().all(|g| g.is_empty()) {
        if let Some(e) = errors.into_iter().next() {
            return Err(e);
        }
    }

    let mut ids: HashSet<String> = HashSet::new();
    let mut names: HashSet<String> = HashSet::new();
    let mut out = Vec::new();
    let longest = groups.iter().map(|g| g.len()).max().unwrap_or(0);
    for i in 0..longest {
        for g in &groups {
            let Some(t) = g.get(i) else { continue };
            let key = format!("{}|{}", norm(&t.title), norm(&t.artist));
            if !ids.insert(t.id.clone()) || !names.insert(key) {
                continue;
            }
            out.push(t.clone());
        }
    }
    Ok(out)
}

fn fetch_bytes(url: &str) -> Result<Vec<u8>, String> {
    let resp = ureq::get(url)
        .set("User-Agent", "Mozilla/5.0")
        .timeout(Duration::from_secs(15))
        .call()
        .map_err(|e| e.to_string())?;
    let mut buf = Vec::new();
    resp.into_reader()
        .read_to_end(&mut buf)
        .map_err(|e| e.to_string())?;
    Ok(buf)
}

fn read_cover(src: &str) -> Result<Vec<u8>, String> {
    if src.starts_with("http") {
        fetch_bytes(src)
    } else {
        fs::read(src).map_err(|e| e.to_string())
    }
}

fn parse_percent(line: &str) -> Option<f32> {
    let idx = line.find("% of")?;
    let head = &line[..idx];
    let num: String = head
        .chars()
        .rev()
        .take_while(|c| c.is_ascii_digit() || *c == '.')
        .collect::<Vec<_>>()
        .into_iter()
        .rev()
        .collect();
    num.parse::<f32>().ok()
}

fn download(t: &Track, tx: &Sender<Msg>) -> Result<Track, String> {
    let root = root_dir();
    let cov = cover_dir();
    fs::create_dir_all(&root).map_err(|e| e.to_string())?;
    fs::create_dir_all(&cov).map_err(|e| e.to_string())?;

    let mut child = Command::new("yt-dlp")
        .args([
            "--no-playlist",
            "--newline",
            "-f",
            "bestaudio[ext=m4a]/bestaudio/best",
            "-o",
        ])
        .arg(root.join("%(id)s.%(ext)s").to_string_lossy().to_string())
        .arg(format!("https://www.youtube.com/watch?v={}", t.id))
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("yt-dlp se nepodařilo spustit: {e}"))?;

    // stderr čteme ve vedlejším vlákně, aby se roura nezaplnila
    let err_handle = child.stderr.take().map(|mut err| {
        thread::spawn(move || {
            let mut s = String::new();
            let _ = err.read_to_string(&mut s);
            s
        })
    });

    if let Some(stdout) = child.stdout.take() {
        for line in BufReader::new(stdout).lines().map_while(Result::ok) {
            if let Some(p) = parse_percent(&line) {
                let _ = tx.send(Msg::Progress(t.id.clone(), p));
            }
        }
    }
    let status = child.wait().map_err(|e| e.to_string())?;
    let stderr = err_handle
        .and_then(|h| h.join().ok())
        .unwrap_or_default();
    if !status.success() {
        let last = stderr
            .lines()
            .rev()
            .find(|l| !l.trim().is_empty())
            .unwrap_or("yt-dlp selhal")
            .to_string();
        return Err(last);
    }

    let prefix = format!("{}.", t.id);
    let path = fs::read_dir(&root)
        .map_err(|e| e.to_string())?
        .filter_map(|e| e.ok())
        .map(|e| e.path())
        .find(|p| {
            p.file_name()
                .and_then(|n| n.to_str())
                .map(|n| n.starts_with(&prefix))
                .unwrap_or(false)
        })
        .ok_or_else(|| "yt-dlp nestáhl žádný audio soubor".to_string())?;
    if fs::metadata(&path).map(|m| m.len()).unwrap_or(0) == 0 {
        return Err("yt-dlp nestáhl žádný audio soubor".to_string());
    }

    let mut cover = t.cover.clone();
    if let Ok(bytes) = fetch_bytes(&t.cover) {
        let p = cov.join(format!("{}.jpg", t.id));
        if fs::write(&p, bytes).is_ok() {
            cover = p.to_string_lossy().to_string();
        }
    }

    Ok(Track {
        id: t.id.clone(),
        title: t.title.clone(),
        artist: t.artist.clone(),
        dur: t.dur,
        cover,
        file: path.to_string_lossy().to_string(),
    })
}

// ---------------------------------------------------------------------------
// Přehrávač (rodio ve vlastním vlákně)
// ---------------------------------------------------------------------------

enum Cmd {
    Load(PathBuf),
    Play,
    Pause,
    Seek(f64),
    Volume(f32),
    Stop,
}

#[derive(Default)]
struct Shared {
    pos: f64,
    dur: f64,
    playing: bool,
    ended: bool,
    error: Option<String>,
}

struct Audio {
    tx: Sender<Cmd>,
    shared: Arc<Mutex<Shared>>,
}

impl Audio {
    fn new(volume: f32) -> Audio {
        let (tx, rx) = channel::<Cmd>();
        let shared = Arc::new(Mutex::new(Shared::default()));
        let s2 = shared.clone();
        thread::spawn(move || audio_loop(rx, s2, volume));
        Audio { tx, shared }
    }

    fn send(&self, c: Cmd) {
        let _ = self.tx.send(c);
    }
}

fn audio_loop(rx: Receiver<Cmd>, shared: Arc<Mutex<Shared>>, volume: f32) {
    let (_stream, handle) = match rodio::OutputStream::try_default() {
        Ok(v) => v,
        Err(e) => {
            shared.lock().unwrap().error =
                Some(format!("Systém nenahlásil žádné výstupní audio zařízení: {e}"));
            return;
        }
    };
    let sink = match rodio::Sink::try_new(&handle) {
        Ok(s) => s,
        Err(e) => {
            shared.lock().unwrap().error = Some(format!("Audio zařízení nelze otevřít: {e}"));
            return;
        }
    };
    sink.set_volume(volume);

    loop {
        while let Ok(cmd) = rx.try_recv() {
            match cmd {
                Cmd::Load(path) => {
                    let decoded = File::open(&path)
                        .map_err(|e| e.to_string())
                        .and_then(|f| rodio::Decoder::new(BufReader::new(f)).map_err(|e| e.to_string()));
                    sink.stop();
                    match decoded {
                        Ok(src) => {
                            let dur = src.total_duration().map(|d| d.as_secs_f64()).unwrap_or(0.0);
                            sink.set_volume(volume);
                            sink.append(src);
                            let mut s = shared.lock().unwrap();
                            s.dur = dur;
                            s.pos = 0.0;
                            s.playing = true;
                            s.ended = false;
                            s.error = None;
                        }
                        Err(e) => {
                            let mut s = shared.lock().unwrap();
                            s.playing = false;
                            s.ended = false;
                            s.error =
                                Some(format!("Soubor nelze přehrát (chybí kodek?): {e}"));
                        }
                    }
                }
                Cmd::Play => {
                    sink.play();
                    shared.lock().unwrap().playing = true;
                }
                Cmd::Pause => {
                    sink.pause();
                    shared.lock().unwrap().playing = false;
                }
                Cmd::Seek(p) => {
                    let _ = sink.try_seek(Duration::from_secs_f64(p.max(0.0)));
                }
                Cmd::Volume(v) => sink.set_volume(v),
                Cmd::Stop => {
                    sink.stop();
                    let mut s = shared.lock().unwrap();
                    s.playing = false;
                    s.ended = false;
                    s.pos = 0.0;
                    s.dur = 0.0;
                }
            }
        }

        {
            let mut s = shared.lock().unwrap();
            if !sink.empty() {
                s.pos = sink.get_pos().as_secs_f64();
                s.playing = !sink.is_paused();
            } else if s.playing {
                s.playing = false;
                s.ended = true;
            }
        }
        thread::sleep(Duration::from_millis(80));
    }
}

// ---------------------------------------------------------------------------
// Zprávy z vedlejších vláken do UI
// ---------------------------------------------------------------------------

enum Msg {
    Search(u64, Result<Vec<Track>, String>),
    Progress(String, f32),
    Downloaded(Track),
    DownloadError(String, String),
    Cover(String, Vec<u8>),
    Thumb(String, Vec<u8>),
}

// ---------------------------------------------------------------------------
// Stav UI
// ---------------------------------------------------------------------------

#[derive(Clone, PartialEq)]
enum Mode {
    Lib,
    Pl,
    Yt,
}

#[derive(Clone, PartialEq)]
enum View {
    Lib,
    Pl(String),
    Sec(String),
    Search,
}

enum Dialog {
    NewPl {
        name: String,
        add: Option<String>,
    },
    Rename {
        old: String,
        name: String,
    },
    Delete {
        name: String,
    },
}

enum Act {
    Select(usize),
    Play(usize),
    Download(usize),
    AddToPl(String, String),
    RemoveFromPl(String),
    Move(String, i32),
    DeleteTrack(String),
    NewPl(Option<String>),
    RenamePl(String),
    DeletePl(String),
    Show(View),
    PlayAll(bool),
    TogglePlay,
    Next,
    Prev,
    Shuffle(bool),
    Volume(f32),
    Search,
}

struct App {
    lib: Vec<Track>,
    pls: Vec<(String, Vec<String>)>,
    sections: Vec<(String, Vec<String>)>,
    tracks: Vec<Track>,
    mode: Mode,
    view: View,
    cur_pl: String,
    cur: i64,
    key: Option<String>,
    req: u64,
    dl: HashSet<String>,
    prog: HashMap<String, f32>,
    want: HashMap<String, Vec<String>>,
    shuffle: bool,
    hist: Vec<String>,
    thumbs: HashMap<String, egui::TextureHandle>,
    treq: HashSet<String>,
    cover_tex: Option<egui::TextureHandle>,
    search: String,
    h_title: String,
    status: String,
    vol: f32,
    dialog: Option<Dialog>,
    acts: Vec<Act>,
    audio: Audio,
    tx: Sender<Msg>,
    rx: Receiver<Msg>,
}

impl App {
    fn new(cc: &eframe::CreationContext<'_>) -> App {
        cc.egui_ctx.set_visuals(egui::Visuals::dark());
        let (lib, pls) = load_lib();
        let (tx, rx) = channel::<Msg>();
        let mut app = App {
            lib,
            pls,
            sections: build_sections(),
            tracks: Vec::new(),
            mode: Mode::Lib,
            view: View::Lib,
            cur_pl: String::new(),
            cur: -1,
            key: None,
            req: 0,
            dl: HashSet::new(),
            prog: HashMap::new(),
            want: HashMap::new(),
            shuffle: false,
            hist: Vec::new(),
            thumbs: HashMap::new(),
            treq: HashSet::new(),
            cover_tex: None,
            search: String::new(),
            h_title: "Knihovna".to_string(),
            status: String::new(),
            vol: 0.6,
            dialog: None,
            acts: Vec::new(),
            audio: Audio::new(0.6),
            tx,
            rx,
        };
        app.show_library();
        if Command::new("yt-dlp").arg("--version").output().is_err() {
            app.status = "yt-dlp chybí. Nainstaluj ho: pip install yt-dlp".to_string();
        }
        app
    }

    // --- knihovna -------------------------------------------------------

    fn save_lib(&self) {
        let pls: serde_json::Map<String, Value> = self
            .pls
            .iter()
            .map(|(k, v)| (k.clone(), json!(v)))
            .collect();
        let data = json!({ "songs": self.lib, "playlists": pls });
        let _ = fs::create_dir_all(root_dir());
        if let Err(e) = fs::write(
            index_path(),
            serde_json::to_string_pretty(&data).unwrap_or_default(),
        ) {
            eprintln!("Uložení knihovny selhalo: {e}");
        }
    }

    fn pl(&self, name: &str) -> Option<&Vec<String>> {
        self.pls.iter().find(|(n, _)| n == name).map(|(_, v)| v)
    }

    fn pl_mut(&mut self, name: &str) -> Option<&mut Vec<String>> {
        self.pls.iter_mut().find(|(n, _)| n == name).map(|(_, v)| v)
    }

    fn find_lib(&self, id: &str) -> Option<&Track> {
        self.lib.iter().find(|t| t.id == id)
    }

    fn decorate(&self, t: &Track) -> Track {
        let mut out = t.clone();
        if let Some(e) = self.find_lib(&t.id) {
            if Path::new(&e.file).exists() {
                out.file = e.file.clone();
            }
        }
        out
    }

    fn stav(&self, t: &Track) -> String {
        if !t.file.is_empty() {
            return "✓ Knihovna".to_string();
        }
        if self.dl.contains(&t.id) {
            return format!("Stahuji {:.0} %", self.prog.get(&t.id).copied().unwrap_or(0.0));
        }
        String::new()
    }

    fn row_of(&self, key: &str) -> i64 {
        self.tracks
            .iter()
            .position(|t| t.id == key)
            .map(|i| i as i64)
            .unwrap_or(-1)
    }

    fn reload_view(&mut self) {
        self.tracks = match self.mode {
            Mode::Lib => self.lib.clone(),
            Mode::Pl => {
                let ids = self.pl(&self.cur_pl).cloned().unwrap_or_default();
                ids.iter()
                    .filter_map(|id| self.find_lib(id).cloned())
                    .collect()
            }
            Mode::Yt => self.tracks.clone(),
        };
        self.cur = match &self.key {
            Some(k) => self.row_of(k),
            None => -1,
        };
    }

    fn show_library(&mut self) {
        self.mode = Mode::Lib;
        self.view = View::Lib;
        self.req += 1;
        self.hist.clear();
        self.h_title = "Knihovna".to_string();
        self.reload_view();
        self.status = if self.lib.is_empty() {
            "Knihovna je prázdná. Najdi skladbu a dvojklikem ji stáhni.".to_string()
        } else {
            format!("{} skladeb", self.lib.len())
        };
    }

    fn show_playlist(&mut self, name: &str) {
        self.mode = Mode::Pl;
        self.view = View::Pl(name.to_string());
        self.cur_pl = name.to_string();
        self.req += 1;
        self.hist.clear();
        self.h_title = name.to_string();
        self.reload_view();
        self.status = if self.tracks.is_empty() {
            "Playlist je prázdný. Pravým tlačítkem na skladbu → Přidat do playlistu.".to_string()
        } else {
            format!("Playlist · {} skladeb", self.tracks.len())
        };
    }

    // --- hledání a stahování --------------------------------------------

    fn do_search(&mut self) {
        let q = self.search.trim().to_string();
        if q.is_empty() {
            return;
        }
        self.view = View::Search;
        let qs = if q.starts_with("http") {
            vec![q.clone()]
        } else {
            vec![
                q.clone(),
                format!("{q} official audio"),
                format!("{q} lyrics"),
                format!("{q} official music video"),
            ]
        };
        self.run_search(qs, &format!("Hledání: {q}"));
    }

    fn run_search(&mut self, qs: Vec<String>, title: &str) {
        self.mode = Mode::Yt;
        self.req += 1;
        self.hist.clear();
        self.tracks.clear();
        self.h_title = title.to_string();
        self.cur = -1;
        self.status = "Hledám na YouTube…".to_string();
        let req = self.req;
        let tx = self.tx.clone();
        thread::spawn(move || {
            let _ = tx.send(Msg::Search(req, f_search(qs)));
        });
    }

    fn start_dl(&mut self, t: Track) {
        if self.dl.contains(&t.id) {
            return;
        }
        self.dl.insert(t.id.clone());
        self.prog.insert(t.id.clone(), 0.0);
        if self.key.as_deref() == Some(t.id.as_str()) {
            self.status = "Stahuji…".to_string();
        }
        let tx = self.tx.clone();
        thread::spawn(move || {
            let tx2 = tx.clone();
            let result = download(&t, &tx2);
            match result {
                Ok(e) => {
                    let _ = tx.send(Msg::Downloaded(e));
                }
                Err(e) => {
                    let _ = tx.send(Msg::DownloadError(t.id.clone(), e));
                }
            }
        });
    }

    fn finish_dl(&mut self, e: Track) {
        self.dl.remove(&e.id);
        self.prog.remove(&e.id);
        self.lib.retain(|x| x.id != e.id);
        self.lib.insert(0, e.clone());
        let wants = self.want.remove(&e.id).unwrap_or_default();
        for name in wants {
            if let Some(list) = self.pl_mut(&name) {
                if !list.contains(&e.id) {
                    list.push(e.id.clone());
                }
            }
        }
        self.save_lib();
        if self.mode == Mode::Yt {
            for t in self.tracks.iter_mut() {
                if t.id == e.id {
                    t.file = e.file.clone();
                }
            }
        }
        self.reload_view();
        self.status = format!("Staženo: {}", e.title);
        if self.key.as_deref() == Some(e.id.as_str()) {
            self.audio.send(Cmd::Load(PathBuf::from(&e.file)));
        }
    }

    // --- přehrávání -----------------------------------------------------

    fn play(&mut self, i: usize) {
        if i >= self.tracks.len() {
            return;
        }
        let t = self.tracks[i].clone();
        self.cur = i as i64;
        self.key = Some(t.id.clone());
        if self.hist.last() != Some(&t.id) {
            self.hist.push(t.id.clone());
        }
        self.cover_tex = None;

        if !t.cover.is_empty() {
            let id = t.id.clone();
            let cover = t.cover.clone();
            let tx = self.tx.clone();
            thread::spawn(move || {
                if let Ok(bytes) = read_cover(&cover) {
                    let _ = tx.send(Msg::Cover(id, bytes));
                }
            });
        }

        if !t.file.is_empty() && Path::new(&t.file).exists() {
            self.audio.send(Cmd::Load(PathBuf::from(&t.file)));
        } else {
            self.status = format!("Stahuji: {}…", t.title);
            self.start_dl(t);
        }
    }

    fn toggle(&mut self) {
        let playing = self.audio.shared.lock().unwrap().playing;
        if self.key.is_none() {
            let i = self.cur.max(0) as usize;
            self.play(i);
        } else if playing {
            self.audio.send(Cmd::Pause);
        } else {
            self.audio.send(Cmd::Play);
        }
    }

    fn next(&mut self) {
        if self.tracks.is_empty() {
            return;
        }
        if self.shuffle {
            let seen: HashSet<&String> = self.hist.iter().collect();
            let pool: Vec<usize> = self
                .tracks
                .iter()
                .enumerate()
                .filter(|(_, t)| !seen.contains(&t.id))
                .map(|(i, _)| i)
                .collect();
            let pool = if pool.is_empty() {
                self.hist = self.key.clone().into_iter().collect();
                let p: Vec<usize> = self
                    .tracks
                    .iter()
                    .enumerate()
                    .filter(|(_, t)| Some(&t.id) != self.key.as_ref())
                    .map(|(i, _)| i)
                    .collect();
                if p.is_empty() {
                    vec![0]
                } else {
                    p
                }
            } else {
                pool
            };
            let i = pool[(pseudo_rand() % pool.len() as u64) as usize];
            self.play(i);
        } else {
            let i = ((self.cur.max(0) as usize) + 1) % self.tracks.len();
            self.play(i);
        }
    }

    fn prev(&mut self) {
        if self.tracks.is_empty() {
            return;
        }
        let pos = self.audio.shared.lock().unwrap().pos;
        if pos > 3.0 {
            self.audio.send(Cmd::Seek(0.0));
        } else if self.shuffle && self.hist.len() > 1 {
            self.hist.pop();
            let id = self.hist.pop().unwrap_or_default();
            let i = self.row_of(&id);
            self.play(if i >= 0 { i as usize } else { 0 });
        } else {
            let i = (self.cur.max(0) as usize + self.tracks.len() - 1) % self.tracks.len();
            self.play(i);
        }
    }

    fn play_all(&mut self, shuffle: bool) {
        if self.tracks.is_empty() {
            return;
        }
        self.shuffle = shuffle;
        self.hist.clear();
        let i = if shuffle {
            (pseudo_rand() % self.tracks.len() as u64) as usize
        } else {
            0
        };
        self.play(i);
    }

    // --- playlisty ------------------------------------------------------

    fn add_to_playlist(&mut self, name: &str, id: &str) {
        let exists = self
            .find_lib(id)
            .map(|e| Path::new(&e.file).exists())
            .unwrap_or(false);
        if exists {
            if let Some(list) = self.pl_mut(name) {
                if !list.iter().any(|i| i == id) {
                    list.push(id.to_string());
                }
            } else {
                self.pls.push((name.to_string(), vec![id.to_string()]));
            }
            self.save_lib();
            if self.mode == Mode::Pl && self.cur_pl == name {
                self.reload_view();
            }
            self.status = format!("Přidáno do playlistu {name}");
        } else if let Some(t) = self.tracks.iter().find(|t| t.id == id).cloned() {
            self.want
                .entry(id.to_string())
                .or_default()
                .push(name.to_string());
            self.status = format!("Stahuji a přidám do playlistu {name}…");
            self.start_dl(t);
        }
    }

    fn delete_playlist(&mut self, name: &str) {
        self.pls.retain(|(n, _)| n != name);
        self.save_lib();
        if self.view == View::Pl(name.to_string()) {
            self.show_library();
        }
        self.status = format!("Playlist „{name}“ smazán");
    }

    fn rename_playlist(&mut self, old: &str, new: &str) {
        if new.is_empty() || old == new || self.pl(old).is_some() && self.pl(new).is_some() {
            return;
        }
        if let Some(entry) = self.pls.iter_mut().find(|(n, _)| n == old) {
            entry.0 = new.to_string();
        }
        self.save_lib();
        if self.view == View::Pl(old.to_string()) {
            self.view = View::Pl(new.to_string());
            self.cur_pl = new.to_string();
            self.h_title = new.to_string();
        }
    }

    fn move_track(&mut self, id: &str, delta: i32) {
        let name = self.cur_pl.clone();
        let Some(list) = self.pl_mut(&name) else { return };
        let Some(i) = list.iter().position(|x| x == id) else {
            return;
        };
        let j = i as i32 + delta;
        if j >= 0 && (j as usize) < list.len() {
            list.swap(i, j as usize);
            self.save_lib();
            self.reload_view();
        }
    }

    fn delete_track(&mut self, id: &str) {
        let Some(e) = self.find_lib(id).cloned() else {
            return;
        };
        if self.key.as_deref() == Some(id) {
            self.audio.send(Cmd::Stop);
            self.key = None;
            self.cover_tex = None;
        }
        let _ = fs::remove_file(&e.file);
        let _ = fs::remove_file(cover_dir().join(format!("{id}.jpg")));
        self.lib.retain(|t| t.id != id);
        for (_, list) in self.pls.iter_mut() {
            list.retain(|i| i != id);
        }
        self.save_lib();
        if self.mode == Mode::Yt {
            for t in self.tracks.iter_mut() {
                if t.id == id {
                    t.file.clear();
                }
            }
        }
        self.reload_view();
        self.status = "Smazáno z knihovny".to_string();
    }

    // --- zprávy a akce --------------------------------------------------

    fn poll(&mut self, ctx: &egui::Context) {
        while let Ok(msg) = self.rx.try_recv() {
            match msg {
                Msg::Search(req, Ok(list)) => {
                    if req == self.req {
                        self.tracks = list.iter().map(|t| self.decorate(t)).collect();
                        self.cur = -1;
                        self.status = format!(
                            "{} výsledků · dvojklik = stáhnout a přehrát",
                            self.tracks.len()
                        );
                    }
                }
                Msg::Search(req, Err(e)) => {
                    if req == self.req {
                        self.status = format!("Chyba hledání: {e}");
                    }
                }
                Msg::Progress(id, pct) => {
                    self.prog.insert(id.clone(), pct);
                    if self.key.as_deref() == Some(id.as_str()) || self.dl.contains(&id) {
                        self.status = format!("Stahuji: {pct:.0} %");
                    }
                }
                Msg::Downloaded(e) => self.finish_dl(e),
                Msg::DownloadError(id, e) => {
                    self.dl.remove(&id);
                    self.prog.remove(&id);
                    self.want.remove(&id);
                    self.status = format!("Stažení selhalo: {e}");
                }
                Msg::Cover(id, bytes) => {
                    if self.key.as_deref() == Some(id.as_str()) {
                        if let Some(tex) = make_texture(ctx, &format!("cover-{id}"), &bytes) {
                            self.cover_tex = Some(tex);
                        }
                    }
                }
                Msg::Thumb(id, bytes) => {
                    if let Some(tex) = make_texture(ctx, &format!("thumb-{id}"), &bytes) {
                        self.thumbs.insert(id, tex);
                    }
                }
            }
        }
    }

    fn check_audio(&mut self) {
        let (ended, err) = {
            let mut s = self.audio.shared.lock().unwrap();
            let ended = s.ended;
            s.ended = false;
            (ended, s.error.take())
        };
        if let Some(e) = err {
            self.status = e;
        }
        if ended {
            self.next();
        }
    }

    fn apply(&mut self) {
        let acts = std::mem::take(&mut self.acts);
        for a in acts {
            match a {
                Act::Select(i) => self.cur = i as i64,
                Act::Play(i) => self.play(i),
                Act::Download(i) => {
                    if let Some(t) = self.tracks.get(i).cloned() {
                        self.start_dl(t);
                    }
                }
                Act::AddToPl(name, id) => self.add_to_playlist(&name, &id),
                Act::RemoveFromPl(id) => {
                    let name = self.cur_pl.clone();
                    if let Some(list) = self.pl_mut(&name) {
                        list.retain(|i| i != &id);
                    }
                    self.save_lib();
                    self.reload_view();
                }
                Act::Move(id, d) => self.move_track(&id, d),
                Act::DeleteTrack(id) => self.delete_track(&id),
                Act::NewPl(add) => {
                    self.dialog = Some(Dialog::NewPl {
                        name: String::new(),
                        add,
                    })
                }
                Act::RenamePl(old) => {
                    self.dialog = Some(Dialog::Rename {
                        name: old.clone(),
                        old,
                    })
                }
                Act::DeletePl(name) => self.dialog = Some(Dialog::Delete { name }),
                Act::Show(v) => match v {
                    View::Lib => self.show_library(),
                    View::Pl(name) => self.show_playlist(&name),
                    View::Sec(name) => {
                        self.view = View::Sec(name.clone());
                        self.search.clear();
                        if let Some((_, qs)) = self.sections.iter().find(|(n, _)| *n == name) {
                            self.run_search(qs.clone(), &name);
                        }
                    }
                    View::Search => {}
                },
                Act::PlayAll(s) => self.play_all(s),
                Act::TogglePlay => self.toggle(),
                Act::Next => self.next(),
                Act::Prev => self.prev(),
                Act::Shuffle(on) => self.shuffle = on,
                Act::Volume(v) => {
                    self.vol = v;
                    self.audio.send(Cmd::Volume(v));
                }
                Act::Search => self.do_search(),
            }
        }
    }

    fn now(&self) -> Option<Track> {
        let key = self.key.as_ref()?;
        self.find_lib(key)
            .or_else(|| self.tracks.iter().find(|t| &t.id == key))
            .cloned()
    }

    // --- kreslení -------------------------------------------------------

    fn sidebar(&mut self, ui: &mut egui::Ui) {
        let mut acts: Vec<Act> = Vec::new();
        ui.add_space(14.0);
        ui.label(
            egui::RichText::new("YT Player")
                .size(19.0)
                .strong()
                .color(GREEN),
        );
        ui.add_space(10.0);

        egui::ScrollArea::vertical()
            .auto_shrink([false, false])
            .show(ui, |ui| {
                ui.set_width(ui.available_width());

                let resp = ui.selectable_label(self.view == View::Lib, "Knihovna");
                if resp.clicked() {
                    acts.push(Act::Show(View::Lib));
                }

                ui.add_space(8.0);
                ui.label(egui::RichText::new("PLAYLISTY").size(10.0).color(GRAY));
                for (name, _) in &self.pls {
                    let selected = self.view == View::Pl(name.clone());
                    let resp = ui.selectable_label(selected, format!("♫ {name}"));
                    if resp.clicked() {
                        acts.push(Act::Show(View::Pl(name.clone())));
                    }
                    let name2 = name.clone();
                    resp.context_menu(|ui| {
                        if ui.button("Přejmenovat").clicked() {
                            acts.push(Act::RenamePl(name2.clone()));
                            ui.close_menu();
                        }
                        if ui.button("Smazat playlist").clicked() {
                            acts.push(Act::DeletePl(name2.clone()));
                            ui.close_menu();
                        }
                    });
                }
                if ui.button("+ Nový playlist").clicked() {
                    acts.push(Act::NewPl(None));
                }

                ui.add_space(8.0);
                ui.label(egui::RichText::new("OBJEVOVAT").size(10.0).color(GRAY));
                for (name, _) in &self.sections {
                    let selected = self.view == View::Sec(name.clone());
                    if ui.selectable_label(selected, name).clicked() {
                        acts.push(Act::Show(View::Sec(name.clone())));
                    }
                }
            });

        self.acts.extend(acts);
    }

    fn main_area(&mut self, ui: &mut egui::Ui) {
        let mut acts: Vec<Act> = Vec::new();

        ui.add_space(10.0);
        let edit = ui.add(
            egui::TextEdit::singleline(&mut self.search)
                .hint_text("Hledat písničku nebo vložit odkaz na video…")
                .desired_width(f32::INFINITY),
        );
        if edit.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter)) {
            acts.push(Act::Search);
        }

        ui.add_space(10.0);
        egui::Frame::none()
            .fill(egui::Color32::from_rgb(0x24, 0x46, 0x3a))
            .rounding(12.0)
            .inner_margin(egui::Margin::symmetric(24.0, 20.0))
            .show(ui, |ui| {
                ui.horizontal(|ui| {
                    ui.vertical(|ui| {
                        ui.label(egui::RichText::new(&self.h_title).size(28.0).strong());
                        ui.label(egui::RichText::new(&self.status).color(GRAY));
                    });
                    ui.with_layout(
                        egui::Layout::right_to_left(egui::Align::Center),
                        |ui| {
                            if ui.button("Náhodně").clicked() {
                                acts.push(Act::PlayAll(true));
                            }
                            if ui.button("Přehrát").clicked() {
                                acts.push(Act::PlayAll(false));
                            }
                        },
                    );
                });
            });

        ui.add_space(6.0);

        let pl_names: Vec<String> = self.pls.iter().map(|(n, _)| n.clone()).collect();
        let in_playlist = self.mode == Mode::Pl;
        let total = self.tracks.len();

        egui::ScrollArea::vertical()
            .auto_shrink([false, false])
            .show(ui, |ui| {
                ui.set_width(ui.available_width());
                let avail = ui.available_width();
                for i in 0..total {
                    let t = self.tracks[i].clone();
                    let selected = self.cur == i as i64;
                    let playing = self.key.as_deref() == Some(t.id.as_str());
                    let tex = self.thumbs.get(&t.id).cloned();
                    let status = self.stav(&t);
                    let dur = t.dur_text();
                    let has_file = !t.file.is_empty();

                    let bg = if selected {
                        egui::Color32::from_gray(0x2a)
                    } else {
                        egui::Color32::TRANSPARENT
                    };
                    let tcol = if playing { GREEN } else { TEXT };
                    let title = t.title.clone();
                    let artist = t.artist.clone();
                    let id = t.id.clone();

                    let el = egui::Frame::none()
                        .fill(bg)
                        .rounding(6.0)
                        .inner_margin(egui::Margin::symmetric(12.0, 6.0))
                        .show(ui, |ui| {
                            ui.horizontal(|ui| {
                                ui.set_width(avail - 24.0);
                                let (rect, _) = ui.allocate_exact_size(
                                    egui::vec2(44.0, 44.0),
                                    egui::Sense::hover(),
                                );
                                match &tex {
                                    Some(tx) => {
                                        ui.painter().image(
                                            tx.id(),
                                            rect,
                                            egui::Rect::from_min_max(
                                                egui::pos2(0.0, 0.0),
                                                egui::pos2(1.0, 1.0),
                                            ),
                                            egui::Color32::WHITE,
                                        );
                                    }
                                    None => {
                                        ui.painter().rect_filled(
                                            rect,
                                            6.0,
                                            egui::Color32::from_gray(0x2d),
                                        );
                                    }
                                }
                                ui.add_space(10.0);

                                let tw = (avail * 0.40).max(120.0);
                                ui.allocate_ui_with_layout(
                                    egui::vec2(tw, 44.0),
                                    egui::Layout::left_to_right(egui::Align::Center),
                                    |ui| {
                                        ui.add(
                                            egui::Label::new(
                                                egui::RichText::new(&title).color(tcol),
                                            )
                                            .truncate(),
                                        );
                                    },
                                );
                                let aw = (avail * 0.22).max(90.0);
                                ui.allocate_ui_with_layout(
                                    egui::vec2(aw, 44.0),
                                    egui::Layout::left_to_right(egui::Align::Center),
                                    |ui| {
                                        ui.add(
                                            egui::Label::new(
                                                egui::RichText::new(&artist).color(GRAY),
                                            )
                                            .truncate(),
                                        );
                                    },
                                );
                                ui.allocate_ui_with_layout(
                                    egui::vec2(120.0, 44.0),
                                    egui::Layout::left_to_right(egui::Align::Center),
                                    |ui| {
                                        ui.add(
                                            egui::Label::new(
                                                egui::RichText::new(&status).color(GREEN),
                                            )
                                            .truncate(),
                                        );
                                    },
                                );
                                ui.with_layout(
                                    egui::Layout::right_to_left(egui::Align::Center),
                                    |ui| {
                                        ui.label(egui::RichText::new(&dur).color(GRAY));
                                    },
                                );
                            });
                        })
                        .response
                        .interact(egui::Sense::click());

                    if el.clicked() {
                        acts.push(Act::Select(i));
                    }
                    if el.double_clicked() {
                        acts.push(Act::Play(i));
                    }
                    el.context_menu(|ui| {
                        if ui.button("Přehrát").clicked() {
                            acts.push(Act::Play(i));
                            ui.close_menu();
                        }
                        if !has_file && ui.button("Stáhnout do knihovny").clicked() {
                            acts.push(Act::Download(i));
                            ui.close_menu();
                        }
                        ui.menu_button("Přidat do playlistu", |ui| {
                            for n in &pl_names {
                                if ui.button(n).clicked() {
                                    acts.push(Act::AddToPl(n.clone(), id.clone()));
                                    ui.close_menu();
                                }
                            }
                            if ui.button("+ Nový playlist…").clicked() {
                                acts.push(Act::NewPl(Some(id.clone())));
                                ui.close_menu();
                            }
                        });
                        if in_playlist {
                            ui.separator();
                            if ui.button("Odebrat z playlistu").clicked() {
                                acts.push(Act::RemoveFromPl(id.clone()));
                                ui.close_menu();
                            }
                            if ui.button("Posunout nahoru").clicked() {
                                acts.push(Act::Move(id.clone(), -1));
                                ui.close_menu();
                            }
                            if ui.button("Posunout dolů").clicked() {
                                acts.push(Act::Move(id.clone(), 1));
                                ui.close_menu();
                            }
                        }
                        if has_file {
                            if ui.button("Smazat z knihovny").clicked() {
                                acts.push(Act::DeleteTrack(id.clone()));
                                ui.close_menu();
                            }
                        }
                    });
                    if !tex.is_some() && !t.cover.is_empty() && !self.treq.contains(&t.id) {
                        self.treq.insert(t.id.clone());
                        let tx = self.tx.clone();
                        let cover = t.cover.clone();
                        let tid = t.id.clone();
                        thread::spawn(move || {
                            if let Ok(bytes) = read_cover(&cover) {
                                let _ = tx.send(Msg::Thumb(tid, bytes));
                            }
                        });
                    }
                }
                if total == 0 {
                    ui.add_space(20.0);
                    ui.label(egui::RichText::new("Nic k zobrazení.").color(GRAY));
                }
            });

        self.acts.extend(acts);
    }

    fn player_bar(&mut self, ui: &mut egui::Ui) {
        let (pos, dur, playing) = {
            let s = self.audio.shared.lock().unwrap();
            (s.pos, s.dur, s.playing)
        };
        let now = self.now();
        let mut acts: Vec<Act> = Vec::new();

        ui.horizontal(|ui| {
            ui.allocate_ui_with_layout(
                egui::vec2(300.0, 56.0),
                egui::Layout::left_to_right(egui::Align::Center),
                |ui| {
                    let (rect, _) =
                        ui.allocate_exact_size(egui::vec2(56.0, 56.0), egui::Sense::hover());
                    match &self.cover_tex {
                        Some(tex) => {
                            ui.painter().image(
                                tex.id(),
                                rect,
                                egui::Rect::from_min_max(
                                    egui::pos2(0.0, 0.0),
                                    egui::pos2(1.0, 1.0),
                                ),
                                egui::Color32::WHITE,
                            );
                        }
                        None => {
                            ui.painter().rect_filled(
                                rect,
                                8.0,
                                egui::Color32::from_gray(0x28),
                            );
                        }
                    }
                    ui.add_space(10.0);
                    ui.vertical(|ui| {
                        let (title, artist) = match &now {
                            Some(t) => (t.title.clone(), t.artist.clone()),
                            None => ("—".to_string(), String::new()),
                        };
                        ui.label(egui::RichText::new(title).strong());
                        ui.label(egui::RichText::new(artist).size(12.0).color(GRAY));
                    });
                },
            );

            let center_w = (ui.available_width() - 250.0).max(200.0);
            ui.allocate_ui_with_layout(
                egui::vec2(center_w, 56.0),
                egui::Layout::top_down(egui::Align::Center),
                |ui| {
                    ui.horizontal(|ui| {
                        let space = ((ui.available_width() - 320.0) / 2.0).max(0.0);
                        ui.add_space(space);
                        let shuf_label = if self.shuffle { "Náhodně ✓" } else { "Náhodně" };
                        if ui.button(shuf_label).clicked() {
                            acts.push(Act::Shuffle(!self.shuffle));
                        }
                        if ui.button("|◀").clicked() {
                            acts.push(Act::Prev);
                        }
                        let play_label = if playing { "❚❚" } else { "▶" };
                        if ui.button(play_label).clicked() {
                            acts.push(Act::TogglePlay);
                        }
                        if ui.button("▶|").clicked() {
                            acts.push(Act::Next);
                        }
                    });
                    ui.horizontal(|ui| {
                        ui.label(
                            egui::RichText::new(fmt_secs(pos))
                                .size(11.0)
                                .color(GRAY),
                        );
                        let max = if dur > 0.1 { dur } else { 0.1 };
                        let mut value = pos.min(max);
                        let avail = ui.available_width() - 60.0;
                        ui.spacing_mut().slider_width = avail.max(80.0);
                        let resp = ui.add(
                            egui::Slider::new(&mut value, 0.0..=max).show_value(false),
                        );
                        if resp.changed() {
                            self.audio.send(Cmd::Seek(value));
                        }
                        ui.label(
                            egui::RichText::new(fmt_secs(dur))
                                .size(11.0)
                                .color(GRAY),
                        );
                    });
                },
            );

            ui.allocate_ui_with_layout(
                egui::vec2(240.0, 56.0),
                egui::Layout::right_to_left(egui::Align::Center),
                |ui| {
                    ui.spacing_mut().slider_width = 100.0;
                    let mut vol = self.vol;
                    let resp = ui.add(
                        egui::Slider::new(&mut vol, 0.0..=1.0).show_value(false),
                    );
                    if resp.changed() {
                        acts.push(Act::Volume(vol));
                    }
                    ui.label("Hlasitost");
                },
            );
        });

        self.acts.extend(acts);
    }

    fn dialog(&mut self, ctx: &egui::Context) {
        let Some(d) = self.dialog.as_mut() else { return };
        enum Done {
            None,
            Cancel,
            Create(String, Option<String>),
            Rename(String, String),
            Delete(String),
        }
        let mut done = Done::None;
        let win = |title: &str| {
            egui::Window::new(title)
                .collapsible(false)
                .resizable(false)
                .anchor(egui::Align2::CENTER_CENTER, [0.0, 0.0])
        };
        match d {
            Dialog::NewPl { name, add } => {
                win("Nový playlist").show(ctx, |ui| {
                    ui.label("Název:");
                    let resp = ui.text_edit_singleline(name);
                    resp.request_focus();
                    ui.add_space(8.0);
                    ui.horizontal(|ui| {
                        if ui.button("Vytvořit").clicked() {
                            done = Done::Create(name.clone(), add.clone());
                        }
                        if ui.button("Zrušit").clicked() {
                            done = Done::Cancel;
                        }
                    });
                });
            }
            Dialog::Rename { old, name } => {
                win("Přejmenovat").show(ctx, |ui| {
                    ui.label("Název:");
                    let resp = ui.text_edit_singleline(name);
                    resp.request_focus();
                    ui.add_space(8.0);
                    ui.horizontal(|ui| {
                        if ui.button("Uložit").clicked() {
                            done = Done::Rename(old.clone(), name.clone());
                        }
                        if ui.button("Zrušit").clicked() {
                            done = Done::Cancel;
                        }
                    });
                });
            }
            Dialog::Delete { name } => {
                win("Smazat playlist").show(ctx, |ui| {
                    ui.label(format!(
                        "Smazat playlist „{name}“? Skladby zůstanou v knihovně."
                    ));
                    ui.add_space(8.0);
                    ui.horizontal(|ui| {
                        if ui.button("Smazat").clicked() {
                            done = Done::Delete(name.clone());
                        }
                        if ui.button("Zrušit").clicked() {
                            done = Done::Cancel;
                        }
                    });
                });
            }
        }

        match done {
            Done::None => {}
            Done::Cancel => self.dialog = None,
            Done::Create(name, add) => {
                self.dialog = None;
                let name = name.trim().to_string();
                if !name.is_empty() {
                    if self.pl(&name).is_none() {
                        self.pls.push((name.clone(), Vec::new()));
                        self.save_lib();
                    }
                    if let Some(id) = add {
                        self.add_to_playlist(&name, &id);
                    }
                    self.status = format!("Playlist {name} vytvořen");
                }
            }
            Done::Rename(old, name) => {
                self.dialog = None;
                let name = name.trim().to_string();
                self.rename_playlist(&old, &name);
            }
            Done::Delete(name) => {
                self.dialog = None;
                self.delete_playlist(&name);
            }
        }
    }
}

impl eframe::App for App {
    fn clear_color(&self, _v: &egui::Visuals) -> [f32; 4] {
        [0.07, 0.07, 0.07, 1.0]
    }

    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        ctx.request_repaint_after(Duration::from_millis(150));
        self.poll(ctx);
        self.check_audio();

        egui::TopBottomPanel::bottom("player")
            .frame(
                egui::Frame::none()
                    .fill(egui::Color32::from_gray(0x18))
                    .inner_margin(egui::Margin::symmetric(16.0, 10.0)),
            )
            .show(ctx, |ui| self.player_bar(ui));

        egui::SidePanel::left("side")
            .exact_width(230.0)
            .resizable(false)
            .frame(
                egui::Frame::none()
                    .fill(egui::Color32::BLACK)
                    .inner_margin(egui::Margin::symmetric(12.0, 0.0)),
            )
            .show(ctx, |ui| self.sidebar(ui));

        egui::CentralPanel::default()
            .frame(
                egui::Frame::none()
                    .fill(BG)
                    .inner_margin(egui::Margin::symmetric(20.0, 8.0)),
            )
            .show(ctx, |ui| self.main_area(ui));

        self.dialog(ctx);
        self.apply();
    }
}

fn make_texture(ctx: &egui::Context, name: &str, bytes: &[u8]) -> Option<egui::TextureHandle> {
    let img = image::load_from_memory(bytes).ok()?.to_rgba8();
    let size = [img.width() as usize, img.height() as usize];
    let color = egui::ColorImage::from_rgba_unmultiplied(size, &img.into_raw());
    Some(ctx.load_texture(name, color, egui::TextureOptions::LINEAR))
}

fn load_lib() -> (Vec<Track>, Vec<(String, Vec<String>)>) {
    let data = match fs::read_to_string(index_path()) {
        Ok(s) => s,
        Err(_) => return (Vec::new(), Vec::new()),
    };
    let v: Value = match serde_json::from_str(&data) {
        Ok(v) => v,
        Err(_) => return (Vec::new(), Vec::new()),
    };
    let (songs_v, pls_v) = if v.is_array() {
        (v.clone(), Value::Object(Default::default()))
    } else {
        (
            v.get("songs").cloned().unwrap_or(json!([])),
            v.get("playlists").cloned().unwrap_or(json!({})),
        )
    };
    let songs: Vec<Track> = serde_json::from_value::<Vec<Track>>(songs_v)
        .unwrap_or_default()
        .into_iter()
        .filter(|t| Path::new(&t.file).exists())
        .collect();
    let ids: HashSet<String> = songs.iter().map(|t| t.id.clone()).collect();
    let mut pls = Vec::new();
    if let Value::Object(map) = pls_v {
        for (name, val) in map {
            let list: Vec<String> = serde_json::from_value(val).unwrap_or_default();
            let list = list.into_iter().filter(|i| ids.contains(i)).collect();
            pls.push((name, list));
        }
    }
    (songs, pls)
}

fn pseudo_rand() -> u64 {
    use std::time::{SystemTime, UNIX_EPOCH};
    let n = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.subsec_nanos() as u64 + d.as_secs())
        .unwrap_or(0);
    // malý xorshift, aby dvě volání v jedné ms nedala stejné číslo
    let mut x = n ^ 0x9e37_79b9_7f4a_7c15;
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    x
}

fn main() -> eframe::Result<()> {
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_inner_size([1200.0, 760.0])
            .with_title("YT Library Player"),
        ..Default::default()
    };
    eframe::run_native(
        "YT Library Player",
        options,
        Box::new(|cc| Ok(Box::new(App::new(cc)))),
    )
}
