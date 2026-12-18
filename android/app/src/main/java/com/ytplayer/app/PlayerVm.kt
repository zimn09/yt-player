package com.ytplayer.app

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import java.io.File
import java.net.URLDecoder
import kotlin.random.Random

/** Stav obrazovky. UI kresli jen z tohoto objektu. */
data class Ui(
    val songs: List<Song> = emptyList(),
    val playlists: Map<String, List<String>> = emptyMap(),
    val tracks: List<Song> = emptyList(),
    val mode: String = "lib",          // lib / pl / yt
    val section: String? = null,       // nazev playlistu
    val kind: String = "KNIHOVNA",
    val title: String = "Knihovna",
    val status: String = "",
    val currentId: String? = null,
    val playing: Boolean = false,
    val position: Long = 0,
    val duration: Long = 0,
    val progress: Map<String, Float> = emptyMap(),
    val shuffle: Boolean = false,
    val loop: Boolean = false,
    val volume: Float = 0.6f,
    val focusOpen: Boolean = false,
    val visMode: Boolean = false,
    val lyrics: LyricResult? = null,
    val lyricIndex: Int = -1,
    val focusCfg: FocusCfg = FocusCfg(),
    val toast: String = "",
    val toastSeq: Int = 0,
    val searchText: String = "",
)

class PlayerVm(app: Application) : AndroidViewModel(app) {

    private val _ui = MutableStateFlow(Ui())
    val ui: StateFlow<Ui> = _ui.asStateFlow()

    val player: ExoPlayer = ExoPlayer.Builder(app).build()
    val vis = VisEngine()

    private var plays: Map<String, Int> = emptyMap()
    private var history: MutableList<String> = ArrayList()
    private var req = 0
    private var pendingPlay: String? = null
    private var downloading = HashSet<String>()
    private var want = HashMap<String, MutableSet<String>>()
    private var knownLyrics = HashMap<String, LyricResult>()

    init {
        Store.init(app)
        val (lib, pls) = Store.loadLibrary()
        plays = Store.loadPlays()
        _ui.update {
            it.copy(
                songs = lib,
                playlists = pls,
                tracks = lib,
                focusCfg = Store.loadFocus(),
                status = if (lib.isEmpty()) "Knihovna je prázdná. Najdi skladbu a klepni na ni." else "${lib.size} skladeb",
            )
        }
        player.volume = 0.6f
        player.addListener(object : Player.Listener {
            override fun onIsPlayingChanged(isPlaying: Boolean) {
                _ui.update { s -> s.copy(playing = isPlaying) }
                if (isPlaying) vis.attach(player.audioSessionId)
            }

            override fun onPlaybackStateChanged(state: Int) {
                if (state == Player.STATE_READY) {
                    _ui.update { s -> s.copy(duration = player.duration.coerceAtLeast(0)) }
                }
                if (state == Player.STATE_ENDED) onEnded()
            }
        })
        viewModelScope.launch {
            while (isActive) {
                if (player.isPlaying) {
                    val pos = player.currentPosition
                    _ui.update { s ->
                        s.copy(
                            position = pos,
                            duration = player.duration.coerceAtLeast(0),
                            lyricIndex = lyricIndexAt(pos, s.lyrics),
                        )
                    }
                    vis.attach(player.audioSessionId)
                }
                delay(140)
            }
        }
    }

    override fun onCleared() {
        super.onCleared()
        vis.detach()
        player.release()
    }

    // ------------------------------------------------------------ pomocne
    private fun flash(text: String) {
        _ui.update { it.copy(toast = text, toastSeq = it.toastSeq + 1) }
    }

    private fun saveLib(songs: List<Song>, playlists: Map<String, List<String>>) {
        Store.saveLibrary(songs, playlists)
    }

    private fun findSong(id: String): Song? = _ui.value.songs.firstOrNull { it.id == id }

    private fun decorate(t: Song): Song {
        val e = findSong(t.id) ?: return t
        return t.copy(file = e.file)
    }

    private fun rowOf(id: String?): Int {
        if (id == null) return -1
        return _ui.value.tracks.indexOfFirst { it.id == id }
    }

    private fun lyricIndexAt(pos: Long, res: LyricResult?): Int {
        if (res == null || res.status != "synced") return -1
        var idx = -1
        for (i in res.lines.indices) {
            if (res.lines[i].ms <= pos + 150) idx = i else break
        }
        return idx
    }

    private fun statusOf(t: Song): String {
        val ui = _ui.value
        if (t.file.isNotEmpty() && File(t.file).exists()) return "✓ Knihovna"
        val p = ui.progress[t.id]
        if (p != null) return "Stahuji ${p.toInt()} %"
        return ""
    }

    // ------------------------------------------------------------ seznamy
    fun reloadView() {
        val ui = _ui.value
        val tracks = when (ui.mode) {
            "lib" -> ui.songs
            "pl" -> (ui.playlists[ui.section] ?: emptyList()).mapNotNull { id -> ui.songs.firstOrNull { it.id == id } }
            else -> ui.tracks
        }
        _ui.update { it.copy(tracks = tracks) }
    }

    fun openLibrary() {
        req++
        _ui.update {
            it.copy(
                mode = "lib", section = null, kind = "Knihovna", title = "Knihovna",
                status = if (it.songs.isEmpty()) "Knihovna je prázdná. Najdi skladbu a klepni na ni."
                else "${it.songs.size} skladeb",
            )
        }
        reloadView()
    }

    fun openPlaylist(name: String) {
        req++
        _ui.update {
            it.copy(
                mode = "pl", section = name, kind = "Playlist", title = name,
                status = "Playlist se načítá…",
            )
        }
        reloadView()
        val n = _ui.value.tracks.size
        _ui.update {
            it.copy(status = if (n > 0) "Playlist · $n skladeb" else "Playlist je prázdný. Podrž skladbu a přidej ji sem.")
        }
    }

    fun openDiscover() {
        val ui = _ui.value
        val seeds = discoverSeeds()
        req++
        if (seeds.isEmpty()) {
            _ui.update {
                it.copy(
                    mode = "yt", section = null, kind = "Objevovat", title = "Objevovat",
                    tracks = emptyList(), status = "Knihovna je prázdná. Přidej pár skladeb a pak ti ukážu podobné.",
                )
            }
            return
        }
        _ui.update {
            it.copy(
                mode = "yt", section = null, kind = "Objevovat", title = "Podobné tvému poslechu",
                tracks = emptyList(), status = "Hledám skladby podobné: ${seeds.joinToString(", ")}…",
            )
        }
        val queries = ArrayList<String>()
        for (a in seeds) {
            queries.add("$a songs")
            queries.add("$a mix")
        }
        if (seeds.size == 1) queries.add("songs like ${seeds[0]}")
        runSearch(queries, discover = true)
        if (ui.songs.isEmpty()) return
    }

    private fun discoverSeeds(): List<String> {
        val heard = HashMap<String, Int>()
        for ((id, n) in plays) {
            val e = findSong(id) ?: continue
            if (e.artist.isNotBlank()) heard[e.artist] = (heard[e.artist] ?: 0) + n
        }
        if (heard.isEmpty()) {
            for (e in _ui.value.songs) {
                if (e.artist.isNotBlank()) heard[e.artist] = (heard[e.artist] ?: 0) + 1
            }
        }
        return heard.entries.sortedByDescending { it.value }.take(3).map { it.key }
    }

    fun search(text: String) {
        val q = text.trim()
        if (q.isEmpty()) return
        _ui.update { it.copy(searchText = q) }
        // dva dotazy staci a hledani je rychlejsi
        val queries = if (q.startsWith("http")) listOf(q)
        else listOf(q, "$q official audio")
        req++
        _ui.update {
            it.copy(
                mode = "yt", section = null, kind = "YouTube", title = "Hledání: $q",
                tracks = emptyList(), status = "Hledám na YouTube…",
            )
        }
        runSearch(queries, discover = false)
    }

    private fun runSearch(queries: List<String>, discover: Boolean) {
        val token = req
        viewModelScope.launch {
            val res = withContext(Dispatchers.IO) {
                try {
                    Result.success(Yt.searchMany(queries))
                } catch (e: Exception) {
                    Result.failure(e)
                }
            }
            if (token != req) return@launch
            res.onSuccess { found ->
                var tracks = found.map { decorate(it) }
                if (discover) {
                    val have = _ui.value.songs.map { it.id }.toSet()
                    tracks = tracks.filter { it.id !in have }
                }
                _ui.update { s ->
                    s.copy(
                        tracks = tracks,
                        status = if (discover) "${tracks.size} podobných skladeb · klepni = stáhnout a přehrát"
                        else "${tracks.size} výsledků · klepni = stáhnout a přehrát",
                    )
                }
            }.onFailure { e ->
                _ui.update {
                    it.copy(status = "Chyba hledání (${e.javaClass.simpleName}): ${e.message ?: "neznámá chyba"}")
                }
            }
        }
    }

    // ------------------------------------------------------------ prehravani
    private fun notePlay(id: String) {
        val n = (plays[id] ?: 0) + 1
        plays = plays + (id to n)
        Store.savePlays(plays)
    }

    fun play(index: Int) {
        val ui = _ui.value
        if (index < 0 || index >= ui.tracks.size) return
        val t = ui.tracks[index]
        notePlay(t.id)
        if (history.lastOrNull() != t.id) history.add(t.id)
        _ui.update {
            it.copy(
                currentId = t.id, position = 0, lyricIndex = -1,
                lyrics = knownLyrics[t.id], status = "",
            )
        }
        loadLyrics(t)
        player.stop()
        val f = File(t.file)
        if (t.file.isNotEmpty() && f.exists()) {
            startFile(f)
        } else {
            _ui.update { it.copy(status = "Stahuji: ${t.title}…") }
            download(t, playAfter = true)
        }
    }

    private fun startFile(f: File) {
        player.setMediaItem(MediaItem.fromUri(f.toUri()))
        player.prepare()
        player.play()
        vis.attach(player.audioSessionId)
    }

    private fun File.toUri(): String = android.net.Uri.fromFile(this).toString()

    fun toggle() {
        val ui = _ui.value
        if (ui.currentId == null) {
            val idx = if (ui.tracks.isEmpty()) -1 else 0
            if (idx >= 0) play(idx) else flash("Nic k přehrání")
            return
        }
        if (player.isPlaying) {
            player.pause()
            flash("Pauza")
        } else {
            player.play()
            flash("Přehrát")
        }
    }

    fun stop() {
        player.stop()
        player.clearMediaItems()
        _ui.update { it.copy(position = 0, playing = false, lyricIndex = -1) }
    }

    private fun onEnded() {
        if (_ui.value.loop && _ui.value.currentId != null) {
            player.seekTo(0)
            player.play()
            _ui.update { it.copy(lyricIndex = -1) }
        } else {
            next()
        }
    }

    fun next() {
        val ui = _ui.value
        if (ui.tracks.isEmpty()) return
        flash("Další")
        if (ui.shuffle) {
            val seen = history.toSet()
            var pool = ui.tracks.indices.filter { ui.tracks[it].id !in seen }
            if (pool.isEmpty()) {
                history.clear()
                ui.currentId?.let { history.add(it) }
                pool = ui.tracks.indices.filter { ui.tracks[it].id != ui.currentId }
                if (pool.isEmpty()) pool = listOf(0)
            }
            play(pool[Random.nextInt(pool.size)])
        } else {
            val cur = rowOf(ui.currentId)
            play(((if (cur < 0) 0 else cur) + 1) % ui.tracks.size)
        }
    }

    fun prev() {
        val ui = _ui.value
        if (ui.tracks.isEmpty()) return
        flash("Předchozí")
        if (player.currentPosition > 3000) {
            player.seekTo(0)
            _ui.update { it.copy(lyricIndex = -1) }
        } else if (ui.shuffle && history.size > 1) {
            history.removeAt(history.size - 1)
            val prevId = history.removeAt(history.size - 1)
            val i = rowOf(prevId)
            play(if (i >= 0) i else 0)
        } else {
            val cur = rowOf(ui.currentId)
            play(((if (cur < 0) 0 else cur) - 1 + ui.tracks.size) % ui.tracks.size)
        }
    }

    fun playAll(shuffle: Boolean) {
        val tracks = _ui.value.tracks
        if (tracks.isEmpty()) return
        setShuffle(shuffle)
        history.clear()
        play(if (shuffle) Random.nextInt(tracks.size) else 0)
    }

    fun seekTo(ms: Long) {
        player.seekTo(ms.coerceAtLeast(0))
        _ui.update { it.copy(position = ms, lyricIndex = lyricIndexAt(ms, it.lyrics)) }
    }

    fun setVolume(v: Float) {
        player.volume = v.coerceIn(0f, 1f)
        _ui.update { it.copy(volume = v) }
    }

    fun toggleLoop() {
        val on = !_ui.value.loop
        _ui.update { it.copy(loop = on) }
        flash(if (on) "∞ Smyčka" else "∞ Smyčka vypnuta")
    }

    fun setShuffle(on: Boolean) {
        _ui.update { it.copy(shuffle = on) }
        flash(if (on) "Náhodně" else "Po sobě")
    }

    fun toggleShuffle() = setShuffle(!_ui.value.shuffle)

    // ------------------------------------------------------------ stahovani
    fun download(t: Song, playAfter: Boolean = false) {
        if (downloading.contains(t.id)) {
            if (playAfter) pendingPlay = t.id
            return
        }
        downloading.add(t.id)
        if (playAfter) pendingPlay = t.id
        _ui.update { it.copy(progress = it.progress + (t.id to 0f)) }
        viewModelScope.launch {
            val res = withContext(Dispatchers.IO) {
                try {
                    Result.success(Yt.download(t.id) { pct ->
                        _ui.update { s -> s.copy(progress = s.progress + (t.id to pct)) }
                    })
                } catch (e: Exception) {
                    Result.failure(e)
                }
            }
            downloading.remove(t.id)
            res.onSuccess { e ->
                val song = e.copy(
                    title = if (e.title.isNotBlank()) e.title else t.title,
                    artist = if (e.artist.isNotBlank()) e.artist else t.artist,
                    dur = if (e.dur > 0) e.dur else t.dur,
                )
                finishDownload(song)
            }.onFailure { err ->
                _ui.update { s ->
                    s.copy(
                        progress = s.progress - t.id,
                        status = "Stažení selhalo: ${err.message ?: "neznámá chyba"}",
                    )
                }
                pendingPlay = null
            }
        }
    }

    private fun finishDownload(song: Song) {
        val ui = _ui.value
        val songs = listOf(song) + ui.songs.filter { it.id != song.id }
        val playlists = ui.playlists.mapValues { (name, ids) ->
            val extra = want[song.id]
            if (extra != null && name in extra && song.id !in ids) ids + song.id else ids
        }
        saveLib(songs, playlists)
        _ui.update { s ->
            s.copy(
                songs = songs, playlists = playlists, progress = s.progress - song.id,
                status = "Staženo: ${song.title}",
                tracks = s.tracks.map { if (it.id == song.id) it.copy(file = song.file) else it },
            )
        }
        reloadView()
        want.remove(song.id)
        if (pendingPlay == song.id) {
            pendingPlay = null
            _ui.update { it.copy(currentId = song.id) }
            startFile(File(song.file))
        }
    }

    // ------------------------------------------------------------ playlisty
    fun newPlaylist(name: String) {
        val n = name.trim()
        if (n.isEmpty() || _ui.value.playlists.containsKey(n)) return
        val pls = _ui.value.playlists + (n to emptyList<String>())
        _ui.update { it.copy(playlists = pls) }
        saveLib(_ui.value.songs, pls)
        openPlaylist(n)
    }

    fun renamePlaylist(old: String, new: String) {
        val n = new.trim()
        if (n.isEmpty() || n == old || _ui.value.playlists.containsKey(n)) return
        val pls = LinkedHashMap<String, List<String>>()
        for ((k, v) in _ui.value.playlists) pls[if (k == old) n else k] = v
        _ui.update { s ->
            s.copy(
                playlists = pls,
                section = if (s.section == old) n else s.section,
                title = if (s.section == old) n else s.title,
            )
        }
        saveLib(_ui.value.songs, pls)
    }

    fun deletePlaylist(name: String) {
        val pls = _ui.value.playlists - name
        _ui.update { it.copy(playlists = pls) }
        saveLib(_ui.value.songs, pls)
        if (_ui.value.section == name) openLibrary() else reloadView()
    }

    fun addToPlaylist(name: String, t: Song) {
        val ui = _ui.value
        val e = findSong(t.id)
        if (e != null && e.file.isNotEmpty() && File(e.file).exists()) {
            val ids = ui.playlists[name] ?: emptyList()
            if (t.id !in ids) {
                val pls = ui.playlists + (name to (ids + t.id))
                _ui.update { it.copy(playlists = pls) }
                saveLib(ui.songs, pls)
            }
            if (ui.mode == "pl" && ui.section == name) reloadView()
            _ui.update { it.copy(status = "Přidáno do playlistu $name") }
        } else {
            val set = want.getOrPut(t.id) { HashSet() }
            set.add(name)
            _ui.update { it.copy(status = "Stahuji a přidám do playlistu $name…") }
            download(t)
        }
    }

    fun removeFromPlaylist(name: String, id: String) {
        val ui = _ui.value
        val pls = ui.playlists + (name to (ui.playlists[name] ?: emptyList()).filter { it != id })
        _ui.update { it.copy(playlists = pls) }
        saveLib(ui.songs, pls)
        reloadView()
    }

    fun moveInPlaylist(id: String, delta: Int) {
        val ui = _ui.value
        val name = ui.section ?: return
        val ids = (ui.playlists[name] ?: return).toMutableList()
        val i = ids.indexOf(id)
        if (i < 0) return
        val j = i + delta
        if (j < 0 || j >= ids.size) return
        val tmp = ids[i]
        ids[i] = ids[j]
        ids[j] = tmp
        val pls = ui.playlists + (name to ids)
        _ui.update { it.copy(playlists = pls) }
        saveLib(ui.songs, pls)
        reloadView()
    }

    fun deleteSong(id: String) {
        val ui = _ui.value
        val e = findSong(id) ?: return
        if (ui.currentId == id) {
            stop()
            _ui.update { it.copy(currentId = null, lyrics = null) }
        }
        try {
            if (e.file.isNotEmpty()) File(e.file).delete()
        } catch (ex: Exception) {
            // soubor uz neexistuje
        }
        val songs = ui.songs.filter { it.id != id }
        val pls = ui.playlists.mapValues { (_, ids) -> ids.filter { it != id } }
        _ui.update {
            it.copy(
                songs = songs, playlists = pls, status = "Smazáno z knihovny",
                tracks = if (it.mode == "yt") it.tracks.map { t -> if (t.id == id) t.copy(file = "") else t } else it.tracks,
            )
        }
        saveLib(songs, pls)
        reloadView()
    }

    // ------------------------------------------------------------ text a rezim
    fun loadLyrics(t: Song) {
        knownLyrics[t.id]?.let { res ->
            _ui.update { it.copy(lyrics = res, lyricIndex = -1) }
            return
        }
        _ui.update { it.copy(lyrics = LyricResult(status = "loading"), lyricIndex = -1) }
        viewModelScope.launch {
            val res = withContext(Dispatchers.IO) {
                try {
                    LyricsApi.fetch(t)
                } catch (e: Exception) {
                    LyricResult(status = "none")
                }
            }
            knownLyrics[t.id] = res
            if (_ui.value.currentId == t.id) {
                _ui.update { s -> s.copy(lyrics = res, lyricIndex = lyricIndexAt(s.position, res)) }
            }
        }
    }

    fun openFocus(showVis: Boolean) {
        _ui.update { it.copy(focusOpen = true, visMode = showVis) }
        vis.attach(player.audioSessionId)
    }

    fun closeFocus() {
        _ui.update { it.copy(focusOpen = false, visMode = false) }
    }

    fun toggleVisMode() {
        _ui.update { it.copy(visMode = !it.visMode) }
    }

    fun setFocusCfg(cfg: FocusCfg) {
        Store.saveFocus(cfg)
        _ui.update { it.copy(focusCfg = cfg) }
    }

    /** Uroven sloupcu vizualizeru pro kresleni. */
    fun levels(): FloatArray = vis.levels(_ui.value.playing)
}
