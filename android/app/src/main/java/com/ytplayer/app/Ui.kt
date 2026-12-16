package com.ytplayer.app

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDrawerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil.compose.AsyncImage
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min

// ---------------------------------------------------------------- barvy
val Accent = Color(0xFF35E08C)
val Accent2 = Color(0xFF7C5CFF)
val TextMain = Color(0xFFECE9F5)
val TextDim = Color(0xFFA49FBA)
val Panel = Color(0x73121420)
val PanelStrong = Color(0x80121420)
val PanelBorder = Color(0x14FFFFFF)

// ---------------------------------------------------------------- zaklad
@Composable
fun App(vm: PlayerVm) {
    val ui by vm.ui.collectAsState()
    val drawer = rememberDrawerState(DrawerValue.Closed)
    val scope = rememberCoroutineScope()
    var showLyrics by remember { mutableStateOf(false) }
    var menuSong by remember { mutableStateOf<Song?>(null) }
    var newPlaylist by remember { mutableStateOf(false) }
    var renameTo by remember { mutableStateOf<String?>(null) }
    var deletePl by remember { mutableStateOf<String?>(null) }
    var settingsOpen by remember { mutableStateOf(false) }

    LaunchedEffect(ui.currentId) { showLyrics = false }

    Box(Modifier.fillMaxSize()) {
        Background(ui.focusCfg)

        ModalNavigationDrawer(
            drawerState = drawer,
            drawerContent = {
                ModalDrawerSheet(
                    drawerContainerColor = Color(0xFF14131C),
                    modifier = Modifier.width(280.dp),
                ) {
                    Sidebar(
                        ui = ui,
                        onLibrary = {
                            vm.openLibrary(); showLyrics = false
                            scope.launch { drawer.close() }
                        },
                        onDiscover = {
                            vm.openDiscover(); showLyrics = false
                            scope.launch { drawer.close() }
                        },
                        onPlaylist = { name ->
                            vm.openPlaylist(name); showLyrics = false
                            scope.launch { drawer.close() }
                        },
                        onNewPlaylist = { newPlaylist = true },
                        onRename = { renameTo = it },
                        onDelete = { deletePl = it },
                        onVolume = vm::setVolume,
                        volume = ui.volume,
                        onSettings = { settingsOpen = true },
                    )
                }
            },
        ) {
            Column(
                Modifier
                    .fillMaxSize()
                    .statusBarsPadding()
                    .navigationBarsPadding()
                    .padding(horizontal = 16.dp),
            ) {
                Header(
                    ui = ui,
                    onMenu = { scope.launch { drawer.open() } },
                    onPlayAll = { vm.playAll(false); showLyrics = false },
                    onShuffleAll = { vm.playAll(true); showLyrics = false },
                )
                SearchBar(ui.searchText, vm::search)
                Spacer(Modifier.height(12.dp))
                Box(Modifier.weight(1f)) {
                    if (showLyrics) {
                        LyricsList(ui)
                    } else {
                        SongList(
                            ui = ui,
                            onPlay = { i -> vm.play(i); showLyrics = false },
                            onMenu = { menuSong = it },
                            onDownload = { vm.download(it) },
                        )
                    }
                }
                Spacer(Modifier.height(12.dp))
                PlayerBar(
                    ui = ui,
                    onToggle = vm::toggle,
                    onNext = vm::next,
                    onPrev = vm::prev,
                    onLoop = vm::toggleLoop,
                    onShuffle = vm::toggleShuffle,
                    onVis = { vm.openFocus(true) },
                    onFocus = { vm.openFocus(false) },
                    onLyrics = { showLyrics = !showLyrics },
                    onSeek = vm::seekTo,
                    showLyrics = showLyrics,
                )
                Spacer(Modifier.height(12.dp))
            }
        }

        if (ui.focusOpen) {
            FocusOverlay(vm, ui, onSettings = { settingsOpen = true })
        }
        Toast(ui)

        menuSong?.let { song ->
            SongActions(
                vm = vm,
                ui = ui,
                song = song,
                onClose = { menuSong = null },
                onNewPlaylist = { menuSong = null; newPlaylist = true },
            )
        }

        if (newPlaylist) {
            NameDialog(
                title = "Nový playlist",
                value = "",
                onDismiss = { newPlaylist = false },
                onOk = { name -> vm.newPlaylist(name); newPlaylist = false },
            )
        }
        renameTo?.let { old ->
            NameDialog(
                title = "Přejmenovat playlist",
                value = old,
                onDismiss = { renameTo = null },
                onOk = { name -> vm.renamePlaylist(old, name); renameTo = null },
            )
        }
        deletePl?.let { name ->
            AlertDialog(
                onDismissRequest = { deletePl = null },
                title = { Text("Smazat playlist") },
                text = { Text("Smazat playlist „$name“? Skladby zůstanou v knihovně.") },
                confirmButton = {
                    TextButton(onClick = { vm.deletePlaylist(name); deletePl = null }) { Text("Smazat") }
                },
                dismissButton = { TextButton(onClick = { deletePl = null }) { Text("Zrušit") } },
            )
        }
        if (settingsOpen) {
            FocusSettingsDialog(
                ui.focusCfg,
                volume = ui.volume,
                onVolume = vm::setVolume,
                onDismiss = { settingsOpen = false },
                onSave = vm::setFocusCfg,
            )
        }
    }
}

// ---------------------------------------------------------------- pozadi
@Composable
fun Background(cfg: FocusCfg) {
    val c = GRADIENTS[cfg.bg] ?: GRADIENTS["Fialová noc"]!!
    Box(
        Modifier
            .fillMaxSize()
            .background(
                Brush.linearGradient(
                    0f to Color(c[0][0], c[0][1], c[0][2]),
                    0.5f to Color(c[1][0], c[1][1], c[1][2]),
                    1f to Color(c[2][0], c[2][1], c[2][2]),
                )
            )
            .background(Color(10, 8, 16, 82)),
    )
}

@Composable
private fun GlassCard(modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    Box(
        modifier
            .clip(RoundedCornerShape(16.dp))
            .background(Panel)
            .border(1.dp, PanelBorder, RoundedCornerShape(16.dp)),
    ) { content() }
}

// ---------------------------------------------------------------- horni lista
@Composable
fun Header(ui: Ui, onMenu: () -> Unit, onPlayAll: () -> Unit, onShuffleAll: () -> Unit) {
    val current = ui.songs.firstOrNull { it.id == ui.currentId }
    GlassCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(horizontal = 14.dp, vertical = 12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                RoundBtn("☰", 44, onMenu)
                Spacer(Modifier.width(12.dp))
                Box(
                    Modifier
                        .size(48.dp)
                        .clip(RoundedCornerShape(12.dp))
                        .background(Color(0x14FFFFFF)),
                    contentAlignment = Alignment.Center,
                ) {
                    AsyncImage(model = current?.cover ?: "", contentDescription = null, modifier = Modifier.fillMaxSize())
                    if (current == null) Text("♪", color = Color(0x47FFFFFF), fontSize = 18.sp)
                }
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    Text(ui.kind, color = Color(0xB8FFFFFF), fontSize = 9.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.6.sp)
                    Text(
                        ui.title, color = Color.White, fontSize = 18.sp, fontWeight = FontWeight.ExtraBold,
                        maxLines = 1, overflow = TextOverflow.Ellipsis,
                    )
                    Text(ui.status, color = Color(0xA8FFFFFF), fontSize = 11.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                }
            }
            Spacer(Modifier.height(10.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                WideBtn("▶  Přehrát vše", true, Modifier.weight(1f), onPlayAll)
                WideBtn("⤮  Náhodně", false, Modifier.weight(1f), onShuffleAll)
            }
        }
    }
}

@Composable
private fun SearchBar(value: String, onSearch: (String) -> Unit) {
    var text by remember { mutableStateOf(value) }
    LaunchedEffect(value) { if (value.isNotEmpty()) text = value }
    // hledej samo 1 s po poslednim napsanemu znaku
    LaunchedEffect(text) {
        val q = text.trim()
        if (q.length < 2 || q == value) return@LaunchedEffect
        delay(1000)
        onSearch(q)
    }
    OutlinedTextField(
        value = text,
        onValueChange = { text = it },
        modifier = Modifier.fillMaxWidth().padding(top = 12.dp, bottom = 2.dp),
        singleLine = true,
        shape = RoundedCornerShape(24.dp),
        placeholder = { Text("Hledat písničku nebo vložit odkaz…", color = TextDim, fontSize = 14.sp) },
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
        keyboardActions = KeyboardActions(onSearch = { onSearch(text.trim()) }),
        trailingIcon = {
            Text(
                "🔍",
                fontSize = 16.sp,
                modifier = Modifier
                    .clip(CircleShape)
                    .clickable { onSearch(text.trim()) }
                    .padding(8.dp),
            )
        },
        textStyle = TextStyle(color = TextMain, fontSize = 15.sp),
    )
}

// ---------------------------------------------------------------- seznam skladeb
@Composable
fun SongList(
    ui: Ui,
    onPlay: (Int) -> Unit,
    onMenu: (Song) -> Unit,
    onDownload: (Song) -> Unit,
) {
    if (ui.tracks.isEmpty()) {
        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            Text("Nic tu není.", color = TextDim, fontSize = 14.sp)
        }
        return
    }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(vertical = 10.dp)) {
        itemsIndexed(ui.tracks, key = { i, t -> "${t.id}-$i" }) { i, t ->
            val playing = t.id == ui.currentId
            SongRow(ui, t, playing, onClick = { onPlay(i) }, onLongClick = { onMenu(t) }, onDownload = { onDownload(t) })
        }
    }
}

@OptIn(androidx.compose.foundation.ExperimentalFoundationApi::class)
@Composable
private fun SongRow(ui: Ui, t: Song, playing: Boolean, onClick: () -> Unit, onLongClick: () -> Unit, onDownload: () -> Unit) {
    val ready = t.file.isNotEmpty() && java.io.File(t.file).exists()
    val pct = ui.progress[t.id]
    Row(
        Modifier
            .fillMaxWidth()
            .padding(vertical = 5.dp)
            .clip(RoundedCornerShape(10.dp))
            .background(
                when {
                    playing -> Color(0x302DD4AA)
                    else -> Color(0x0DFFFFFF)
                }
            )
            .border(
                1.dp,
                if (playing) Color(0x5F8CFFD7) else Color(0x08FFFFFF),
                RoundedCornerShape(10.dp),
            )
            .combinedClickable(onClick = onClick, onLongClick = onLongClick)
            .padding(12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            Modifier
                .size(44.dp)
                .clip(RoundedCornerShape(8.dp))
                .background(Color(0x12FFFFFF)),
            contentAlignment = Alignment.Center,
        ) {
            if (playing) {
                EqIcon(ui.playing)
            } else if (t.cover.isNotEmpty()) {
                AsyncImage(model = t.cover, contentDescription = null, modifier = Modifier.fillMaxSize())
            } else {
                Text("♪", color = Color(0x47FFFFFF))
            }
        }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(
                t.title, color = if (playing) Accent else TextMain,
                fontSize = 14.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis,
            )
            Text(
                t.artist, color = TextDim, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis,
            )
        }
        Spacer(Modifier.width(8.dp))
        Column(horizontalAlignment = Alignment.End) {
            when {
                ready -> Text("✓", color = Accent, fontSize = 13.sp, fontWeight = FontWeight.Bold)
                pct != null -> Text("${pct.toInt()} %", color = Accent2, fontSize = 11.sp)
                else -> TextButton(onClick = onDownload, contentPadding = PaddingValues(horizontal = 6.dp)) {
                    Text("⤓", color = TextDim, fontSize = 16.sp)
                }
            }
            Text(if (t.dur > 0) fmt(t.dur * 1000L) else "—", color = TextDim, fontSize = 11.sp)
        }
    }
}

/** Male animovane sloupce u hrajici skladby. */
@Composable
fun EqIcon(playing: Boolean) {
    var phase by remember { mutableStateOf(0) }
    LaunchedEffect(playing) {
        while (playing) {
            withFrameNanos { }
            phase = (phase + 1) % 40
        }
    }
    val heights = floatArrayOf(0.35f, 0.75f, 0.5f, 0.9f)
    androidx.compose.foundation.Canvas(Modifier.size(20.dp)) {
        val bw = size.width / 7f
        for (i in 0 until 4) {
            val k = ((phase / 10.0) + i * 0.31) % 1.0
            val f = kotlin.math.abs(1.0 - 2.0 * k)
            val hh = size.height * (0.16f + 0.62f * heights[i] * (0.3f + 0.7f * f.toFloat()))
            drawRoundRect(
                color = Accent,
                topLeft = Offset(i * bw * 1.7f, (size.height - hh) / 2f),
                size = Size(bw, hh),
                cornerRadius = CornerRadius(bw / 2f, bw / 2f),
            )
        }
    }
}

// ---------------------------------------------------------------- text pisne
@Composable
fun LyricsList(ui: Ui) {
    val res = ui.lyrics
    val state = rememberLazyListState()
    LaunchedEffect(ui.lyricIndex) {
        if (ui.lyricIndex >= 0) state.animateScrollToItem(ui.lyricIndex.coerceAtLeast(0))
    }
    Column(Modifier.fillMaxSize()) {
        val note = when (res?.status) {
            null, "loading" -> "Hledám text…"
            "instrumental" -> "Instrumentální skladba – text nemá"
            "plain" -> "Text není synchronizovaný s hudbou"
            "none" -> "Text se nenašel"
            else -> ""
        }
        if (note.isNotEmpty()) {
            Text(note, color = TextDim, fontSize = 12.sp, modifier = Modifier.padding(8.dp))
        }
        val lines = when (res?.status) {
            "synced" -> res.lines.map { it.text }
            "plain" -> res.plain.split("\n").filter { it.isNotBlank() }
            else -> emptyList()
        }
        LazyColumn(modifier = Modifier.fillMaxSize(), state = state, contentPadding = PaddingValues(vertical = 16.dp)) {
            itemsIndexed(lines) { i, line ->
                val active = res?.status == "synced" && i == ui.lyricIndex
                Text(
                    line,
                    color = if (active) Color.White else TextDim,
                    fontSize = if (active) 17.sp else 15.sp,
                    fontWeight = if (active) FontWeight.Bold else FontWeight.Medium,
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(vertical = 9.dp, horizontal = 8.dp),
                )
            }
        }
    }
}

// ---------------------------------------------------------------- spodni prehravac
@Composable
fun PlayerBar(
    ui: Ui,
    onToggle: () -> Unit,
    onNext: () -> Unit,
    onPrev: () -> Unit,
    onLoop: () -> Unit,
    onShuffle: () -> Unit,
    onVis: () -> Unit,
    onFocus: () -> Unit,
    onLyrics: () -> Unit,
    onSeek: (Long) -> Unit,
    showLyrics: Boolean,
) {
    GlassCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp)) {
            val dur = max(1L, ui.duration)
            var drag by remember { mutableStateOf<Float?>(null) }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(fmt(ui.position), color = TextDim, fontSize = 11.sp, modifier = Modifier.width(40.dp))
                Slider(
                    value = drag ?: (ui.position.toFloat() / dur).coerceIn(0f, 1f),
                    onValueChange = { drag = it },
                    onValueChangeFinished = {
                        val v = drag
                        if (v != null) onSeek((v * dur).toLong())
                        drag = null
                    },
                    modifier = Modifier.weight(1f),
                    colors = SliderDefaults.colors(
                        thumbColor = Color.Transparent,
                        activeTrackColor = Accent,
                        inactiveTrackColor = Color(0x1FFFFFFF),
                    ),
                )
                Text(fmt(ui.duration), color = TextDim, fontSize = 11.sp, modifier = Modifier.width(40.dp))
            }
            Spacer(Modifier.height(10.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly, verticalAlignment = Alignment.CenterVertically) {
                RoundBtn("∞", 44, onLoop, on = ui.loop)
                RoundBtn("⏮", 44, onPrev)
                PlayBtn(if (ui.playing) "⏸" else "▶", onToggle)
                RoundBtn("⏭", 44, onNext)
                RoundBtn("⤮", 44, onShuffle, on = ui.shuffle)
            }
            Spacer(Modifier.height(12.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                WideBtn("📊  Vizualizér", false, Modifier.weight(1f), onVis)
                WideBtn("🎤  Karaoke", false, Modifier.weight(1f), onFocus)
                WideBtn(if (showLyrics) "Aa  Text ✓" else "Aa  Text", showLyrics, Modifier.weight(1f), onLyrics)
            }
        }
    }
}

@Composable
private fun PlayBtn(text: String, onClick: () -> Unit) {
    Box(
        Modifier
            .size(56.dp)
            .clip(CircleShape)
            .background(Brush.verticalGradient(listOf(Color(0xFF52EFAA), Accent)))
            .border(1.dp, Color(0x4DFFFFFF), CircleShape)
            .clickable(onClick = onClick),
        contentAlignment = Alignment.Center,
    ) { Text(text, color = Color(0xFF04120B), fontSize = 19.sp, fontWeight = FontWeight.Bold) }
}

@Composable
private fun RoundBtn(text: String, size: Int, onClick: () -> Unit, on: Boolean = false, fs: Int? = null) {
    Box(
        Modifier
            .size(size.dp)
            .clip(CircleShape)
            .background(if (on) Color(0x2235E08C) else Color(0x12FFFFFF))
            .border(1.dp, if (on) Color(0x6635E08C) else Color(0x29FFFFFF), CircleShape)
            .clickable(onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        val tp = fs?.toFloat() ?: (size * 0.42f)
        Text(text, color = if (on) Accent else TextDim, fontSize = tp.sp, fontWeight = FontWeight.Bold)
    }
}

@Composable
private fun WideBtn(text: String, accent: Boolean, modifier: Modifier = Modifier, onClick: () -> Unit) {
    Box(
        modifier
            .heightIn(min = 44.dp)
            .clip(RoundedCornerShape(12.dp))
            .background(if (accent) Accent else Color(0x12FFFFFF))
            .border(1.dp, if (accent) Color(0x40FFFFFF) else Color(0x29FFFFFF), RoundedCornerShape(12.dp))
            .clickable(onClick = onClick)
            .padding(horizontal = 8.dp, vertical = 10.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text, color = if (accent) Color(0xFF04120B) else TextMain, fontSize = 13.sp,
            fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis,
        )
    }
}

// ---------------------------------------------------------------- menu u skladby
@Composable
private fun SongActions(
    vm: PlayerVm,
    ui: Ui,
    song: Song,
    onClose: () -> Unit,
    onNewPlaylist: () -> Unit,
) {
    val inLibrary = song.file.isNotEmpty() && java.io.File(song.file).exists()
    androidx.compose.ui.window.Dialog(onDismissRequest = onClose) {
        Surface(color = Color(0xFF17161F), shape = RoundedCornerShape(16.dp), modifier = Modifier.fillMaxWidth()) {
            Column(Modifier.padding(12.dp).verticalScroll(rememberScrollState())) {
                Text(song.title, color = TextMain, fontWeight = FontWeight.Bold, fontSize = 16.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                Spacer(Modifier.height(8.dp))
                MenuBtn("▶  Přehrát", TextMain) { vm.play(vm.ui.value.tracks.indexOfFirst { it.id == song.id }); onClose() }
                if (!inLibrary) {
                    MenuBtn("⤓  Stáhnout do knihovny", TextMain) { vm.download(song); onClose() }
                }
                Text("Přidat do playlistu", color = TextDim, fontSize = 11.sp, modifier = Modifier.padding(12.dp))
                for (name in ui.playlists.keys) {
                    MenuBtn("♫  $name", TextMain) { vm.addToPlaylist(name, song); onClose() }
                }
                MenuBtn("＋  Nový playlist…", TextMain, onNewPlaylist)
                if (ui.mode == "pl" && ui.section != null) {
                    val pl = ui.section
                    MenuBtn("✕  Odebrat z playlistu", TextMain) { vm.removeFromPlaylist(pl, song.id); onClose() }
                    MenuBtn("↑  Posunout nahoru", TextMain) { vm.moveInPlaylist(song.id, -1); onClose() }
                    MenuBtn("↓  Posunout dolů", TextMain) { vm.moveInPlaylist(song.id, 1); onClose() }
                }
                if (inLibrary) {
                    MenuBtn("Smazat z knihovny", Color(0xFFFF7A7A)) { vm.deleteSong(song.id); onClose() }
                }
                MenuBtn("Zavřít", TextDim, onClose)
            }
        }
    }
}

@Composable
private fun MenuBtn(text: String, color: Color, onClick: () -> Unit) {
    TextButton(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 12.dp),
    ) {
        Text(text, color = color, fontSize = 15.sp, maxLines = 2, overflow = TextOverflow.Ellipsis, modifier = Modifier.fillMaxWidth())
    }
}

@Composable
private fun NameDialog(title: String, value: String, onDismiss: () -> Unit, onOk: (String) -> Unit) {
    var text by remember { mutableStateOf(value) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = {
            OutlinedTextField(
                value = text,
                onValueChange = { text = it },
                singleLine = true,
                placeholder = { Text("Název") },
            )
        },
        confirmButton = { TextButton(onClick = { onOk(text) }) { Text("Uložit") } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Zrušit") } },
    )
}

// ---------------------------------------------------------------- leve menu
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun Sidebar(
    ui: Ui,
    onLibrary: () -> Unit,
    onDiscover: () -> Unit,
    onPlaylist: (String) -> Unit,
    onNewPlaylist: () -> Unit,
    onRename: (String) -> Unit,
    onDelete: (String) -> Unit,
    onVolume: (Float) -> Unit,
    volume: Float,
    onSettings: () -> Unit,
) {
    Column(Modifier.fillMaxHeight().padding(16.dp)) {
        Text(
            "♪  YT Player", color = Color.White, fontSize = 20.sp, fontWeight = FontWeight.ExtraBold,
            modifier = Modifier.padding(8.dp),
        )
        DrawerItem("📚  Knihovna", ui.mode == "lib", onLibrary)
        DrawerItem("🎧  Objevovat", ui.mode == "yt" && ui.kind == "OBJEVOVAT", onDiscover)
        Text(
            "PLAYLISTY", color = Color(0xFF6A6A6A), fontSize = 11.sp, fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(start = 14.dp, top = 20.dp, bottom = 8.dp),
        )
        LazyColumn(Modifier.weight(1f)) {
            itemsIndexed(ui.playlists.keys.toList()) { _, name ->
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.weight(1f)) {
                        DrawerItem("♫  $name", ui.mode == "pl" && ui.section == name, { onPlaylist(name) })
                    }
                    RoundBtn("✎", 38, { onRename(name) })
                    Spacer(Modifier.width(6.dp))
                    RoundBtn("×", 38, { onDelete(name) })
                }
            }
        }
        DrawerItem("＋  Nový playlist", false, onNewPlaylist)
        Spacer(Modifier.height(10.dp))
        DrawerItem("⚙  Nastavení", false, onSettings)
        Spacer(Modifier.height(16.dp))
        Text("Hlasitost", color = TextDim, fontSize = 12.sp, modifier = Modifier.padding(start = 8.dp, bottom = 4.dp))
        Slider(
            value = volume,
            onValueChange = onVolume,
            colors = SliderDefaults.colors(
                thumbColor = Accent,
                activeTrackColor = Accent,
                inactiveTrackColor = Color(0x1FFFFFFF),
            ),
        )
    }
}

@Composable
private fun DrawerItem(text: String, active: Boolean, onClick: () -> Unit) {
    Box(
        Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp)
            .clip(RoundedCornerShape(10.dp))
            .background(if (active) Color(0x2235E08C) else Color.Transparent)
            .border(1.dp, if (active) Color(0x6135E08C) else Color.Transparent, RoundedCornerShape(10.dp))
            .clickable(onClick = onClick)
            .padding(horizontal = 14.dp, vertical = 15.dp),
    ) {
        Text(
            text, color = if (active) Accent else TextDim, fontSize = 14.sp, fontWeight = FontWeight.SemiBold,
            maxLines = 1, overflow = TextOverflow.Ellipsis,
        )
    }
}

// ---------------------------------------------------------------- vizualizer
/** Sloupce jako v cava: plynuly prechod k novym hodnotam. */
@Composable
fun Bars(levels: () -> FloatArray, playing: Boolean, modifier: Modifier = Modifier) {
    val cur = remember { FloatArray(VisEngine.N) { VisEngine.MIN_V } }
    var frame by remember { mutableStateOf(0L) }
    LaunchedEffect(playing) {
        var last = withFrameNanos { it }
        while (true) {
            val now = withFrameNanos { it }
            val dt = ((now - last) / 1_000_000_000.0).coerceIn(0.0, 0.1)
            last = now
            val targets = levels()
            val kUp = 1.0 - exp(-30.0 * dt)
            val kDn = 1.0 - exp(-5.5 * dt)
            for (i in cur.indices) {
                val tgt = max(VisEngine.MIN_V, min(1f, targets.getOrElse(i) { 0f }))
                val c = cur[i]
                val k = if (tgt > c) kUp else kDn
                cur[i] = (c + (tgt - c) * k).toFloat()
            }
            frame++
        }
    }
    androidx.compose.foundation.Canvas(modifier) {
        @Suppress("UNUSED_EXPRESSION")
        frame
        val n = VisEngine.N
        val gap = max(3f, size.width * 0.009f)
        val bw = max(2f, (size.width - gap * (n - 1)) / n)
        val cy = size.height / 2f
        val half = (cy - 6f) * 0.86f
        val brush = Brush.verticalGradient(
            listOf(
                Color(176, 162, 240, 215),
                Color(120, 190, 240, 215),
                Color(70, 200, 150, 215),
            )
        )
        for (i in 0 until n) {
            val lv = max(VisEngine.MIN_V, min(1f, cur[i]))
            val bh = max(3f, lv * half)
            val x = i * (bw + gap)
            drawRoundRect(
                brush = brush,
                topLeft = Offset(x, cy - bh),
                size = Size(bw, bh * 2f),
                cornerRadius = CornerRadius(bw / 2f, bw / 2f),
            )
        }
    }
}

// ---------------------------------------------------------------- karaoke rezim
@Composable
fun FocusOverlay(vm: PlayerVm, ui: Ui, onSettings: () -> Unit) {
    val cfg = ui.focusCfg
    val c = GRADIENTS[cfg.bg] ?: GRADIENTS["Fialová noc"]!!
    val lyric = if (ui.lyrics?.status == "synced" && ui.lyricIndex >= 0 &&
        ui.lyricIndex < (ui.lyrics?.lines?.size ?: 0)
    ) ui.lyrics!!.lines[ui.lyricIndex].text else ""
    val note = when (ui.lyrics?.status) {
        null, "loading" -> "Hledám text…"
        "instrumental" -> "Instrumentální skladba – text nemá"
        "plain" -> "Text není synchronizovaný s hudbou"
        "none" -> "Text se nenašel"
        else -> ""
    }
    Box(
        Modifier
            .fillMaxSize()
            .background(
                Brush.linearGradient(
                    0f to Color(c[0][0], c[0][1], c[0][2]),
                    0.5f to Color(c[1][0], c[1][1], c[1][2]),
                    1f to Color(c[2][0], c[2][1], c[2][2]),
                )
            )
            .statusBarsPadding()
            .navigationBarsPadding(),
    ) {
        Column(Modifier.fillMaxSize().padding(22.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                RoundBtn(if (ui.visMode) "Aa" else "📊", 40, vm::toggleVisMode)
                Spacer(Modifier.width(10.dp))
                RoundBtn("⚙", 40, onSettings)
                Spacer(Modifier.width(10.dp))
                RoundBtn("✕", 40, vm::closeFocus)
            }
            Spacer(Modifier.height(14.dp))
            if (ui.visMode) {
                Box(Modifier.weight(1f).fillMaxWidth()) {
                    Bars(levels = vm::levels, playing = ui.playing, modifier = Modifier.fillMaxSize())
                }
            } else {
                Box(Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.Center) {
                    FittedLyric(lyric, cfg)
                }
            }
            Text(
                note, color = TextDim, fontSize = 15.sp, modifier = Modifier.fillMaxWidth(),
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(14.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                RoundBtn("⤮", 44, vm::toggleShuffle, on = ui.shuffle)
                Spacer(Modifier.width(16.dp))
                RoundBtn("∞", 44, vm::toggleLoop, on = ui.loop)
                Spacer(Modifier.width(16.dp))
                PlayBtn(if (ui.playing) "⏸" else "▶", vm::toggle)
                Spacer(Modifier.width(16.dp))
                RoundBtn("⏹", 44, vm::stop)
            }
            Spacer(Modifier.height(20.dp))
            val cur = ui.songs.firstOrNull { it.id == ui.currentId }
            Text(
                cur?.title ?: "—", color = Color.White, fontSize = 18.sp, fontWeight = FontWeight.ExtraBold,
                maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.fillMaxWidth(),
                textAlign = TextAlign.Center,
            )
            Text(
                cur?.artist ?: "", color = TextDim, fontSize = 13.sp, maxLines = 1,
                overflow = TextOverflow.Ellipsis, modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center,
            )
            val dur = max(1L, ui.duration)
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(fmt(ui.position), color = TextDim, fontSize = 12.sp, modifier = Modifier.width(40.dp))
                var drag by remember { mutableStateOf<Float?>(null) }
                Slider(
                    value = drag ?: (ui.position.toFloat() / dur).coerceIn(0f, 1f),
                    onValueChange = { drag = it },
                    onValueChangeFinished = {
                        val v = drag
                        if (v != null) vm.seekTo((v * dur).toLong())
                        drag = null
                    },
                    modifier = Modifier.weight(1f),
                    colors = SliderDefaults.colors(
                        thumbColor = Color.White,
                        activeTrackColor = Accent,
                        inactiveTrackColor = Color(0x33FFFFFF),
                    ),
                )
                Text(fmt(ui.duration), color = TextDim, fontSize = 12.sp, modifier = Modifier.width(40.dp))
            }
            val nextSong = nextSongOf(ui)
            if (nextSong != null) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(
                        Modifier
                            .size(64.dp)
                            .clip(RoundedCornerShape(10.dp))
                            .background(Color(0x0FFFFFFF)),
                    ) { AsyncImage(model = nextSong.cover, contentDescription = null, modifier = Modifier.fillMaxSize()) }
                    Spacer(Modifier.width(12.dp))
                    Column {
                        Text("DÁLE", color = Color(0x8CFFFFFF), fontSize = 10.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.6.sp)
                        Text(nextSong.title, color = Color.White, fontSize = 18.sp, fontWeight = FontWeight.ExtraBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text(nextSong.artist, color = TextDim, fontSize = 13.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
            } else if (ui.shuffle) {
                Text("Náhodná skladba · zamíchaný seznam", color = TextDim, fontSize = 13.sp)
            }
        }
    }
}

private fun nextSongOf(ui: Ui): Song? {
    if (ui.shuffle || ui.tracks.size < 2) return null
    val i = ui.tracks.indexOfFirst { it.id == ui.currentId }
    if (i < 0) return null
    return ui.tracks[(i + 1) % ui.tracks.size]
}

/** Velky text uprostred, zmensuje se, aby se vesel. */
@Composable
private fun FittedLyric(text: String, cfg: FocusCfg) {
    val measurer = rememberTextMeasurer()
    BoxWithConstraints(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        val maxW = constraints.maxWidth.toFloat()
        val maxH = constraints.maxHeight.toFloat() * 0.92f
        val color = parseColor(cfg.color)
        val weight = when {
            cfg.weight >= 800 -> FontWeight.Black
            cfg.weight >= 700 -> FontWeight.Bold
            cfg.weight >= 600 -> FontWeight.SemiBold
            else -> FontWeight.Normal
        }
        val style = TextStyle(
            color = color,
            fontWeight = weight,
            fontStyle = if (cfg.italic) FontStyle.Italic else FontStyle.Normal,
            textAlign = TextAlign.Center,
        )
        if (text.isBlank()) return@BoxWithConstraints
        val prepared = remember(text, cfg.style, maxW, maxH, cfg.size) {
            fitText(measurer, style, text, cfg, maxW, maxH)
        }
        Text(
            prepared.first,
            style = style.copy(fontSize = prepared.second.sp, fontFamily = fontFamilyOf(cfg.font)),
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth(0.94f),
        )
    }
}

private fun fitText(
    measurer: androidx.compose.ui.text.TextMeasurer,
    style: TextStyle,
    text: String,
    cfg: FocusCfg,
    maxW: Float,
    maxH: Float,
): Pair<String, Float> {
    val base = max(24f, min(150f, maxW * 0.105f) * cfg.size / 100f)
    val shown: String
    var size = base
    while (size > 22f) {
        val lines = when (cfg.style) {
            "Jeden řádek" -> listOf(text)
            "Dva řádky" -> splitTwo(measurer, style.copy(fontSize = size.sp), text, maxW)
            else -> wrapLines(measurer, style.copy(fontSize = size.sp), text, maxW)
        }
        val widest = lines.maxOfOrNull { measurer.measure(it, style.copy(fontSize = size.sp)).size.width } ?: 0
        val total = lines.sumOf { measurer.measure(it, style.copy(fontSize = size.sp)).size.height }
        if (widest <= maxW && total <= maxH) {
            shown = lines.joinToString("\n")
            return shown to size
        }
        size -= 3f
    }
    return text to 22f
}

private fun wrapLines(
    measurer: androidx.compose.ui.text.TextMeasurer,
    style: TextStyle,
    text: String,
    maxW: Float,
): List<String> {
    val words = text.split(" ")
    val out = ArrayList<String>()
    var line = ""
    for (w in words) {
        val cand = if (line.isEmpty()) w else "$line $w"
        if (measurer.measure(cand, style).size.width <= maxW) {
            line = cand
        } else {
            if (line.isNotEmpty()) out.add(line)
            line = w
        }
    }
    if (line.isNotEmpty()) out.add(line)
    return out.ifEmpty { listOf(text) }
}

private fun splitTwo(
    measurer: androidx.compose.ui.text.TextMeasurer,
    style: TextStyle,
    text: String,
    maxW: Float,
): List<String> {
    val words = text.split(" ")
    if (words.size < 2) return listOf(text)
    val mid = words.size / 2.0
    var best = 1
    var bestDist = Double.MAX_VALUE
    for (i in 1 until words.size) {
        val a = words.subList(0, i).joinToString(" ")
        val b = words.subList(i, words.size).joinToString(" ")
        val wa = measurer.measure(a, style).size.width
        val wb = measurer.measure(b, style).size.width
        if (wa <= maxW && wb <= maxW) return listOf(a, b)
        val d = kotlin.math.abs(i - mid)
        if (d < bestDist) {
            bestDist = d
            best = i
        }
    }
    return listOf(
        words.subList(0, best).joinToString(" "),
        words.subList(best, words.size).joinToString(" "),
    )
}

private fun fontFamilyOf(name: String): androidx.compose.ui.text.font.FontFamily = when (name) {
    "serif" -> androidx.compose.ui.text.font.FontFamily.Serif
    "monospace" -> androidx.compose.ui.text.font.FontFamily.Monospace
    "sans-serif-condensed" -> androidx.compose.ui.text.font.FontFamily.SansSerif
    else -> androidx.compose.ui.text.font.FontFamily.Default
}

private fun parseColor(hex: String): Color = try {
    Color(android.graphics.Color.parseColor(hex))
} catch (e: Exception) {
    Color.White
}

// ---------------------------------------------------------------- nastaveni textu
@Composable
private fun FocusSettingsDialog(
    cfg: FocusCfg,
    volume: Float,
    onVolume: (Float) -> Unit,
    onDismiss: () -> Unit,
    onSave: (FocusCfg) -> Unit,
) {
    var cur by remember { mutableStateOf(cfg) }
    val fonts = listOf("Výchozí", "sans-serif", "serif", "monospace", "sans-serif-condensed")
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Nastavení") },
        text = {
            LazyColumn(
                Modifier.fillMaxWidth().heightIn(max = 460.dp),
                verticalArrangement = Arrangement.spacedBy(18.dp),
                contentPadding = PaddingValues(vertical = 8.dp),
            ) {
                item {
                    Text("Hlasitost: ${(volume * 100).toInt()} %", color = TextDim, fontSize = 12.sp)
                    Slider(value = volume, onValueChange = onVolume, valueRange = 0f..1f)
                }
                item {
                    Text("Styl textu", color = TextDim, fontSize = 12.sp)
                    ChoiceRow(TEXT_STYLES, cur.style) { cur = cur.copy(style = it) }
                }
                item {
                    Text("Písmo", color = TextDim, fontSize = 12.sp)
                    ChoiceRow(fonts, if (cur.font.isEmpty()) "Výchozí" else cur.font) {
                        cur = cur.copy(font = if (it == "Výchozí") "" else it)
                    }
                }
                item {
                    Text("Tloušťka", color = TextDim, fontSize = 12.sp)
                    ChoiceRow(WEIGHTS.map { it.first }, WEIGHTS.first { it.second == cur.weight }.first) { name ->
                        cur = cur.copy(weight = WEIGHTS.first { it.first == name }.second)
                    }
                }
                item {
                    Text("Barva textu", color = TextDim, fontSize = 12.sp)
                    ChoiceRow(TEXT_COLORS.map { it.first }, TEXT_COLORS.firstOrNull { it.second == cur.color }?.first ?: "Bílá") { name ->
                        cur = cur.copy(color = TEXT_COLORS.first { it.first == name }.second)
                    }
                }
                item {
                    Text("Pozadí", color = TextDim, fontSize = 12.sp)
                    ChoiceRow(GRADIENTS.keys.toList(), cur.bg) { cur = cur.copy(bg = it) }
                }
                item {
                    Text("Velikost: ${cur.size} %", color = TextDim, fontSize = 12.sp)
                    Slider(
                        value = cur.size.toFloat(),
                        onValueChange = { cur = cur.copy(size = it.toInt()) },
                        valueRange = 60f..140f,
                    )
                }
                item {
                    Text("Kurzíva: ${if (cur.italic) "ano" else "ne"}", color = TextMain, fontSize = 13.sp,
                        modifier = Modifier.clickable { cur = cur.copy(italic = !cur.italic) }.padding(8.dp))
                }
            }
        },
        confirmButton = { TextButton(onClick = { onSave(cur); onDismiss() }) { Text("Uložit") } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Zrušit") } },
    )
}

@Composable
private fun ChoiceRow(options: List<String>, selected: String, onPick: (String) -> Unit) {
    Column {
        for (o in options) {
            Row(
                Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(8.dp))
                    .background(if (o == selected) Color(0x2235E08C) else Color.Transparent)
                    .clickable { onPick(o) }
                    .padding(horizontal = 12.dp, vertical = 12.dp),
            ) {
                Text(o, color = if (o == selected) Accent else TextMain, fontSize = 14.sp)
            }
        }
    }
}

// ---------------------------------------------------------------- hlaseni akci
@Composable
private fun Toast(ui: Ui) {
    var visible by remember { mutableStateOf(false) }
    LaunchedEffect(ui.toastSeq) {
        if (ui.toast.isEmpty()) return@LaunchedEffect
        visible = true
        kotlinx.coroutines.delay(950)
        visible = false
    }
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        AnimatedVisibility(visible && ui.toast.isNotEmpty(), enter = fadeIn(), exit = fadeOut()) {
            Box(
                Modifier
                    .clip(RoundedCornerShape(20.dp))
                    .background(Color(0xAA0C0A14))
                    .padding(horizontal = 20.dp, vertical = 10.dp),
            ) {
                Text(ui.toast, color = Color.White, fontSize = 18.sp, fontWeight = FontWeight.SemiBold)
            }
        }
    }
}
