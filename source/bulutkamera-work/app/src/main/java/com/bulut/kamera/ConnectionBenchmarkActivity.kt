package com.bulut.kamera

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.WindowManager
import android.widget.Button
import android.widget.FrameLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.HttpDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.rtsp.RtspMediaSource
import androidx.media3.exoplayer.source.MediaSource
import androidx.media3.ui.PlayerView
import com.bulut.kamera.ConnectionBenchmark.Outcome
import com.bulut.kamera.ConnectionBenchmark.Route
import com.bulut.kamera.ConnectionBenchmark.Transport

/** Explicit, isolated test sessions; never writes route memory or camera settings. */
@UnstableApi
open class ConnectionBenchmarkActivity : Activity() {
    private val handler = Handler(Looper.getMainLooper())
    private var profile: CameraProfile? = null
    private var secret = ""
    private var xm: XmeyeViewerLaunch.Session? = null
    private var sdk: XmeyeFunSdkConnection? = null
    private var player: ExoPlayer? = null
    private var v380: V380Stream? = null
    private var ownsTunnel = false
    private var capturePending = false
    private var firstRendered = false
    private var lastCount = 0
    private var deadline = 0L
    private var generation = 0
    private var active = false
    private var trial: ConnectionBenchmark.Trial? = null
    private var results = ConnectionBenchmark()
    private var queue = ArrayDeque<Route>()
    private lateinit var video: FrameLayout
    private lateinit var status: TextView
    private lateinit var report: TextView
    private lateinit var start: Button
    private lateinit var cancel: Button
    private val now get() = SystemClock.elapsedRealtime()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON or WindowManager.LayoutParams.FLAG_SECURE)
        BulutUi.systemBars(window)
        if (this is NativeConnectionBenchmarkActivity) {
            xm = XmeyeViewerLaunch.consume(intent)
        } else {
            val repo = CameraRepository(this)
            profile = repo.all().firstOrNull { it.id == intent.getStringExtra("benchmark.profile") }
            profile?.let { secret = repo.readPassword(it.id) }
        }
        if (profile == null && xm == null) { finish(); return }
        video = FrameLayout(this)
        status = BulutUi.label(this, "Test bekliyor", size = 14f)
        report = BulutUi.label(this, "", size = 12f)
        start = BulutUi.button(this, "Yetkili kamerada testi başlat") {
            BulutUi.dialog(this).setTitle("Otomatik bağlantı testi")
                .setMessage("Yalnızca erişim izniniz olan kayıtlı kamerada deneyin. Her yol üç kez denenir. Test uzun sürebilir. Şifre, seri numarası, adres ve görüntüler rapora yazılmaz.")
                .setNegativeButton("Vazgeç", null).setPositiveButton("Başlat") { _, _ -> begin() }.show()
        }
        cancel = BulutUi.button(this, "Testi durdur") { abort() }.apply { isEnabled = false }
        val copy = BulutUi.button(this, "Ölçüm raporunu kopyala") {
            (getSystemService(CLIPBOARD_SERVICE) as? ClipboardManager)
                ?.setPrimaryClip(ClipData.newPlainText("Bağlantı testi", reportText()))
        }
        val root = BulutUi.column(this).apply {
            addView(BulutUi.label(this@ConnectionBenchmarkActivity, "Otomatik bağlantı testi", size = 22f))
            addView(video, android.widget.LinearLayout.LayoutParams(-1, BulutUi.dpi(this@ConnectionBenchmarkActivity, 220f)))
            listOf(status, start, cancel, copy, report).forEach { addView(it) }
        }
        setContentView(ScrollView(this).apply { addView(root) })
    }

    private fun begin() {
        if (active) return
        val p = profile
        if (p?.isP2p == true && (p.username.isBlank() || secret.isBlank() || p.serialNumber.isBlank())) {
            status.text = "Kayıtlı P2P kimlik bilgileri eksik. Test başlatılmadı."
            return
        }
        val routes = when {
            xm != null -> listOf(if (xm!!.sub) Route.XMEYE_SD else Route.XMEYE_HD)
            p?.isP2p == true && p.brand == "V380" -> listOf(Route.V380)
            p?.isP2p == true -> listOf(Route.DAHUA_AUTO_RTSP, Route.DAHUA_AUTO_HTTP, Route.DAHUA_UDP_RTSP, Route.DAHUA_TCP_RTSP)
            else -> listOf(Route.IP_TCP, Route.IP_UDP_PREFERRED)
        }
        results = ConnectionBenchmark()
        queue = ArrayDeque(List(3) { routes }.flatten())
        active = true
        start.isEnabled = false
        cancel.isEnabled = true
        next()
    }

    private fun next() {
        if (!active) return
        val route = queue.removeFirstOrNull() ?: run { complete(); return }
        val t = ConnectionBenchmark.Trial(route, now)
        trial = t
        ++generation
        firstRendered = false
        lastCount = 0
        capturePending = false
        deadline = now + 45_000L
        status.text = "${route.name} • ${if (xm?.sub ?: (profile?.useSubStream == true)) "SD" else "HD"} • kalan deneme: ${queue.size}"
        try {
            when (route) {
                Route.XMEYE_HD, Route.XMEYE_SD -> openNative(route)
                Route.V380 -> {
                    val p = profile!!
                    if (!V380Stream.executable(this).canExecute()) { end(Outcome.UNAVAILABLE); return }
                    val stream = V380Stream(V380Stream.executable(this), V380Stream.Config(p.serialNumber, p.host, p.rtspPort, p.username, secret))
                    v380 = stream
                    openPlayer(stream.mediaSource())
                }
                Route.IP_TCP, Route.IP_UDP_PREFERRED -> openPlayer(rtsp(profile!!.host, profile!!.rtspPort, route == Route.IP_TCP))
                else -> {
                    val p = profile!!
                    if (!DahuaTunnelManager.available(this)) { end(Outcome.UNAVAILABLE); return }
                    // Same authenticated engine and one local channel socket. No credentials or
                    // authorization state are cached by the benchmark.
                    ownsTunnel = true
                    deadline = now + 210_000L
                    val ok = DahuaTunnelManager.start(this, p.serialNumber, p.username, secret,
                        route == Route.DAHUA_UDP_RTSP, route == Route.DAHUA_TCP_RTSP, 1,
                        rtspPortCount = 1, reconnect = false)
                    if (!ok) { end(if (denied()) Outcome.AUTH_DENIED else Outcome.ERROR); return }
                }
            }
        } catch (_: Exception) { end(Outcome.ERROR); return }
        schedule()
    }

    private fun denied(): Boolean = ownsTunnel &&
        DahuaPlaybackPlan.authorizationDenied(DahuaTunnelManager.lastError() + " " + DahuaTunnelManager.diagnostics())

    private fun openPlayer(source: MediaSource) {
        val token = generation
        val exo = ExoPlayer.Builder(this).build()
        player = exo
        val pv = PlayerView(this).apply { useController = false; player = exo }
        video.addView(pv, FrameLayout.LayoutParams(-1, -1))
        exo.volume = 0f
        exo.addListener(object : Player.Listener {
            override fun onPlaybackStateChanged(state: Int) {
                if (token != generation) return
                if (state == Player.STATE_READY) trial?.connected(now)
                if (state == Player.STATE_ENDED) end(Outcome.ERROR)
            }
            override fun onRenderedFirstFrame() {
                if (token != generation || denied()) return
                firstRendered = true
                trial?.frame(now)
            }
            override fun onPlayerError(error: PlaybackException) {
                if (token != generation) return
                val causes = generateSequence(error as Throwable?) { it.cause }.take(8).toList()
                val auth = causes.any { it is HttpDataSource.InvalidResponseCodeException && it.responseCode in listOf(401, 403) } ||
                    DahuaPlaybackPlan.authorizationDenied(causes.joinToString(" ") { it.message.orEmpty() }) || denied()
                end(if (auth) Outcome.AUTH_DENIED else Outcome.ERROR)
            }
        })
        exo.setMediaSource(source)
        exo.playWhenReady = true
        exo.prepare()
    }

    private fun rtsp(host: String, port: Int, tcp: Boolean): MediaSource {
        val p = profile!!
        val channel = p.channel.coerceAtLeast(1)
        val sub = p.useSubStream
        val path = p.rtspPath.takeIf { it.isNotBlank() }?.let { if (it.startsWith("/")) it else "/$it" }
            ?: when (p.brand) {
                "Hikvision / HiLook" -> "/Streaming/Channels/${channel * 100 + if (sub) 2 else 1}"
                "XMEye / iCSee" -> "/user=${Uri.encode(p.username)}_password=${Uri.encode(secret)}_channel=${channel}_stream=${if (sub) 1 else 0}.sdp?real_stream"
                "V380 / Macrovideo" -> "/live/ch00_${if (sub) 1 else 0}"
                "Uniview" -> "/media/video$channel/stream${if (sub) 2 else 1}"
                "Reolink" -> "/h264Preview_${channel.toString().padStart(2, '0')}_${if (sub) "sub" else "main"}"
                "Axis" -> "/axis-media/media.amp?camera=$channel"
                "TP-Link Tapo" -> if (sub) "/stream2" else "/stream1"
                "Foscam" -> if (sub) "/videoSub" else "/videoMain"
                "Vivotek" -> "/live.sdp"
                "Hanwha / Wisenet", "Bosch", "Panasonic", "Milesight", "Tiandy", "TVT" -> "/"
                else -> "/cam/realmonitor?channel=$channel&subtype=${if (sub) 1 else 0}"
            }
        val address = if (host.contains(':') && !host.startsWith("[")) "[$host]" else host
        val url = "rtsp://${Uri.encode(p.username)}:${Uri.encode(secret)}@$address:$port$path"
        return RtspMediaSource.Factory().setForceUseRtpTcp(tcp).createMediaSource(MediaItem.fromUri(url))
    }

    private fun openNative(route: Route) {
        val cfg = xm!!
        val token = generation
        val connection = XmeyeFunSdkConnection(this, cfg.uid, cfg.username, cfg.password, cfg.channel,
            onStatus = { detail ->
                if (token == generation && DahuaPlaybackPlan.authorizationDenied(detail)) end(Outcome.AUTH_DENIED)
            },
            onReady = { if (token == generation) trial?.connected(now) },
            onDisconnected = { if (token == generation && trial?.firstMs()?.let { it >= 0 } == true) end(Outcome.ERROR) },
            onChannelCount = {}, onDeviceReachability = {},
            useSubStream = route == Route.XMEYE_SD, reconnectEnabled = false, initiallyMuted = true,
            cachedChannelCount = cfg.cachedCount.takeIf { it in 1..64 },
            onNetworkRoute = {
                if (token == generation) trial?.observed = when (it) {
                    XmeyeDeviceCapabilities.Route.P2P -> Transport.P2P
                    XmeyeDeviceCapabilities.Route.RELAY -> Transport.RELAY
                    XmeyeDeviceCapabilities.Route.DIRECT_IP -> Transport.DIRECT
                    else -> Transport.UNKNOWN
                }
            })
        sdk = connection
        video.addView(connection, FrameLayout.LayoutParams(-1, -1))
        connection.start()
    }

    private fun schedule() {
        val token = generation
        handler.postDelayed({ if (active && token == generation) tick() }, 1000)
    }

    private fun tick() {
        val t = trial ?: return
        try {
            if (ownsTunnel) {
                if (denied()) { end(Outcome.AUTH_DENIED); return }
                when (DahuaTunnelManager.status()) {
                    DahuaTunnelManager.STATUS_ERROR -> { end(Outcome.ERROR); return }
                    DahuaTunnelManager.STATUS_READY -> {
                        DahuaTunnelManager.confirmedRoute()?.let {
                            t.observed = Transport.valueOf(it.transport.name)
                            t.deviceType = it.type
                            t.remotePort = it.remoteRtspPort
                            t.profile = when (it.profile) {
                                "easy4ip" -> ConnectionBenchmark.Trial.Profile.EASY4IP
                                "smartpss" -> ConnectionBenchmark.Trial.Profile.SMARTPSS
                                "dmss" -> ConnectionBenchmark.Trial.Profile.DMSS
                                "" -> ConnectionBenchmark.Trial.Profile.DEFAULT
                                else -> ConnectionBenchmark.Trial.Profile.UNKNOWN
                            }
                        }
                        if (player == null) {
                            t.connected(now)
                            deadline = now + 25_000L
                            val p = profile!!
                            val source = if (t.route == Route.DAHUA_AUTO_HTTP)
                                DahuaTunnelManager.videoSource(DahuaTunnelManager.LOCAL_PORT, p.channel.coerceAtLeast(1), p.useSubStream)
                            else rtsp("127.0.0.1", DahuaTunnelManager.LOCAL_PORT, true)
                            if (source == null) { end(Outcome.UNAVAILABLE); return }
                            openPlayer(source)
                        }
                    }
                }
            }
            player?.let { exo ->
                val counters = exo.videoDecoderCounters
                counters?.ensureUpdated()
                val count = counters?.renderedOutputBufferCount ?: 0
                if (firstRendered && exo.isPlaying && count > lastCount) t.frame(now)
                lastCount = count
            }
            val connection = sdk
            if (connection != null && connection.isStreamStarted && !capturePending) {
                capturePending = true
                val token = generation
                connection.captureFrame(96, requireSelected = true) { bitmap ->
                    val valid = bitmap != null && bitmap.width > 0 && bitmap.height > 0
                    bitmap?.recycle()
                    if (token == generation) {
                        capturePending = false
                        if (valid) t.frame(now)
                    }
                }
            }
            val result = t.evaluate(now, deadline)
            if (result != null) { end(result); return }
        } catch (_: Exception) { end(Outcome.ERROR); return }
        schedule()
    }

    private fun end(reason: Outcome) {
        val t = trial ?: return
        t.finish(reason)
        results.add(t)
        trial = null
        cleanup()
        report.text = reportText()
        // No further authentication attempts after explicit rejection or unknown
        // native login failure (the SDK does not expose a typed denial here).
        if (reason == Outcome.AUTH_DENIED || ((t.route == Route.XMEYE_HD || t.route == Route.XMEYE_SD || t.route == Route.V380) && t.firstMs() < 0 && reason != Outcome.STABLE)) {
            queue.clear()
        }
        if (active) handler.postDelayed({ if (active) next() }, 2500)
    }

    private fun cleanup() {
        ++generation
        handler.removeCallbacksAndMessages(null)
        player?.release(); player = null
        sdk?.stop(); sdk = null
        v380?.stop(); v380 = null
        if (ownsTunnel) DahuaTunnelManager.stop()
        ownsTunnel = false
        video.removeAllViews()
    }

    private fun reportText(): String =
        "İstenen kalite: ${if (xm?.sub ?: (profile?.useSubStream == true)) "SD" else "HD"}\n" + results.report()

    private fun complete() {
        active = false
        status.text = "Test sona erdi."
        start.isEnabled = true
        cancel.isEnabled = false
        report.text = reportText()
    }

    private fun abort() {
        active = false
        queue.clear()
        trial?.let { it.finish(Outcome.CANCELLED); results.add(it) }
        trial = null
        if (::video.isInitialized) cleanup()
        if (::status.isInitialized) complete()
    }

    override fun onStop() { abort(); super.onStop() }
    override fun onDestroy() { abort(); secret = ""; xm = null; profile = null; super.onDestroy() }
}

/** Same private process as normal FunSDK live playback; consumes its one-use Binder token. */
class NativeConnectionBenchmarkActivity : ConnectionBenchmarkActivity()
