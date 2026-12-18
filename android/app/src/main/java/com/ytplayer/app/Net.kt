package com.ytplayer.app

import android.util.Log
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.longOrNull
import org.schabi.newpipe.extractor.MediaFormat
import org.schabi.newpipe.extractor.NewPipe
import org.schabi.newpipe.extractor.ServiceList
import org.schabi.newpipe.extractor.downloader.Downloader
import org.schabi.newpipe.extractor.downloader.Request
import org.schabi.newpipe.extractor.downloader.Response
import org.schabi.newpipe.extractor.search.SearchExtractor
import org.schabi.newpipe.extractor.stream.AudioStream
import org.schabi.newpipe.extractor.stream.StreamInfo
import org.schabi.newpipe.extractor.stream.StreamInfoItem
import org.schabi.newpipe.extractor.services.youtube.YoutubeParsingHelper
import java.io.File
import java.io.IOException
import java.io.RandomAccessFile
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.util.Collections
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicLong

/** HTTP pro NewPipe (hledani a stazeni zvuku z YouTube). */
class HttpDownloader : Downloader() {
    // cookies z odpovedi YouTube (souhlas, region) - bez nich vraci YouTube jinou stranku
    private val cookies = HashMap<String, String>()

    private fun cookieHeader(): String? {
        synchronized(cookies) {
            if (cookies.isEmpty()) return null
            return cookies.entries.joinToString("; ") { "${it.key}=${it.value}" }
        }
    }

    private fun saveCookies(headers: Map<String, List<String>>) {
        synchronized(cookies) {
            for ((k, v) in headers) {
                if (!k.equals("Set-Cookie", ignoreCase = true)) continue
                for (line in v) {
                    val pair = line.substringBefore(';')
                    val name = pair.substringBefore('=', "").trim()
                    val value = pair.substringAfter('=', "").trim()
                    if (name.isNotEmpty() && value.isNotEmpty()) cookies[name] = value
                }
            }
        }
    }

    private fun open(url: String): HttpURLConnection {
        val c = (URL(url).openConnection() as HttpURLConnection)
        c.connectTimeout = 20000
        c.readTimeout = 30000
        c.instanceFollowRedirects = false
        return c
    }

    override fun execute(request: Request): Response {
        var url = request.url()
        var method = request.httpMethod()
        var data = request.dataToSend()
        var hops = 0
        while (true) {
            val conn = open(url)
            conn.requestMethod = method
            request.headers().forEach { (k, v) -> conn.setRequestProperty(k, v.joinToString(",")) }
            if (conn.getRequestProperty("User-Agent") == null) conn.setRequestProperty("User-Agent", Yt.UA)
            if (conn.getRequestProperty("Accept-Language") == null) {
                conn.setRequestProperty("Accept-Language", "cs-CZ,cs;q=0.9,en;q=0.8")
            }
            cookieHeader()?.let { conn.setRequestProperty("Cookie", it) }
            if (data != null && data.isNotEmpty()) {
                conn.doOutput = true
                conn.setFixedLengthStreamingMode(data.size)
                conn.outputStream.use { it.write(data) }
            }
            val code = conn.responseCode
            val headers = HashMap<String, List<String>>()
            conn.headerFields.forEach { (k, v) -> if (k != null && v != null) headers[k] = v }
            saveCookies(headers)
            // presmerovani resime sami, Android ho u POST neumi
            val location = conn.getHeaderField("Location")
            if (code in 300..399 && !location.isNullOrEmpty() && hops < 5) {
                conn.disconnect()
                hops++
                url = URL(URL(url), location).toString()
                if (code != 307 && code != 308) {
                    method = "GET"
                    data = null
                }
                continue
            }
            val stream = if (code >= 400) conn.errorStream else conn.inputStream
            val body = stream?.bufferedReader()?.use { it.readText() } ?: ""
            if (code >= 400) {
                Log.w("YTPlayer", "HTTP $code pro $url")
                Log.w("YTPlayer", "odpoved: ${body.take(200)}")
            } else if (body.length < 3000) {
                // kratka odpoved = pravdepodobne presmerovani na souhlas nebo blokace
                Log.w("YTPlayer", "kratka odpoved (${body.length} B) pro $url")
            }
            return Response(code, conn.responseMessage ?: "", headers, body, url)
        }
    }
}

object Yt {
    private var ready = false

    @Synchronized
    fun init() {
        if (ready) return
        NewPipe.init(HttpDownloader())
        // v EU je potreba prijmout souhlas s cookies, jinak YouTube vrati prazdnou stranku
        try {
            YoutubeParsingHelper.setConsentAccepted(true)
        } catch (e: Throwable) {
            Log.w(TAG, "nastaveni souhlasu selhalo", e)
        }
        ready = true
    }

    /** Hleda skladby na YouTube. Vraci jen kratke samostatne skladby. */
    fun search(query: String, limit: Int = 60): List<Song> {
        init()
        val service = ServiceList.YouTube
        val handler = service.searchQHFactory.fromQuery(query)
        val ext: SearchExtractor = service.getSearchExtractor(handler)
        ext.fetchPage()
        val out = ArrayList<Song>()
        for (item in ext.initialPage.items) {
            if (item !is StreamInfoItem) continue
            if (out.size >= limit) break
            val id = item.url.substringAfter("v=", "").substringBefore("&")
            if (id.isEmpty()) continue
            val title = item.name ?: continue
            val dur = item.duration.toInt()
            val single = query.startsWith("http")
            if (!single && (dur < 60 || dur > 600)) continue
            if (!single && BAD_TITLE.containsMatchIn(title)) continue
            out.add(
                Song(
                    id = id,
                    title = title,
                    artist = item.uploaderName ?: "",
                    dur = if (dur > 0) dur else 0,
                    cover = "https://i.ytimg.com/vi/$id/mqdefault.jpg",
                )
            )
        }
        return out
    }

    /** Vice dotazu najednou, vysledky prolozene a bez duplikatu. */
    fun searchMany(queries: List<String>): List<Song> {
        var firstError: Exception? = null
        val groups = ArrayList<List<Song>>()
        for (q in queries) {
            try {
                val g = search(q)
                if (g.isNotEmpty()) groups.add(g)
            } catch (e: Exception) {
                Log.w(TAG, "Hledani selhalo: $q", e)
                if (firstError == null) firstError = e
            }
        }
        // zadna odpoved a pritom chyba -> ukaz ji, at uzivatel vi, co se deje
        if (groups.isEmpty() && firstError != null) throw firstError
        val ids = HashSet<String>()
        val names = HashSet<String>()
        val out = ArrayList<Song>()
        var i = 0
        var added = true
        while (added) {
            added = false
            for (g in groups) {
                if (i >= g.size) continue
                added = true
                val t = g[i]
                val key = normKey(t.title) + "|" + normKey(t.artist)
                if (ids.add(t.id) && names.add(key)) out.add(t)
            }
            i++
        }
        return out
    }

    private fun pickAudio(info: StreamInfo): AudioStream? {
        val audio = info.audioStreams.filter { it.url != null }
        if (audio.isEmpty()) return null
        val m4a = audio.filter { it.format == MediaFormat.M4A }
        return (if (m4a.isNotEmpty()) m4a else audio).maxByOrNull { it.averageBitrate }
    }

    /** Stahne zvuk skladby do slozky aplikace. */
    fun download(id: String, onProgress: (Float) -> Unit): Song {
        init()
        val info = StreamInfo.getInfo(ServiceList.YouTube, "https://www.youtube.com/watch?v=$id")
        val audio = pickAudio(info) ?: throw IOException("Nenalezena zvukova stopa")
        val url = audio.url ?: throw IOException("Nenalezena zvukova stopa")
        val ext = if (audio.format == MediaFormat.M4A) "m4a" else "webm"
        val target = Store.songFile(id, ext)
        val tmp = File(target.absolutePath + ".part")
        try {
            downloadFast(url, tmp, onProgress)
        } catch (e: Exception) {
            if (tmp.exists()) tmp.delete()
            throw e
        }
        if (!tmp.exists() || tmp.length() == 0L) throw IOException("Stazeny soubor je prazdny")
        if (target.exists()) target.delete()
        if (!tmp.renameTo(target)) throw IOException("Soubor nelze ulozit")
        onProgress(100f)
        // obal
        var cover = "https://i.ytimg.com/vi/$id/mqdefault.jpg"
        try {
            val bytes = httpBytes(cover, 15000)
            val f = Store.coverFile(id)
            f.writeBytes(bytes)
            cover = f.absolutePath
        } catch (e: Exception) {
            // obal zustane jako odkaz
        }
        val dur = if (info.duration > 0) info.duration.toInt() else 0
        return Song(
            id = id,
            title = info.name ?: id,
            artist = info.uploaderName ?: "",
            dur = dur,
            cover = cover,
            file = target.absolutePath,
        )
    }

    /** Stahne soubor najednou (jednim spojenim). */
    private fun downloadSingle(url: String, tmp: File, onProgress: (Float) -> Unit) {
        val conn = openFile(url)
        val total = conn.contentLengthLong
        conn.inputStream.use { input ->
            tmp.outputStream().use { output ->
                val buf = ByteArray(64 * 1024)
                var done = 0L
                var last = 0f
                while (true) {
                    val n = input.read(buf)
                    if (n < 0) break
                    output.write(buf, 0, n)
                    done += n
                    if (total > 0) {
                        val pct = done * 100f / total
                        if (pct - last >= 1f || pct >= 100f) {
                            last = pct
                            onProgress(pct.coerceIn(0f, 100f))
                        }
                    }
                }
            }
        }
    }

    private fun openFile(url: String): HttpURLConnection {
        val conn = (URL(url).openConnection() as HttpURLConnection)
        conn.connectTimeout = 20000
        conn.readTimeout = 60000
        conn.setRequestProperty("User-Agent", UA)
        conn.setRequestProperty("Accept-Encoding", "identity")
        return conn
    }

    /** Stahne soubor po castech najednou (vice spojeni = vetsi rychlost). */
    private fun downloadFast(url: String, tmp: File, onProgress: (Float) -> Unit) {
        // zjisti velikost souboru a zda server umi rozsahy (Range)
        var total = -1L
        try {
            val probe = openFile(url)
            probe.setRequestProperty("Range", "bytes=0-0")
            if (probe.responseCode == 206) {
                val range = probe.getHeaderField("Content-Range") ?: ""
                total = range.substringAfterLast('/').trim().toLongOrNull() ?: -1L
            }
            probe.disconnect()
        } catch (e: Exception) {
            total = -1L
        }
        val parts = 8
        val minPart = 512L * 1024
        if (total < minPart * 2) {
            downloadSingle(url, tmp, onProgress)
            return
        }
        val n = minOf(parts.toLong(), (total + minPart - 1) / minPart).toInt()
        val partSize = (total + n - 1) / n
        val raf = RandomAccessFile(tmp, "rw")
        raf.setLength(total)
        val lock = Any()
        val done = AtomicLong(0)
        var lastPct = -1f
        val errors = Collections.synchronizedList(ArrayList<Throwable>())
        val pool = Executors.newFixedThreadPool(n)
        val latch = CountDownLatch(n)
        for (i in 0 until n) {
            val start = i * partSize
            val end = minOf(total - 1, start + partSize - 1)
            if (start > end) {
                latch.countDown()
                continue
            }
            pool.execute {
                try {
                    var attempt = 0
                    while (true) {
                        try {
                            val conn = openFile(url)
                            conn.setRequestProperty("Range", "bytes=$start-$end")
                            val code = conn.responseCode
                            if (code != 206) throw IOException("HTTP $code")
                            conn.inputStream.use { input ->
                                val buf = ByteArray(64 * 1024)
                                var pos = start
                                while (true) {
                                    val m = input.read(buf)
                                    if (m < 0) break
                                    if (pos + m > end + 1) throw IOException("Castec je delsi nez soubor")
                                    synchronized(lock) {
                                        raf.seek(pos)
                                        raf.write(buf, 0, m)
                                    }
                                    pos += m
                                    val d = done.addAndGet(m.toLong())
                                    val pct = (d * 100f / total).coerceIn(0f, 100f)
                                    val report = synchronized(lock) {
                                        if (pct - lastPct >= 1f || pct >= 100f) {
                                            lastPct = pct
                                            true
                                        } else false
                                    }
                                    if (report) onProgress(pct)
                                }
                                if (pos < end + 1) throw IOException("Castec je kratka")
                            }
                            conn.disconnect()
                            break
                        } catch (e: Exception) {
                            if (attempt++ >= 2) throw e
                            Thread.sleep(400L * attempt)
                        }
                    }
                } catch (e: Throwable) {
                    errors.add(e)
                } finally {
                    latch.countDown()
                }
            }
        }
        try {
            latch.await()
        } finally {
            pool.shutdownNow()
            raf.close()
        }
        val err = synchronized(errors) { errors.firstOrNull() }
        if (err != null) throw IOException(err.message ?: "Stazeni selhalo", err)
        onProgress(100f)
    }

    /** Stahne data z odkazu (obal, obrazek). */
    fun httpBytes(url: String, timeout: Int = 15000): ByteArray {
        val conn = (URL(url).openConnection() as HttpURLConnection)
        conn.connectTimeout = timeout
        conn.readTimeout = timeout
        conn.setRequestProperty("User-Agent", UA)
        return conn.inputStream.use { it.readBytes() }
    }

    const val TAG = "YTPlayer"
    // plny prohlizecovy UA - s kratkym UA vraci YouTube jinou stranku
    const val UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:131.0) Gecko/20100101 Firefox/131.0"
}

/** Texty písní z LRCLIB (zdarma, bez API klice). */
object LyricsApi {
    private const val BASE = "https://lrclib.net"
    private val json = Json { ignoreUnknownKeys = true; isLenient = true }

    private fun get(path: String, params: Map<String, String>): String {
        val query = params.entries.joinToString("&") {
            URLEncoder.encode(it.key, "UTF-8") + "=" + URLEncoder.encode(it.value, "UTF-8")
        }
        val conn = (URL("$BASE$path?$query").openConnection() as HttpURLConnection)
        conn.connectTimeout = 15000
        conn.readTimeout = 15000
        conn.setRequestProperty("User-Agent", "YTPlayer 1.0 (Android)")
        val code = conn.responseCode
        val stream = if (code >= 400) conn.errorStream else conn.inputStream
        val body = stream?.bufferedReader()?.use { it.readText() } ?: ""
        if (code == 429) throw IOException("LRCLIB je zaneprázdněn, zkuste to za chvíli")
        if (code >= 400) throw IOException("HTTP $code")
        return body
    }

    fun parseLrc(text: String): List<LrcLine> {
        val out = ArrayList<LrcLine>()
        val re = Regex("^\\[(\\d+):(\\d+(?:\\.\\d+)?)\\]\\s*(.*)$")
        for (line in text.split("\n", "\r\n")) {
            val m = re.find(line.trim()) ?: continue
            val ms = m.groupValues[1].toLong() * 60000L +
                (m.groupValues[2].toDouble() * 1000).toLong()
            val txt = m.groupValues[3].trim()
            if (txt.isNotEmpty()) out.add(LrcLine(ms, txt))
        }
        return out
    }

    /** Najde text skladby a ulozi ho do cache. */
    fun fetch(song: Song): LyricResult {
        val cache = File(Store.lyrics, "${song.id}.json")
        Store.readText(cache)?.let {
            try {
                return Store.json.decodeFromString<LyricResult>(it)
            } catch (e: Exception) {
                // cache je poskozena, hleda se znovu
            }
        }
        val title = cleanTitle(song.title)
        val artist = artistOf(song.artist)
        var res = LyricResult()
        val pairs = ArrayList<Pair<String, String>>()
        pairs.add(title to artist)
        val split = Regex("^(.{1,60}?)\\s+[-–—]\\s+(.{1,120})$").find(title)
        if (split != null) {
            pairs.add(cleanTitle(split.groupValues[2]) to cleanTitle(split.groupValues[1]))
        }
        var record: Map<String, String>? = null
        for ((name, art) in pairs) {
            if (name.isEmpty() || art.isEmpty()) continue
            val params = HashMap<String, String>()
            params["track_name"] = name
            params["artist_name"] = art
            if (song.dur > 0) params["duration"] = song.dur.toString()
            try {
                val body = get("/api/get", params)
                val obj = json.parseToJsonElement(body).jsonObject
                record = obj.mapValues { it.value.jsonPrimitive.content }
                break
            } catch (e: IOException) {
                continue
            } catch (e: Exception) {
                continue
            }
        }
        if (record == null) {
            try {
                val body = get("/api/search", mapOf("q" to "$artist $title".trim()))
                val arr = json.parseToJsonElement(body).jsonArray
                var best: Map<String, String>? = null
                var bestDiff = Long.MAX_VALUE
                for (el in arr) {
                    val o = el.jsonObject
                    val synced = o["syncedLyrics"]?.jsonPrimitive?.content
                    val plain = o["plainLyrics"]?.jsonPrimitive?.content
                    if (synced.isNullOrEmpty() && plain.isNullOrEmpty()) continue
                    val dur = o["duration"]?.jsonPrimitive?.longOrNull ?: 0L
                    val diff = if (song.dur > 0) kotlin.math.abs(dur - song.dur) else 0L
                    if (diff < bestDiff) {
                        bestDiff = diff
                        best = o.mapValues { it.value.jsonPrimitive.content }
                    }
                }
                record = best
            } catch (e: Exception) {
                record = null
            }
        }
        if (record != null) {
            val synced = record["syncedLyrics"]
            val plain = record["plainLyrics"]
            val instrumental = record["instrumental"] == "true"
            if (instrumental) {
                res = LyricResult(status = "instrumental")
            } else if (!synced.isNullOrEmpty() && parseLrc(synced).isNotEmpty()) {
                res = LyricResult(status = "synced", lines = parseLrc(synced))
            } else if (!plain.isNullOrEmpty()) {
                res = LyricResult(status = "plain", plain = plain)
            }
        }
        Store.writeText(cache, Store.json.encodeToString(res))
        return res
    }
}
