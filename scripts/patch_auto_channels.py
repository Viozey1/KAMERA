from pathlib import Path

root = Path("source/bulutkamera-work")
main = root / "app/src/main/java/com/bulut/kamera/MainActivity.kt"
helper = root / "app/src/main/java/com/bulut/kamera/DahuaChannelDiscovery.kt"

helper.write_text(r'''package com.bulut.kamera

import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/** Reads the recorder's channel titles from its CGI interface (LAN or DMSS P2P HTTP forward). */
object DahuaChannelDiscovery {
    data class Channel(val number: Int, val name: String)

    fun fetch(host: String, port: Int, username: String, password: String): List<Channel> {
        val path = "/cgi-bin/configManager.cgi?action=getConfig&name=ChannelTitle"
        val url = URL("http://$host:$port$path")
        fun request(auth: String? = null): Pair<Int, String> {
            val c = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = 4500
                readTimeout = 4500
                setRequestProperty("Accept", "text/plain")
                if (auth != null) setRequestProperty("Authorization", auth)
            }
            return try {
                val code = c.responseCode
                val body = (if (code in 200..299) c.inputStream else c.errorStream)
                    ?.bufferedReader()?.use { it.readText() }.orEmpty()
                code to body
            } finally { c.disconnect() }
        }

        val first = request()
        val body = if (first.first == 401) {
            val challenge = run {
                val c = (url.openConnection() as HttpURLConnection)
                try { c.responseCode; c.getHeaderField("WWW-Authenticate").orEmpty() }
                finally { c.disconnect() }
            }
            val realm = Regex("realm=\"([^\"]*)\"").find(challenge)?.groupValues?.get(1) ?: return emptyList()
            val nonce = Regex("nonce=\"([^\"]*)\"").find(challenge)?.groupValues?.get(1) ?: return emptyList()
            val qop = Regex("qop=\"([^\"]*)\"").find(challenge)?.groupValues?.get(1)
                ?.split(",")?.firstOrNull { it.trim() == "auth" }?.trim() ?: "auth"
            val opaque = Regex("opaque=\"([^\"]*)\"").find(challenge)?.groupValues?.get(1)
            val nc = "00000001"
            val cnonce = java.util.UUID.randomUUID().toString().replace("-", "").take(16)
            fun md5(v: String) = MessageDigest.getInstance("MD5").digest(v.toByteArray()).joinToString("") { "%02x".format(it) }
            val ha1 = md5("$username:$realm:$password")
            val ha2 = md5("GET:$path")
            val response = md5("$ha1:$nonce:$nc:$cnonce:$qop:$ha2")
            val header = buildString {
                append("Digest username=\"$username\", realm=\"$realm\", nonce=\"$nonce\", uri=\"$path\", ")
                append("algorithm=MD5, response=\"$response\", qop=$qop, nc=$nc, cnonce=\"$cnonce\"")
                if (!opaque.isNullOrBlank()) append(", opaque=\"$opaque\"")
            }
            val second = request(header)
            if (second.first !in 200..299) return emptyList()
            second.second
        } else {
            if (first.first !in 200..299) return emptyList()
            first.second
        }

        val entries = Regex("""(?im)^\s*(?:table\.)?ChannelTitle\[(\d+)\]\.Name\s*=\s*(.*?)\s*$""")
            .findAll(body).mapNotNull { m ->
                val index = m.groupValues[1].toIntOrNull() ?: return@mapNotNull null
                val name = m.groupValues[2].trim().ifBlank { "Kanal ${index + 1}" }
                Channel(index + 1, name)
            }.sortedBy { it.number }.toList()
        return entries
    }
}
''', encoding="utf-8")

s = main.read_text(encoding="utf-8")
if "private lateinit var channelSpinner: Spinner" not in s:
    s = s.replace("    private lateinit var brandSpinner: Spinner\n", "    private lateinit var brandSpinner: Spinner\n    private lateinit var channelSpinner: Spinner\n", 1)
if "channelSpinner = Spinner(this)" not in s:
    anchor = "        channelInput = EditText(this).apply {\n"
    idx = s.index(anchor)
    s = s[:idx] + '''        channelSpinner = Spinner(this).apply {
            adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, listOf("Kanal 1"))
            onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
                override fun onNothingSelected(parent: android.widget.AdapterView<*>?) {}
                override fun onItemSelected(parent: android.widget.AdapterView<*>?, view: View?, position: Int, id: Long) {
                    if (::channelInput.isInitialized) channelInput.setText((position + 1).toString())
                }
            }
        }
''' + s[idx:]
    s = s.replace('            hint = "Kanal (1 ile baslar)"\n', '            hint = "Otomatik kanal numarası"\n            visibility = View.GONE\n', 1)
    s = s.replace("brandSpinner, hostInput, portInput, rtspPathInput, channelInput,\n", "brandSpinner, hostInput, portInput, rtspPathInput, channelSpinner, channelInput,\n", 1)

# Direct connection: discover channels from the DVR/XVR/NVR recorder CGI before opening RTSP.
old = '''        if (!p2p) {
            playRtsp(host, port, user, pass, channel, sub, rtspPath)
            return
        }'''
new = '''        if (!p2p) {
            discoverDahuaChannels(host, 80, user, pass) {
                val selected = channelInput.text.toString().toIntOrNull() ?: channel
                playRtsp(host, port, user, pass, selected, sub, rtspPath)
            }
            return
        }'''
if old in s: s = s.replace(old, new, 1)

old = '''        startTunnel(serial, user, pass, relay, false, 1) { playRtsp("127.0.0.1", P2pTunnel.LOCAL_PORT, user, pass, channel, sub) }'''
new = '''        startTunnel(serial, user, pass, relay, false, 1) {
            discoverDahuaChannels("127.0.0.1", 18080, user, pass) {
                val selected = channelInput.text.toString().toIntOrNull() ?: channel
                playRtsp("127.0.0.1", P2pTunnel.LOCAL_PORT, user, pass, selected, sub)
            }
        }'''
if old not in s: raise SystemExit("P2P onReady playback anchor missing")
s = s.replace(old, new, 1)

# Add helper method before startTunnel.
anchor = "    /** Tuneli acar, hazir olunca onReady'yi cagirir."
method = '''    private fun discoverDahuaChannels(host: String, httpPort: Int, username: String, password: String, done: () -> Unit) {
        statusView.text = "Cihaz kanalları otomatik okunuyor..."
        Thread {
            val channels = runCatching { DahuaChannelDiscovery.fetch(host, httpPort, username, password) }.getOrDefault(emptyList())
            handler.post {
                if (channels.isNotEmpty()) {
                    val labels = channels.map { "Kanal ${it.number} - ${it.name}" }
                    channelSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item, labels)
                    channelSpinner.setSelection(0)
                    channelInput.setText(channels.first().number.toString())
                    statusView.text = "Otomatik bulundu: ${channels.size} kanal — ${channels.joinToString { it.name }}"
                } else {
                    channelSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item, listOf("Kanal 1 (kayıt cihazı listesi alınamadı)"))
                    channelInput.setText("1")
                    statusView.text = "Kayıt cihazından kanal listesi alınamadı; 1. kanal deneniyor."
                }
                done()
            }
        }.start()
    }

'''
if "private fun discoverDahuaChannels(" not in s:
    if anchor not in s: raise SystemExit("startTunnel insertion anchor missing")
    s = s.replace(anchor, method + anchor, 1)

main.write_text(s, encoding="utf-8")
print("Added automatic Dahua channel-name discovery and a channel selector; manual channel entry is hidden.")


# Android 9+ blocks cleartext HTTP unless explicitly enabled. The P2P
# tunnel's local HTTP forward is plain HTTP, unlike the RTSP stream.
manifest = root / "app/src/main/AndroidManifest.xml"
manifest_text = manifest.read_text(encoding="utf-8")
if 'android:usesCleartextTraffic="true"' not in manifest_text:
    manifest_text = manifest_text.replace(
        '<application android:extractNativeLibs="true"',
        '<application android:usesCleartextTraffic="true" android:extractNativeLibs="true"',
        1
    )
manifest.write_text(manifest_text, encoding="utf-8")

helper_text = helper.read_text(encoding="utf-8")
helper_text = helper_text.replace(
    '?: return emptyList()',
    '?: throw IllegalStateException("Dahua HTTP Digest challenge alanı eksik")'
)
helper_text = helper_text.replace(
    'if (second.first !in 200..299) return emptyList()',
    'if (second.first !in 200..299) throw IllegalStateException("Dahua HTTP kimlik doğrulama hatası: HTTP ${second.first} ${second.second.take(120)}")'
)
helper_text = helper_text.replace(
    'if (first.first !in 200..299) return emptyList()',
    'if (first.first !in 200..299) throw IllegalStateException("Dahua HTTP kanal isteği başarısız: HTTP ${first.first} ${first.second.take(120)}")'
)
helper.write_text(helper_text, encoding="utf-8")

main_text = main.read_text(encoding="utf-8")
old = '            val channels = runCatching { DahuaChannelDiscovery.fetch(host, httpPort, username, password) }.getOrDefault(emptyList())'
new = '            val discovery = runCatching { DahuaChannelDiscovery.fetch(host, httpPort, username, password) }\n            val channels = discovery.getOrDefault(emptyList())'
if old in main_text:
    main_text = main_text.replace(old, new, 1)
main_text = main_text.replace(
    'statusView.text = "Kayıt cihazından kanal listesi alınamadı; 1. kanal deneniyor."',
    'statusView.text = "Kanal listesi okunamadı: ${discovery.exceptionOrNull()?.message ?: "yanıt boş veya kanal adı bulunamadı"}. 1. kanal deneniyor."',
    1
)
main.write_text(main_text, encoding="utf-8")


# Replace manual single-channel selection with automatic recorder-channel grid playback.
main = root / "app/src/main/java/com/bulut/kamera/MainActivity.kt"
ui = main.read_text(encoding="utf-8")

field_anchor = "    private val multiPlayers = mutableListOf<Pair<PlayerView, ExoPlayer>>()"
if "discoveredDahuaChannels" not in ui:
    if field_anchor not in ui:
        raise SystemExit("Multi-player field insertion point missing")
    ui = ui.replace(
        field_anchor,
        field_anchor + "\n    private var discoveredDahuaChannels: List<DahuaChannelDiscovery.Channel> = emptyList()",
        1
    )

# The old dropdown and manual channel field are not part of the visible screen anymore.
ui = ui.replace("rtspPathInput, channelSpinner, channelInput,", "rtspPathInput, channelInput,", 1)
ui = ui.replace(
    '            val channels = discovery.getOrDefault(emptyList())',
    '            val channels = discovery.getOrDefault(emptyList())\n            discoveredDahuaChannels = channels',
    1
)

# Both direct and P2P connection paths now start all discovered channels at once.
old_direct = """                val selected = channelInput.text.toString().toIntOrNull() ?: channel
                playRtsp(host, port, user, pass, selected, sub, rtspPath)"""
new_direct = """                startDahuaChannelGrid(host, port, user, pass, discoveredDahuaChannels, sub, rtspPath)"""
if old_direct not in ui:
    raise SystemExit("Direct single-channel playback block missing")
ui = ui.replace(old_direct, new_direct, 1)

old_p2p = """                val selected = channelInput.text.toString().toIntOrNull() ?: channel
                playRtsp("127.0.0.1", P2pTunnel.LOCAL_PORT, user, pass, selected, sub)"""
new_p2p = """                startDahuaChannelGrid("127.0.0.1", P2pTunnel.LOCAL_PORT, user, pass, discoveredDahuaChannels, sub)"""
if old_p2p not in ui:
    raise SystemExit("P2P single-channel playback block missing")
ui = ui.replace(old_p2p, new_p2p, 1)

grid_method = '''
    /** Opens every discovered recorder channel in a balanced grid without asking the user to select one. */
    private fun startDahuaChannelGrid(
        host: String, port: Int, user: String, pass: String,
        channels: List<DahuaChannelDiscovery.Channel>, sub: Boolean, pathOverride: String? = null
    ) {
        val streams = channels.ifEmpty { listOf(DahuaChannelDiscovery.Channel(1, "Kanal 1")) }
        releaseMultiPlayers()
        multiCameraGrid.removeAllViews()
        // Recorder-style fixed layouts: 4, 8, 16 or 32 equal cells.
        val capacity = when {
            streams.size <= 4 -> 4
            streams.size <= 8 -> 8
            streams.size <= 16 -> 16
            else -> 32
        }
        val columns = when (capacity) {
            4 -> 2
            8 -> 4
            16 -> 4
            else -> 8
        }
        val rows = capacity / columns
        val displayStreams = streams.take(capacity)
        multiCameraGrid.setBackgroundColor(Color.BLACK)
        multiCameraGrid.columnCount = columns
        multiCameraGrid.rowCount = rows
        multiCameraGrid.visibility = View.VISIBLE
        playerView.visibility = View.GONE
        multiViewBtn.visibility = View.GONE
        connectBtn.text = "Durdur"

        displayStreams.forEachIndexed { index, channel ->
            val tile = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(2, 2, 2, 2)
                setBackgroundColor(Color.BLACK)
            }
            val tileStatus = TextView(this).apply {
                text = "Kanal ${channel.number} - ${channel.name}: Bağlanıyor…"
                textSize = 11f
                maxLines = 1
            }
            val tilePlayerView = PlayerView(this).apply {
                useController = true
                layoutParams = LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f
                )
            }
            tile.addView(tileStatus)
            tile.addView(tilePlayerView)
            val params = GridLayout.LayoutParams(
                GridLayout.spec(index / columns, 1f),
                GridLayout.spec(index % columns, 1f)
            ).apply {
                width = 0
                height = 0
                setMargins(1, 1, 1, 1)
            }
            multiCameraGrid.addView(tile, params)

            val exo = ExoPlayer.Builder(this).build()
            multiPlayers += tilePlayerView to exo
            tilePlayerView.player = exo
            exo.volume = if (index == 0) 1f else 0f
            exo.addListener(object : Player.Listener {
                override fun onPlaybackStateChanged(state: Int) {
                    tileStatus.text = "Kanal ${channel.number}: " + when (state) {
                        Player.STATE_BUFFERING -> "Tamponlanıyor…"
                        Player.STATE_READY -> "Canlı"
                        Player.STATE_ENDED -> "Yayın sona erdi"
                        else -> "Bağlanıyor…"
                    }
                }
                override fun onPlayerError(error: PlaybackException) {
                    tileStatus.text = "Kanal ${channel.number}: ${error.errorCodeName}"
                }
            })
            val url = buildRtspUrl(
                host, port, user, pass, channel.number, sub, pathOverride,
                brandSpinner.selectedItem?.toString() ?: "Dahua / Imou"
            )
            exo.setMediaSource(
                RtspMediaSource.Factory().setForceUseRtpTcp(true)
                    .createMediaSource(MediaItem.fromUri(url))
            )
            exo.playWhenReady = true
            exo.prepare()
        }
        // Empty recorder channels remain visible as black cells, preserving the full 4/8/16/32 layout.
        for (index in displayStreams.size until capacity) {
            val emptyCell = View(this).apply { setBackgroundColor(Color.BLACK) }
            val params = GridLayout.LayoutParams(
                GridLayout.spec(index / columns, 1f),
                GridLayout.spec(index % columns, 1f)
            ).apply {
                width = 0
                height = 0
                setMargins(1, 1, 1, 1)
            }
            multiCameraGrid.addView(emptyCell, params)
        }
        statusView.text = "${displayStreams.size} kanal bulundu. Görünüm ${capacity} bölmeye ayarlandı."
    }

'''
if "private fun startDahuaChannelGrid(" not in ui:
    anchor = "    private fun buildRtspUrl("
    if anchor not in ui:
        raise SystemExit("RTSP URL method insertion point missing")
    ui = ui.replace(anchor, grid_method + anchor, 1)

# Restore the multi-camera shortcut when playback stops; it remains available for saved IP cameras.
ui = ui.replace(
    '        if (::multiViewBtn.isInitialized) multiViewBtn.text = "Çoklu canlı görüntüle (en fazla 9)"',
    '        if (::multiViewBtn.isInitialized) { multiViewBtn.text = "Çoklu canlı görüntüle (en fazla 9)"; multiViewBtn.visibility = View.VISIBLE }',
    1
)
main.write_text(ui, encoding="utf-8")
print("Switched Dahua recorder playback to an automatic all-channel grid; removed the channel picker from the visible form.")


# Give each P2P RTSP channel its own local forwarding port. A single forwarded
# RTSP socket is not sufficient for reliable concurrent ExoPlayer sessions.
p2p = root / "app/src/main/java/com/bulut/kamera/P2pTunnel.kt"
p2p_text = p2p.read_text(encoding="utf-8")
old_port_map = '"$LOCAL_PORT,18080,13777:554,80,37777"'
new_port_map = '''(0 until 9).map { LOCAL_PORT + it }.joinToString(",") +
                    ",18080,13777:" + List(9) { "554" }.joinToString(",") + ",80,37777"'''
if old_port_map in p2p_text:
    p2p_text = p2p_text.replace(old_port_map, new_port_map, 1)
elif 'List(9) { REMOTE_RTSP_PORT }' in p2p_text and 'LOCAL_PORT + it' in p2p_text:
    # patch_dmss_bridge.py already installed the same nine-channel mapping.
    # Do not fail just because the later channel-grid patch sees the newer form.
    pass
else:
    raise SystemExit("P2P port mapping is neither the legacy nor the expected nine-channel form")
if '"--threads", "3"' not in p2p_text:
    p2p_text = p2p_text.replace('"--log-retries",', '"--threads", "9",\n                "--log-retries",', 1)
p2p.write_text(p2p_text, encoding="utf-8")

# Direct RTSP uses the recorder's real RTSP port. P2P uses one local port per
# channel, all mapped to the recorder's RTSP/554 port.
ui = main.read_text(encoding="utf-8")
ui = ui.replace(
    'startDahuaChannelGrid(host, port, user, pass, discoveredDahuaChannels, sub, rtspPath)',
    'startDahuaChannelGrid(host, port, user, pass, discoveredDahuaChannels, sub, rtspPath, p2p = false)',
    1
)
ui = ui.replace(
    'startDahuaChannelGrid("127.0.0.1", P2pTunnel.LOCAL_PORT, user, pass, discoveredDahuaChannels, sub)',
    'startDahuaChannelGrid("127.0.0.1", P2pTunnel.LOCAL_PORT, user, pass, discoveredDahuaChannels, sub, p2p = true)',
    1
)

start = ui.index('    private fun startDahuaChannelGrid(')
end = ui.index('    private fun buildRtspUrl(', start)
grid_method = '''    /** Starts every discovered DVR channel automatically, with a centered loading indicator per tile. */
    private fun startDahuaChannelGrid(
        host: String, port: Int, user: String, pass: String,
        channels: List<DahuaChannelDiscovery.Channel>, sub: Boolean,
        pathOverride: String? = null, p2p: Boolean = false
    ) {
        val streams = channels.ifEmpty { listOf(DahuaChannelDiscovery.Channel(1, "Kanal 1")) }
            .take(MAX_SIMULTANEOUS_CAMERAS)
        releaseMultiPlayers()
        multiCameraGrid.removeAllViews()
        // Fixed DVR layouts: 2x2, 4x2, 4x4 and 8x4.
        val capacity = when {
            streams.size <= 4 -> 4
            streams.size <= 8 -> 8
            streams.size <= 16 -> 16
            else -> 32
        }
        val columns = when (capacity) {
            4 -> 2
            8 -> 4
            16 -> 4
            else -> 8
        }
        val rows = capacity / columns
        multiCameraGrid.setBackgroundColor(android.graphics.Color.BLACK)
        multiCameraGrid.columnCount = columns
        multiCameraGrid.rowCount = rows
        multiCameraGrid.visibility = View.VISIBLE
        playerView.visibility = View.GONE
        multiViewBtn.visibility = View.GONE
        connectBtn.text = "Durdur"

        streams.forEachIndexed { index, channel ->
            val tile = android.widget.FrameLayout(this).apply {
                setBackgroundColor(android.graphics.Color.BLACK)
            }
            val tilePlayerView = PlayerView(this).apply {
                useController = false
                layoutParams = android.widget.FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT
                )
            }
            val loading = android.widget.ProgressBar(this).apply {
                isIndeterminate = true
                visibility = View.VISIBLE
            }
            val loadingSize = (42 * resources.displayMetrics.density).toInt()
            val loadingParams = android.widget.FrameLayout.LayoutParams(
                loadingSize, loadingSize, android.view.Gravity.CENTER
            )
            val errorOverlay = TextView(this).apply {
                text = "Bağlantı kurulamadı"
                textSize = 12f
                setTextColor(android.graphics.Color.WHITE)
                gravity = android.view.Gravity.CENTER
                visibility = View.GONE
            }
            tile.addView(tilePlayerView)
            tile.addView(loading, loadingParams)
            tile.addView(errorOverlay, android.widget.FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT
            ))
            val params = GridLayout.LayoutParams(
                GridLayout.spec(index / columns, 1f),
                GridLayout.spec(index % columns, 1f)
            ).apply {
                width = 0
                height = 0
                setMargins(1, 1, 1, 1)
            }
            multiCameraGrid.addView(tile, params)

            val exo = ExoPlayer.Builder(this).build()
            multiPlayers += tilePlayerView to exo
            tilePlayerView.player = exo
            exo.volume = if (index == 0) 1f else 0f
            var alternateStreamTried = false
            exo.addListener(object : Player.Listener {
                override fun onPlaybackStateChanged(state: Int) {
                    when (state) {
                        Player.STATE_BUFFERING, Player.STATE_IDLE -> {
                            loading.visibility = View.VISIBLE
                            errorOverlay.visibility = View.GONE
                        }
                        Player.STATE_READY -> {
                            loading.visibility = View.GONE
                            errorOverlay.visibility = View.GONE
                        }
                        Player.STATE_ENDED -> {
                            loading.visibility = View.GONE
                            errorOverlay.text = "Yayın sona erdi"
                            errorOverlay.visibility = View.VISIBLE
                        }
                    }
                }
                override fun onPlayerError(error: PlaybackException) {
                    if (p2p && !alternateStreamTried) {
                        // Dahua recorders often expose H.264 on the substream while
                        // the main stream may use a codec/profile unsupported by this player.
                        alternateStreamTried = true
                        loading.visibility = View.VISIBLE
                        errorOverlay.visibility = View.GONE
                        statusView.text = "Kanal ${channel.number}: ilk akış açılamadı; alternatif akış deneniyor..."
                        val fallbackPort = P2pTunnel.LOCAL_PORT + index
                        val fallbackUrl = buildRtspUrl(
                            host, fallbackPort, user, pass, channel.number, !sub, pathOverride,
                            brandSpinner.selectedItem?.toString() ?: "Dahua / Imou"
                        )
                        exo.setMediaSource(
                            RtspMediaSource.Factory().setForceUseRtpTcp(true)
                                .createMediaSource(MediaItem.fromUri(fallbackUrl))
                        )
                        exo.prepare()
                    } else {
                        loading.visibility = View.GONE
                        errorOverlay.text = "RTSP hata: ${error.errorCodeName}"
                        errorOverlay.visibility = View.VISIBLE
                        statusView.text = "Kanal ${channel.number} bağlantı hatası: ${error.errorCodeName}"
                    }
                }
            })

            val streamPort = if (p2p) P2pTunnel.LOCAL_PORT + index else port
            val url = buildRtspUrl(
                host, streamPort, user, pass, channel.number, sub, pathOverride,
                brandSpinner.selectedItem?.toString() ?: "Dahua / Imou"
            )
            exo.setMediaSource(
                RtspMediaSource.Factory().setForceUseRtpTcp(true)
                    .createMediaSource(MediaItem.fromUri(url))
            )
            exo.playWhenReady = true
            // Stagger RTSP handshakes so the recorder/P2P tunnel is not hit by
            // all channel setup requests at exactly the same moment.
            handler.postDelayed({
                if (multiPlayers.any { it.second === exo }) exo.prepare()
            }, index * 650L)
        }
        // Add black placeholders so every view always has the full recorder layout.
        for (index in streams.size until capacity) {
            val emptyCell = android.view.View(this).apply {
                setBackgroundColor(android.graphics.Color.BLACK)
            }
            val params = GridLayout.LayoutParams(
                GridLayout.spec(index / columns, 1f),
                GridLayout.spec(index % columns, 1f)
            ).apply {
                width = 0
                height = 0
                setMargins(1, 1, 1, 1)
            }
            multiCameraGrid.addView(emptyCell, params)
        }
        statusView.text = "${streams.size} kanal bulundu. ${capacity} bölmeli görünüm hazır."
    }

'''
ui = ui[:start] + grid_method + ui[end:]
main.write_text(ui, encoding="utf-8")
print("Applied per-channel P2P RTSP ports and spinner-only automatic grid UI.")
