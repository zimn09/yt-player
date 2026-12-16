package com.ytplayer.app

import android.content.Context
import kotlinx.serialization.json.Json
import java.io.File

/** Soubory aplikace: library.json, plays.json, focus.json, covers/, lyrics/. */
object Store {
    lateinit var root: File
        private set

    val covers: File get() = File(root, "covers")
    val lyrics: File get() = File(root, "lyrics")
    val index: File get() = File(root, "library.json")
    val playsFile: File get() = File(root, "plays.json")
    val focusFile: File get() = File(root, "focus.json")

    val json = Json {
        ignoreUnknownKeys = true
        isLenient = true
        prettyPrint = true
        encodeDefaults = true
        explicitNulls = false
    }

    fun init(ctx: Context) {
        root = ctx.filesDir
        root.mkdirs()
        covers.mkdirs()
        lyrics.mkdirs()
    }

    fun readText(f: File): String? = try {
        if (f.exists()) f.readText(Charsets.UTF_8) else null
    } catch (e: Exception) {
        null
    }

    fun writeText(f: File, text: String) {
        try {
            f.parentFile?.mkdirs()
            f.writeText(text, Charsets.UTF_8)
        } catch (e: Exception) {
            // zapis se nepovedl, aplikace jede dal
        }
    }

    fun loadLibrary(): Pair<List<Song>, Map<String, List<String>>> {
        val raw = readText(index) ?: return emptyList<Song>() to emptyMap()
        return try {
            val data = json.decodeFromString<LibFile>(raw)
            // na telefonu musi soubory existovat
            val songs = data.songs.filter { it.file.isNotEmpty() && File(it.file).exists() }
            val ids = songs.map { it.id }.toSet()
            songs to data.playlists.mapValues { e -> e.value.filter { it in ids } }
        } catch (e: Exception) {
            emptyList<Song>() to emptyMap()
        }
    }

    fun saveLibrary(songs: List<Song>, playlists: Map<String, List<String>>) {
        writeText(index, json.encodeToString(LibFile(songs, playlists)))
    }

    fun loadPlays(): Map<String, Int> {
        val raw = readText(playsFile) ?: return emptyMap()
        return try {
            json.decodeFromString<Map<String, Int>>(raw)
        } catch (e: Exception) {
            emptyMap()
        }
    }

    fun savePlays(plays: Map<String, Int>) {
        writeText(playsFile, json.encodeToString(plays))
    }

    fun loadFocus(): FocusCfg {
        val raw = readText(focusFile) ?: return FocusCfg()
        val cfg = try {
            json.decodeFromString<FocusCfg>(raw)
        } catch (e: Exception) {
            return FocusCfg()
        }
        val bg = if (GRADIENTS.containsKey(cfg.bg)) cfg.bg else "Fialová noc"
        val style = if (cfg.style in TEXT_STYLES) cfg.style else TEXT_STYLES[0]
        return cfg.copy(bg = bg, style = style)
    }

    fun saveFocus(cfg: FocusCfg) {
        writeText(focusFile, json.encodeToString(cfg))
    }

    fun coverFile(id: String) = File(covers, "$id.jpg")

    fun songFile(id: String, ext: String) = File(root, "$id.$ext")
}
