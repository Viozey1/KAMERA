package com.bulut.kamera

import android.content.Context
import org.json.JSONObject
import java.io.File
import java.security.SecureRandom
import androidx.media3.common.MediaItem
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.exoplayer.source.MediaSource
import androidx.media3.exoplayer.source.ProgressiveMediaSource
import androidx.media3.exoplayer.upstream.DefaultLoadErrorHandlingPolicy
import java.util.concurrent.TimeUnit

/**
 * One active Dahua P2P engine. The Go process owns discovery, transport,
 * relay handling and the local RTSP/HTTP bridge used by the Android player.
 */
object DahuaTunnelManager {
    const val STATUS_IDLE = 0
    const val STATUS_CONNECTING = 1
    const val STATUS_READY = 2
    const val STATUS_ERROR = 3
    const val LOCAL_PORT = 1554

    @Volatile private var running = false

    fun available(context: Context) = GoEngine.available(context)

    internal fun videoSource(port: Int, channel: Int, sub: Boolean): MediaSource? =
        if (running) GoEngine.videoSource(port, channel, sub) else null

    @Synchronized
    fun start(context: Context, serial: String, username: String, password: String,
              relay: Boolean, tcpRelay: Boolean, deviceType: Int, rtspPortCount: Int = 9,
              app: String? = null, reconnect: Boolean = false, preferDirect: Boolean = false): Boolean {
        
        if (!GoEngine.stop()) return false
        running = true
        val preferred = when {
            tcpRelay -> "tcp"
            relay -> "udp"
            preferDirect -> "direct"
            else -> ""
        }
        val profile = if (deviceType == 0) "smartpss" else app.orEmpty()
        val started = GoEngine.start(context, serial, username, password,
            rtspPortCount, preferred, profile, deviceType, reconnect)
        if (!started) running = false
        return started
    }

    @Synchronized
    internal fun confirmedRoute(): DahuaRoute? = if (running) GoEngine.route() else null

    @Synchronized
    internal fun reusableRoute(serial: String, user: String, password: String, count: Int): DahuaRoute? =
        if (running) GoEngine.reusableRoute(serial, user, password, count) else null

    @Synchronized
    internal fun markVideoVerified(serial: String, user: String, password: String) {
        if (running) GoEngine.markVideoVerified(serial, user, password)
    }

    @Synchronized
    internal fun hasVerifiedSession(): Boolean = running && GoEngine.hasVerifiedSession()

    internal fun rtspStage(port: Int): String = if (running) GoEngine.rtspStage(port) else ""
    internal fun stageProgress(): String = if (running) GoEngine.stageProgress() else ""

    @Synchronized fun stop() {
        
        if (GoEngine.stop()) running = false
    }

    @Synchronized fun status(): Int = if (running) GoEngine.status() else STATUS_IDLE
    fun activeRtspPortCount() = if (running) GoEngine.activeCount() else 0
    fun detectedAppProfile() = if (running) GoEngine.profile() else ""
    fun portStatus() = if (running) GoEngine.portStatus() else "Ayakta portlar: yok"
    @Synchronized fun lastError() = if (running || GoEngine.status() == STATUS_ERROR) GoEngine.error() else ""
    @Synchronized fun diagnostics() =
        if (running || GoEngine.status() == STATUS_ERROR) GoEngine.diagnostics() else "Dahua P2P: tek motor (boşta)"

    private object GoEngine {
        private const val MAX_STREAMS = 9
        private const val VIDEO_PORT = 18081
        @Volatile private var videoToken = ""
        private val HEALTH = Regex("""BK_HEALTH ptcp counters sent=\d+ peer_recv=\d+ out_unacked=-?\d+ out_msgs=-?\d+ recv=\d+ peer_sent=\d+ in_skew=-?\d+ realms=\d+""")
        @Volatile private var process: Process? = null
        @Volatile private var state = STATUS_IDLE
        @Volatile private var reason = ""
        @Volatile private var ports = emptySet<Int>()
        @Volatile private var mediaRoute: DahuaRoute.Transport? = null
        @Volatile private var remoteRtspPort = 554
        @Volatile private var activeProfile = "smartpss"
        @Volatile private var activeDeviceType = 1
        private data class LaunchConfig(
            val context: Context, val serial: String, val user: String, val password: String,
            val count: Int, val preferred: String, val profile: String, val deviceType: Int,
            val reconnect: Boolean
        )
        @Volatile private var launchConfig: LaunchConfig? = null
        @Volatile private var reconnectEnabled = false
        private var handshakeStage = ""
        private var stageStartedAt = 0L
        private var verifiedMedia = false
        private val rtspStages = mutableMapOf<Int, String>()
        private val rtspStageLabels = mapOf(
            "REQUEST_INVALID" to "RTSP isteği geçersiz",
            "BIND_PENDING" to "RTSP BIND bekleniyor",
            "BIND_FAILED" to "RTSP BIND başarısız",
            "BOUND" to "RTSP BIND onaylandı",
            "REQUEST_FAILED" to "RTSP isteği gönderilemedi",
            "REQUEST_QUEUED" to "RTSP istek baytları gönderildi",
            "RESPONSE_BYTES" to "RTSP cihaz yanıtı alındı"
        )
        private val stageLabels = mapOf(
            "CLOUD_PROBE" to "Easy4IP sunucusu",
            "DEVICE_LOOKUP" to "Cihaz sunucusu sorgusu",
            "DEVICE_PROBE" to "Cihaz çevrimiçi kontrolü",
            "DEVICE_INFO" to "Cihaz bağlantı bilgisi / RandSalt",
            "DEVICE_INFO_INCOMPLETE" to "Cihaz bilgisi geldi, RandSalt eksik",
            "DEVICE_INFO_INVALID" to "Cihaz bağlantı bilgisi çözümlenemedi",
            "RELAY_LOOKUP" to "Relay sunucusu sorgusu",
            "RELAY_AGENT" to "Relay agent",
            "RELAY_START" to "Relay oturumu",
            "P2P_CHANNEL" to "P2P kanal doğrulaması",
            "RELAY_CHANNEL" to "Relay kanal onayı",
            "UDP_MEDIA" to "UDP relay / PTCP",
            "DIRECT_MEDIA" to "Doğrudan P2P",
            "TCP_RELAY" to "TCP relay"
        )
        private val lines = ArrayDeque<String>()

        private fun executable(context: Context) =
            File(context.applicationInfo.nativeLibraryDir, "libdahuathird.so")

        fun available(context: Context) = executable(context).let { it.isFile && it.canExecute() }

        @Synchronized
        fun start(context: Context, serial: String, user: String, password: String, count: Int, preferred: String = "", appProfile: String = "", deviceType: Int = 1, reconnect: Boolean = false, retryAttempt: Int = 0): Boolean {
            if (!stop()) return false
            val streamCount = count.coerceIn(1, MAX_STREAMS)
            activeDeviceType = deviceType.coerceIn(0, 1)
            launchConfig = LaunchConfig(context.applicationContext, serial, user, password, streamCount, preferred, appProfile, activeDeviceType, reconnect)
            reconnectEnabled = reconnect
            val expectedPorts = (0 until streamCount).map { LOCAL_PORT + it }.toSet() + 18080 + VIDEO_PORT + 13777
            lines.clear()
            mediaRoute = null
            remoteRtspPort = 554
            activeProfile = if (deviceType == 0) "smartpss" else when (appProfile.lowercase()) { "dmss" -> "dmss"; "smartpss", "easy4ip" -> "smartpss"; else -> "" }
            handshakeStage = ""
            stageStartedAt = android.os.SystemClock.elapsedRealtime()
            verifiedMedia = false
            rtspStages.clear()
            reason = ""
            ports = emptySet()
            if (!available(context) || serial.isBlank() || user.isBlank() || password.isBlank()) {
                state = STATUS_ERROR
                reason = "Dahua P2P veya gerekli bağlantı bilgileri bulunamadı"
                return false
            }
            state = STATUS_CONNECTING
            return try {
                videoToken = ByteArray(32).also { SecureRandom().nextBytes(it) }.joinToString("") { "%02x".format(it.toInt() and 0xff) }
                val child = ProcessBuilder(executable(context).absolutePath, "--bulut-android")
                    .redirectErrorStream(true).start()
                process = child
                // Never carry credentials in command arguments or diagnostics.
                val config = JSONObject().put("Serial", serial).put("Username", user)
                    .put("Password", password).put("Streams", streamCount).put("VideoToken", videoToken)
                    .put("PreferredTransport", preferred).put("AppProfile", activeProfile)
                    .put("DeviceAuthType", deviceType).toString()
                child.outputStream.write((config + "\n").toByteArray(Charsets.UTF_8))
                child.outputStream.flush()
                // Keep stdin open as a lifetime token; the Go process shuts down on EOF.
                Thread({
                    var restartConfig: LaunchConfig? = null
                    var forceRelayOnRestart = false
                    var alternateRelayOnRestart = false
                    try {
                        child.inputStream.bufferedReader().useLines { output ->
                            output.forEach { line ->
                                synchronized(this) {
                                    if (process !== child) return@synchronized
                                    when {
                                        line == "BK_PROGRESS HANDSHAKE" -> addLine("Easy4IP bağlantısı kuruluyor")
                                        line.startsWith("BK_STAGE ") -> {
                                            stageLabels[line.removePrefix("BK_STAGE ")]?.let {
                                                if (handshakeStage != it) stageStartedAt = android.os.SystemClock.elapsedRealtime()
                                                handshakeStage = it
                                                addLine("Aşama: $it")
                                            }
                                        }
                                        line == "BK_PROGRESS LINK_UNSTABLE" -> addLine("PTCP bağlantı sağlığı bozuldu")
                                        line.startsWith("BK_RTSP ") -> {
                                            val parts = line.removePrefix("BK_RTSP ").split(' ')
                                            val port = parts.getOrNull(0)?.toIntOrNull()
                                            val label = parts.getOrNull(1)?.let(rtspStageLabels::get)
                                            if (parts.size == 2 && port != null && port in LOCAL_PORT until LOCAL_PORT + streamCount && label != null) {
                                                rtspStages[port] = label
                                                addLine("$port: $label")
                                            }
                                        }
                                        line == "BK_PROGRESS RTSP_BOUND" -> addLine("RTSP realm BIND onaylandı")
                                        line == "BK_PROGRESS RTSP_REQUEST_QUEUED" -> addLine("RTSP istek baytları PTCP tüneline yazıldı")
                                        line == "BK_PROGRESS RTSP_RESPONSE_BYTES" -> addLine("RTSP cihaz yanıt baytları alındı")
                                        line == "BK_PROGRESS FORCE_RELAY" -> {
                                            forceRelayOnRestart = true
                                            addLine("Doğrudan yol yanıt vermedi; yeniden bağlantıda UDP relay denenecek")
                                        }
                                        line == "BK_PROGRESS RELAY_BUSY" -> addLine("Relay kanal onayı bekleniyor; önceki oturum kapanana kadar yeniden denenecek")
                                        line == "BK_PROGRESS ALTERNATE_RELAY" -> {
                                            alternateRelayOnRestart = true
                                            addLine("Relay yanıt vermedi; alternatif yetkili yol denenecek")
                                        }
                                        line.startsWith("BK_HEALTH ") && HEALTH.matchEntire(line) != null -> addLine(line.removePrefix("BK_HEALTH "))
                                        line.startsWith("BK_PROFILE ") -> {
                                            activeProfile = line.removePrefix("BK_PROFILE ").trim().takeIf { it == "dmss" || it == "smartpss" } ?: "smartpss"
                                            addLine("Bulut profili: $activeProfile")
                                        }
                                        line.startsWith("BK_ROUTE ") -> {
                                            val parts = line.removePrefix("BK_ROUTE ").split(' ')
                                            val port = parts.getOrNull(1)?.toIntOrNull()
                                            val transport = when (parts.firstOrNull()) {
                                                "direct" -> DahuaRoute.Transport.DIRECT
                                                "udp" -> DahuaRoute.Transport.UDP
                                                "tcp" -> DahuaRoute.Transport.TCP
                                                else -> null
                                            }
                                            if (parts.size == 2 && transport != null && port != null && port in 1..65535) {
                                                mediaRoute = transport
                                                remoteRtspPort = port
                                            }
                                        }
                                        line.startsWith("BK_READY ") -> {
                                            val actual = line.removePrefix("BK_READY ").split(',')
                                                .mapNotNull { it.toIntOrNull() }.toSet()
                                            if (actual == expectedPorts) {
                                                ports = actual
                                                state = STATUS_READY
                                                addLine("Tünel oturumu ve yerel portlar hazır; görüntü henüz doğrulanmadı")
                                            } else {
                                                reason = "Dahua P2P gerekli portları açamadı"
                                                state = STATUS_ERROR
                                                child.destroy()
                                            }
                                        }
                                        line.startsWith("BK_ERROR ") -> {
                                            reason = when (line.removePrefix("BK_ERROR ")) {
                                                "PROFILE_AUTHORIZATION_DENIED" -> "PROFILE_AUTHORIZATION_DENIED: SmartPSS bulut profili reddedildi; DMSS profili deneniyor veya seçili profil yetkisiz"
                                                "DEVICE_INFO_UNAVAILABLE" -> "DEVICE_INFO_UNAVAILABLE: cihazın RandSalt/bağlantı bilgisi alınamadı; cihaz parolası henüz doğrulanmadı"
                                                "AUTHORIZATION_DENIED" -> "AUTHORIZATION_DENIED: P2P kanalında cihaz kimlik doğrulaması reddedildi"
                                                "RELAY_JOIN_UNCONFIRMED" -> "RELAY_JOIN_UNCONFIRMED: Relay kanal onayı alınamadı; bekleme süresi doldu"
                                                 "HANDSHAKE_FAILED" -> "Easy4IP bağlantısı kurulamadı"
                                                "HANDSHAKE_TIMEOUT" -> "Bağlantı zaman aşımı"
                                                "DNS_FAILED" -> "Sunucu adı çözümlenemedi"
                                                "DEVICE_NOT_FOUND" -> "Cihaz sunucuda bulunamadı"
                                                "INVALID_RESPONSE" -> "Sunucudan geçersiz yanıt"
                                                "PORT_UNAVAILABLE" -> "Gerekli yerel bağlantı portları kullanılıyor"
                                                "INVALID_CONFIG" -> "Dahua P2P bağlantı bilgileri geçersiz"
                                                "TUNNEL_CLOSED" -> "Dahua P2P bağlantısı kapandı"
                                                else -> "Dahua P2P hatası"
                                            }
                                            if (handshakeStage.isNotBlank()) reason += " | Aşama: $handshakeStage"
                                            state = STATUS_ERROR
                                            addLine(reason)
                                        }
                                    }
                                }
                            }
                        }
                        child.waitFor()
                    } catch (_: Exception) {
                        // Do not surface arbitrary process exceptions or stdout.
                    } finally {
                        synchronized(this) {
                            if (process === child) {
                                if (reason.isBlank()) reason = "Dahua P2P işlemi kapandı"
                                ports = emptySet()
                                val terminal = reason.contains("AUTHORIZATION_DENIED", ignoreCase = true) ||
                                    reason.contains("DEVICE_INFO_UNAVAILABLE", ignoreCase = true) ||
                                    reason.contains("RELAY_JOIN_UNCONFIRMED", ignoreCase = true) ||
                                    reason.contains("Cihaz sunucuda bulunamadı", ignoreCase = true) ||
                                    reason.contains("geçersiz", ignoreCase = true) ||
                                    reason.contains("portları kullanılıyor", ignoreCase = true)
                                // Initial connection retries belong to the Android route
                                // controller, not a second six-attempt loop in this process.
                                if (reconnectEnabled && launchConfig != null && verifiedMedia && !terminal && retryAttempt < 1 &&
                                    (forceRelayOnRestart || alternateRelayOnRestart)) {
                                    state = STATUS_CONNECTING
                                    restartConfig = when {
                                        alternateRelayOnRestart -> launchConfig?.copy(preferred = if (mediaRoute == DahuaRoute.Transport.UDP) "tcp" else "udp")
                                        forceRelayOnRestart -> launchConfig?.copy(preferred = "udp")
                                        else -> launchConfig
                                    }
                                    launchConfig = restartConfig
                                    addLine(if (forceRelayOnRestart) "Relay üzerinden yeniden bağlanılacak" else "Bağlantı kesildi; üçüncü motor yeniden bağlanacak")
                                } else {
                                    state = STATUS_ERROR
                                    if (lines.lastOrNull() != reason) addLine(reason)
                                }
                                process = null
                            }
                        }
                    }
                    restartConfig?.let { cfg ->
                        Thread({
                            try { Thread.sleep((5_000L * (1L shl retryAttempt.coerceAtMost(2))).coerceAtMost(20_000L)) } catch (_: InterruptedException) { return@Thread }
                            synchronized(this) {
                                if (reconnectEnabled && launchConfig === cfg && process == null)
                                    start(cfg.context, cfg.serial, cfg.user, cfg.password,
                                        cfg.count, cfg.preferred, cfg.profile, cfg.deviceType, cfg.reconnect, retryAttempt + 1)
                            }
                        }, "dahua-third-reconnect").apply { isDaemon = true; start() }
                    }
                }, "dahua-third-log").apply { isDaemon = true; start() }
                true
            } catch (_: Exception) {
                stop()
                state = STATUS_ERROR
                reason = "Dahua P2P başlatılamadı"
                false
            }
        }

        @Synchronized private fun addLine(line: String) {
            lines.addLast(line)
            while (lines.size > 12) lines.removeFirst()
        }

        @Synchronized fun stop(): Boolean {
            reconnectEnabled = false
            launchConfig = null
            val child = process
            if (child != null) {
                // EOF asks the native bridge to close PTCP realms and release
                // the relay before we terminate it. Give its bounded shutdown
                // a chance to finish so the next session is not left busy.
                runCatching { child.outputStream.close() }
                runCatching {
                    if (!child.waitFor(2100, TimeUnit.MILLISECONDS)) {
                        child.destroy()
                        if (!child.waitFor(700, TimeUnit.MILLISECONDS)) {
                            child.destroyForcibly()
                            child.waitFor(700, TimeUnit.MILLISECONDS)
                        }
                    }
                }
                if (child.isAlive) {
                    state = STATUS_ERROR
                    reason = "Dahua P2P işlemi kapatılamadı"
                    return false
                }
            }
            process = null
            videoToken = ""
            verifiedMedia = false
            rtspStages.clear()
            state = STATUS_IDLE
            ports = emptySet()
            return true
        }

        private fun identityMatches(serial: String, user: String, password: String): Boolean {
            val cfg = launchConfig ?: return false
            return serial.isNotBlank() && user.isNotBlank() && password.isNotEmpty() &&
                cfg.serial.equals(serial, ignoreCase = true) && cfg.user == user && cfg.password == password
        }

        @Synchronized
        fun hasVerifiedSession(): Boolean =
            verifiedMedia && state == STATUS_READY && process?.isAlive == true && reason.isBlank()

        @Synchronized
        fun markVideoVerified(serial: String, user: String, password: String) {
            if (state == STATUS_READY && process?.isAlive == true && reason.isBlank() &&
                identityMatches(serial, user, password)) verifiedMedia = true
        }

        @Synchronized
        fun reusableRoute(serial: String, user: String, password: String, count: Int): DahuaRoute? =
            if (hasVerifiedSession() && identityMatches(serial, user, password) &&
                activeCount() >= count.coerceIn(1, MAX_STREAMS)) route() else null

        @Synchronized
        fun rtspStage(port: Int): String = rtspStages[port].orEmpty()

        @Synchronized
        fun stageProgress(): String =
            if (handshakeStage.isBlank()) "" else "$handshakeStage (${(android.os.SystemClock.elapsedRealtime() - stageStartedAt) / 1000} sn)"

        @Synchronized
        fun route(): DahuaRoute? {
            val transport = mediaRoute ?: return null
            if (state != STATUS_READY || activeCount() <= 0) return null
            return DahuaRoute(DahuaRoute.Engine.UNIFIED, activeProfile.ifBlank { "smartpss" }, transport, activeDeviceType, activeCount(), remoteRtspPort)
        }

        @Synchronized
        fun videoSource(port: Int, channel: Int, sub: Boolean): MediaSource? {
            if (state != STATUS_READY || port !in ports || port !in LOCAL_PORT until LOCAL_PORT + MAX_STREAMS ||
                channel !in 1..256 || videoToken.isBlank()) return null
            val factory = DefaultHttpDataSource.Factory()
                .setConnectTimeoutMs(10_000).setReadTimeoutMs(40_000)
                .setDefaultRequestProperties(mapOf("X-BK-Video" to videoToken))
            val uri = "http://127.0.0.1:$VIDEO_PORT/video.ts?port=$port&channel=$channel&subtype=" + if (sub) "1" else "0"
            return ProgressiveMediaSource.Factory(factory)
                .setLoadErrorHandlingPolicy(DefaultLoadErrorHandlingPolicy(0))
                .createMediaSource(MediaItem.Builder().setUri(uri).setMimeType("video/mp2t").build())
        }

        fun profile() = activeProfile
        fun status() = state
        fun activeCount() = ports.count { it in LOCAL_PORT until LOCAL_PORT + MAX_STREAMS }
        fun portStatus() = "Ayakta portlar: " + ports.sorted().joinToString(", ").ifBlank { "yok" }
        fun error() = if (state == STATUS_READY && reason.isBlank()) "" else reason.ifBlank { "Dahua P2P bağlantısı kurulamadı" } + " | " + portStatus()
        @Synchronized fun diagnostics() = "Motor: dahua-third ($activeProfile)\n" + lines.joinToString("\n")
    }
}
