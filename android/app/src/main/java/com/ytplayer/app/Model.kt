package com.ytplayer.app

import kotlinx.serialization.Serializable

/** Jedna skladba. Stejne nazvy poli jako library.json z Python verze. */
@Serializable
data class Song(
    val id: String,
    val title: String = "",
    val artist: String = "",
    val dur: Int = 0,
    val cover: String = "",
    val file: String = "",
)

@Serializable
data class LibFile(
    val songs: List<Song> = emptyList(),
    val playlists: Map<String, List<String>> = emptyMap(),
)

/** Nastaveni textoveho (karaoke) rezimu. Uklada se do focus.json. */
@Serializable
data class FocusCfg(
    val font: String = "",
    val weight: Int = 700,
    val italic: Boolean = false,
    val color: String = "#ffffff",
    val bg: String = "Fialová noc",
    val size: Int = 100,
    val style: String = "Více řádků",
)

@Serializable
data class LrcLine(val ms: Long, val text: String)

/** Vysledek hledani textu: status = synced / plain / instrumental / none. */
@Serializable
data class LyricResult(
    val status: String = "none",
    val lines: List<LrcLine> = emptyList(),
    val plain: String = "",
)

/** Sekce v levnem menu: hledaci dotazy pro karty jako Pop, Rock... */
val SECTIONS: List<Pair<String, List<String>>> = listOf(
    "Domů" to listOf("top hits 2026", "top songs this week", "new music official video"),
    "Pop" to listOf("pop hits", "best pop songs", "new pop songs 2026"),
    "Rock" to listOf("rock hits", "classic rock songs", "new rock songs 2026"),
    "Hip-hop" to listOf("hip hop hits", "rap songs", "new rap songs 2026"),
    "Electronic" to listOf("electronic dance hits", "edm songs", "house music official"),
    "Alternative" to listOf("alternative hits", "indie songs", "alternative rock songs"),
    "R&B / Soul" to listOf("r&b hits", "soul songs", "new r&b songs"),
    "Country" to listOf("country hits", "country songs", "new country songs"),
    "Reggae" to listOf("reggae hits", "reggae songs", "dancehall hits"),
    "Latin" to listOf("latin hits", "reggaeton songs", "spanish pop songs"),
    "K-pop" to listOf("kpop hits", "kpop songs", "new kpop music video"),
    "Jazz" to listOf("jazz songs", "smooth jazz tracks", "jazz classics"),
    "Classical" to listOf("classical music piece", "piano classical", "orchestral classical"),
    "Metal" to listOf("metal hits", "heavy metal songs", "thrash metal songs", "Metallica songs", "Megadeth songs", "Pantera songs"),
    "Ambient" to listOf("ambient music", "chill ambient", "ambient electronic"),
    "Lo-Fi" to listOf("lofi hip hop song", "lofi beats track", "chill lofi"),
    "80. léta" to listOf("80s hits", "80s songs", "80s pop rock"),
    "90. léta" to listOf("90s hits", "90s songs", "90s rock"),
    "2000s" to listOf("2000s hits", "2000s songs", "2000s pop rock"),
    "České hity" to listOf("česká hudba hity", "česká písnička", "čeští zpěváci hity"),
    "Český a slovenský rap" to listOf("český rap", "slovenský rap", "cz sk rap hity"),
)

/** Barvy pozadi (stejne jako GRADIENTS v Python verzi). */
val GRADIENTS: Map<String, List<IntArray>> = mapOf(
    "Fialová noc" to listOf(intArrayOf(24, 22, 30), intArrayOf(20, 19, 26), intArrayOf(14, 14, 18)),
    "Modrá noc" to listOf(intArrayOf(20, 24, 32), intArrayOf(16, 19, 26), intArrayOf(12, 13, 16)),
    "Černá" to listOf(intArrayOf(20, 20, 21), intArrayOf(17, 17, 18), intArrayOf(13, 13, 14)),
    "Růžová" to listOf(intArrayOf(28, 22, 26), intArrayOf(21, 18, 22), intArrayOf(14, 13, 15)),
    "Zelená" to listOf(intArrayOf(20, 26, 24), intArrayOf(16, 21, 20), intArrayOf(12, 14, 14)),
)

val TEXT_STYLES = listOf("Více řádků", "Dva řádky", "Jeden řádek")

val TEXT_COLORS = listOf(
    "Bílá" to "#ffffff",
    "Zelená" to "#5aa87f",
    "Fialová" to "#b6a6ff",
    "Žlutá" to "#ffd166",
    "Růžová" to "#ff7ab6",
)

val WEIGHTS = listOf("Normální" to 400, "Polotučné" to 600, "Tučné" to 700, "Černé" to 900)

/** Filtr nazvu, ktere nejsou jedna skladba (playlisty, megamixy...). */
val BAD_TITLE = Regex(
    "playlist|megamix|mixtape|compilation|full album|non[- ]?stop|best of|top\\s?\\d+|\\b\\d+\\s*(hours?|hrs?)\\b|\\bhour\\b",
    RegexOption.IGNORE_CASE,
)

fun fmt(ms: Long): String {
    val s = (ms / 1000).coerceAtLeast(0)
    return "${s / 60}:${(s % 60).toString().padStart(2, '0')}"
}

/** Odstrani zavorky typu (Official Music Video) [4K] z nazvu. */
fun cleanTitle(s: String): String =
    s.replace(Regex("[(\\[{][^)\\]}]*[)\\]}]"), " ")
        .replace(Regex("\\s+"), " ")
        .trim(' ', '-', '–', '—', '|')

/** Z nazvu kanalu udela jmeno interpreta. */
fun artistOf(s: String): String =
    s.replace(Regex("\\s*-\\s*topic$", RegexOption.IGNORE_CASE), "")
        .replace(Regex("\\s*(vevo|official|music|records|channel)$", RegexOption.IGNORE_CASE), "")
        .trim(' ', '-', '–', '—', '|')

/** Klic pro porovnani nazvu (bez zavorek, bez interpunkce). */
fun normKey(v: String): String =
    v.lowercase()
        .replace(Regex("[(\\[].*?[)\\]]"), "")
        .replace(Regex("\\W+"), "")
