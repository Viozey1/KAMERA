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
 * One active Dahua engine. The third engine contains the second engine's
 * transport core plus ordered delivery, retransmission and the video pipeline.
 * All Dahua connection entry points are routed through this single Go engine.
 */
object DahuaTunnelManager {
    const val STATUS_IDLE = 0
    const val STATUS_CONNECTING = 1
    const val STATUS_READY = 2
    const val STATUS_ERROR = 3
    const val LOCAL_PORT = 1554
    const val SECOND_TIMEOUT_MS = 210_000L

    @Volatile private var third = false

    fun available(context: Context) = Third.available(context)
    fun secondaryAvailable(context: Context) = Third.available(context)
    fun thirdAvailable(context: Context) = Third.available(context)

    internal fun thirdVideoSource(port: Int, channel: Int, sub: Boolean): MediaSource? =
        if (third) Third.videoSource(port, channel, sub) else null

    @Synchronized
    fun start(context: Context, serial: String, username: String, password: String,
              relay: Boolean, tcpRelay: Boolean, deviceType: Int, rtspPortCount: Int = 9,
              app: String? = null, reconnect: Boolean = false): Boolean {
        
        if (!Third.stop()) return false
        third = true
        val preferred = when {
            tcpRelay -> "tcp"
            relay -> "udp"
            else -> ""
        }
        val profile = if (deviceType == 0) "smartpss" else app.orEmpty()
        val started = Third.start(context, serial, username, password,
            rtspPortCount, preferred, profile, deviceType, reconnect)
        if (!started) third = false
        return started
    }

    /** Compatibility entry point: retry the unified third engine, never dh-fwd. */
    @Synchronized
    fun startSecond(context: Context, serial: String, username: String, password: String,
                    rtspPortCount: Int, primaryDetails: String, deadlineReached: Boolean = false,
                    appProfile: String? = null): Boolean {
        if (DahuaEnginePolicy.authorizationDenied(primaryDetails) ||
            !DahuaEnginePolicy.mayTrySecond(primaryDetails, deadlineReached) ||
            !thirdAvailable(context)) return false
        
        third = true
        val started = Third.start(context, serial, username, password,
            rtspPortCount, "", appProfile.orEmpty(), 1)
        if (!started) third = false
        return started
    }

    @Synchronized
    internal fun startRememberedSecond(context: Context, serial: String, username: String, password: String,
                                       route: DahuaRoute): Boolean {
        require(route.engine == DahuaRoute.Engine.SECONDARY)
        
        third = true
        val profile = if (route.type == 0) "smartpss" else route.profile
        val started = Third.start(context, serial, username, password,
            route.streams, route.preferredWire(), profile, route.type)
        if (!started) third = false
        return started
    }

    @Synchronized
    internal fun startThird(context: Context, serial: String, username: String, password: String,
                            count: Int, details: String, deadlineReached: Boolean = false): Boolean {
        if (DahuaEnginePolicy.authorizationDenied(details) ||
            !DahuaEnginePolicy.mayTrySecond(details, deadlineReached) ||
            !thirdAvailable(context)) return false
        
        third = true
        val started = Third.start(context, serial, username, password, count)
        if (!started) third = false
        return started
    }

    @Synchronized
    internal fun startRememberedThird(context: Context, serial: String, username: String, password: String,
                                      route: DahuaRoute): Boolean {
        require(route.engine == DahuaRoute.Engine.THIRD)
        
        third = true
        val started = Third.start(context, serial, username, password,
            route.streams, route.preferredWire(), route.profile, route.type)
        if (!started) third = false
        return started
    }

    @Synchronized
    internal fun confirmedThirdRoute(): DahuaRoute? = if (third) Third.route() else null

    /** Old saved SECONDARY routes now resolve to the unified third engine. */
    @Synchronized
    internal fun confirmedSecondaryRoute(): DahuaRoute? = if (third) Third.route() else null

    @Synchronized fun stop() {
        
        if (Third.stop()) third = false
    }

    @Synchronized fun status(): Int = if (third) Third.status() else STATUS_IDLE
    fun activeRtspPortCount() = if (third) Third.activeCount() else 0
    fun detectedAppProfile() = if (third) Third.profile() else ""
    fun portStatus() = if (third) Third.portStatus() else "Ayakta portlar: yok"
    @Synchronized fun lastError() = if (third) Third.error() else ""
    @Synchronized fun diagnostics() =
        if (third) Third.diagnostics() else "Motor: dahua-third (boşta)"

    private object Third {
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
        private val stageLabels = mapOf(
            "CLOUD_PROBE" to "Easy4IP sunucusu",
            "DEVICE_LOOKUP" to "Cihaz sunucusu sorgusu",
            "DEVICE_PROBE" to "Cihaz çevrimiçi kontrolü",
            "DEVICE_INFO" to "Cihaz bağlantı bilgisi / RandSalt",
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
        fun start(context: Context, serial: String, user: String, password: String, count: Int, preferred: String = "", appProfile: String = "", deviceType: Int = 1, reconnect: Boolean = false): Boolean {
            if (!stop()) return false
            val streamCount = count.coerceIn(1, MAX_STREAMS)
            activeDeviceType = deviceType.coerceIn(0, 1)
            launchConfig = LaunchConfig(context.applicationContext, serial, user, password, streamCount, preferred, appProfile, activeDeviceType, reconnect)
            reconnectEnabled = reconnect
            val expectedPorts = (0 until streamCount).map { LOCAL_PORT + it }.toSet() + 18080 + VIDEO_PORT
            lines.clear()
            mediaRoute = null
            remoteRtspPort = 554
            activeProfile = if (deviceType == 0) "smartpss" else when (appProfile.lowercase()) { "dmss" -> "dmss"; "smartpss", "easy4ip" -> "smartpss"; else -> "" }
            handshakeStage = ""
            reason = ""
            ports = emptySet()
            if (!available(context) || serial.isBlank() || user.isBlank() || password.isBlank()) {
                state = STATUS_ERROR
                reason = "Üçüncü motor veya gerekli bağlantı bilgileri bulunamadı"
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
                    try {
                        child.inputStream.bufferedReader().useLines { output ->
                            output.forEach { line ->
                                synchronized(this) {
                                    if (process !== child) return@synchronized
                                    when {
                                        line == "BK_PROGRESS HANDSHAKE" -> addLine("Easy4IP bağlantısı kuruluyor")
                                        line.startsWith("BK_STAGE ") -> {
                                            stageLabels[line.removePrefix("BK_STAGE ")]?.let {
                                                handshakeStage = it
                                                addLine("Aşama: $it")
                                            }
                                        }
                                        line == "BK_PROGRESS LINK_UNSTABLE" -> addLine("PTCP bağlantı sağlığı bozuldu")
                                        line == "BK_PROGRESS FORCE_RELAY" -> {
                                            forceRelayOnRestart = true
                                            addLine("Doğrudan yol yanıt vermedi; yeniden bağlantıda UDP relay denenecek")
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
                                                addLine("RTSP ve HTTP portları hazır")
                                            } else {
                                                reason = "Üçüncü motor gerekli portları açamadı"
                                                state = STATUS_ERROR
                                                child.destroy()
                                            }
                                        }
                                        line.startsWith("BK_ERROR ") -> {
                                            reason = when (line.removePrefix("BK_ERROR ")) {
                                                "PROFILE_AUTHORIZATION_DENIED" -> "PROFILE_AUTHORIZATION_DENIED: SmartPSS bulut profili reddedildi; DMSS profili deneniyor veya seçili profil yetkisiz"
                                                "DEVICE_INFO_UNAVAILABLE" -> "DEVICE_INFO_UNAVAILABLE: cihazın RandSalt/bağlantı bilgisi alınamadı; cihaz parolası henüz doğrulanmadı"
                                                "AUTHORIZATION_DENIED" -> "AUTHORIZATION_DENIED: P2P kanalında cihaz kimlik doğrulaması reddedildi"
                                                "HANDSHAKE_FAILED" -> "Easy4IP bağlantısı kurulamadı"
                                                "HANDSHAKE_TIMEOUT" -> "Bağlantı zaman aşımı"
                                                "DNS_FAILED" -> "Sunucu adı çözümlenemedi"
                                                "DEVICE_NOT_FOUND" -> "Cihaz sunucuda bulunamadı"
                                                "INVALID_RESPONSE" -> "Sunucudan geçersiz yanıt"
                                                "PORT_UNAVAILABLE" -> "Gerekli yerel bağlantı portları kullanılıyor"
                                                "INVALID_CONFIG" -> "Üçüncü motor bağlantı bilgileri geçersiz"
                                                "TUNNEL_CLOSED" -> "Üçüncü motor bağlantısı kapandı"
                                                else -> "Üçüncü motor hatası"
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
                                if (reason.isBlank()) reason = "Üçüncü motor işlemi kapandı"
                                ports = emptySet()
                                val terminal = reason.contains("AUTHORIZATION_DENIED", ignoreCase = true) ||
                                    reason.contains("DEVICE_INFO_UNAVAILABLE", ignoreCase = true) ||
                                    reason.contains("Cihaz sunucuda bulunamadı", ignoreCase = true) ||
                                    reason.contains("geçersiz", ignoreCase = true) ||
                                    reason.contains("portları kullanılıyor", ignoreCase = true)
                                if (reconnectEnabled && launchConfig != null && !terminal) {
                                    state = STATUS_CONNECTING
                                    restartConfig = if (forceRelayOnRestart) launchConfig?.copy(preferred = "udp") else launchConfig
                                    if (forceRelayOnRestart) launchConfig = restartConfig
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
                            try { Thread.sleep(5_000L) } catch (_: InterruptedException) { return@Thread }
                            val allowed = synchronized(this) { reconnectEnabled && launchConfig === cfg && process == null }
                            if (allowed) start(cfg.context, cfg.serial, cfg.user, cfg.password,
                                cfg.count, cfg.preferred, cfg.profile, cfg.deviceType, cfg.reconnect)
                        }, "dahua-third-reconnect").apply { isDaemon = true; start() }
                    }
                }, "dahua-third-log").apply { isDaemon = true; start() }
                true
            } catch (_: Exception) {
                stop()
                state = STATUS_ERROR
                reason = "Üçüncü motor başlatılamadı"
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
                runCatching { child.outputStream.close() }
                runCatching { child.destroy() }
                runCatching {
                    if (!child.waitFor(700, TimeUnit.MILLISECONDS)) {
                        child.destroyForcibly()
                        child.waitFor(700, TimeUnit.MILLISECONDS)
                    }
                }
                if (child.isAlive) {
                    state = STATUS_ERROR
                    reason = "Üçüncü motor işlemi kapatılamadı"
                    return false
                }
            }
            process = null
            videoToken = ""
            state = STATUS_IDLE
            ports = emptySet()
            return true
        }

        @Synchronized
        fun route(): DahuaRoute? {
            val transport = mediaRoute ?: return null
            if (state != STATUS_READY || activeCount() <= 0) return null
            return DahuaRoute(DahuaRoute.Engine.THIRD, activeProfile.ifBlank { "smartpss" }, transport, activeDeviceType, activeCount(), remoteRtspPort)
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
        fun error() = if (state == STATUS_READY && reason.isBlank()) "" else reason.ifBlank { "Üçüncü motor bağlantısı kurulamadı" } + " | " + portStatus()
        @Synchronized fun diagnostics() = "Motor: dahua-third ($activeProfile)\n" + lines.joinToString("\n")
    }
}
