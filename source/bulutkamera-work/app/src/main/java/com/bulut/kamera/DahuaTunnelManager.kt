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
 * The original dh-fwd implementation stays untouched. At most one motor is
 * selected at a time. A second attempt is explicitly authorized by the policy
 * at the end of the existing retry sequence, never by the transport itself.
 */
object DahuaTunnelManager {
    const val STATUS_IDLE = P2pTunnel.STATUS_IDLE
    const val STATUS_CONNECTING = P2pTunnel.STATUS_CONNECTING
    const val STATUS_READY = P2pTunnel.STATUS_READY
    const val STATUS_ERROR = P2pTunnel.STATUS_ERROR
    const val LOCAL_PORT = P2pTunnel.LOCAL_PORT
    const val SECOND_TIMEOUT_MS = 210_000L

    @Volatile private var second = false
    @Volatile private var third = false
    @Volatile private var primaryDenied = false

    fun available(context: Context) = P2pTunnel.available(context)
    fun secondaryAvailable(context: Context) = P2pTunnel.available(context)
    fun thirdAvailable(context: Context) = Third.available(context)

    internal fun thirdVideoSource(port: Int, channel: Int, sub: Boolean): MediaSource? =
        if (third) Third.videoSource(port, channel, sub) else null

    @Synchronized
    fun start(context: Context, serial: String, username: String, password: String,
              relay: Boolean, tcpRelay: Boolean, deviceType: Int, rtspPortCount: Int = 9,
              app: String? = null, reconnect: Boolean = false): Boolean {
        if (!Third.stop()) return false
        third = false
        second = false
        primaryDenied = false
        return P2pTunnel.start(context, serial, username, password, relay, tcpRelay,
            deviceType, rtspPortCount, app, reconnect)
    }

    @Synchronized
    fun startSecond(context: Context, serial: String, username: String, password: String,
                    rtspPortCount: Int, primaryDetails: String, deadlineReached: Boolean = false, appProfile: String? = null): Boolean {
        if (second || third) return false
        observePrimaryAuthorization()
        // Keep an explicit denial from the caller as well as the native logs.
        // A later timeout must not erase either observation.
        if (DahuaEnginePolicy.classifyFailure(primaryDetails, deadlineReached) ==
            DahuaEnginePolicy.FailureKind.AUTHORIZATION_DENIED) primaryDenied = true
        // The first engine already implements both SmartPSS and DMSS cloud
        // profiles. Retry it once with the opposite profile instead of
        // starting a second, independent P2P handshake implementation.
        val failure = DahuaEnginePolicy.classifyFailure(primaryDetails, deadlineReached)
        if (primaryDenied || failure != DahuaEnginePolicy.FailureKind.CONNECTIVITY_OR_PROTOCOL || !P2pTunnel.available(context)) return false

        // The primary dh-fwd attempt already negotiates Dahua profiles automatically.
        // Do not infer a required handshake dialect from the QR source or pin the
        // opposite profile here: a cloud probe is not proof that a profile can
        // complete device-info and channel authentication. Retry with the same
        // authenticated Type-1 parameters and let dh-fwd evaluate every profile.
        P2pTunnel.stop()
        observePrimaryAuthorization()
        if (primaryDenied) return false
        second = true
        primaryDenied = false
        return P2pTunnel.start(
            context, serial, username, password,
            relay = false, tcpRelay = false, deviceType = 1,
            rtspPortCount = rtspPortCount, app = null, reconnect = false
        )
    }

    /** A previously rendered route is a fresh initial connection, not a
     * fallback after denial. It always passes the real device credentials. */
    @Synchronized
    internal fun startRememberedSecond(context: Context, serial: String, username: String, password: String,
                                       route: DahuaRoute): Boolean {
        require(route.engine == DahuaRoute.Engine.SECONDARY)
        P2pTunnel.stop()
        if (!Third.stop()) return false
        third = false
        primaryDenied = false
        second = true
        val profile = when (route.profile.lowercase()) {
            "dmss" -> "dmss"
            else -> "smartpss"
        }
        val wire = route.preferredWire()
        return P2pTunnel.start(
            context, serial, username, password,
            relay = wire == "udp", tcpRelay = wire == "tcp", deviceType = route.type,
            rtspPortCount = route.streams, app = profile, reconnect = false
        )
    }

    @Synchronized
    internal fun startThird(context: Context, serial: String, username: String, password: String,
                            count: Int, details: String, deadlineReached: Boolean = false): Boolean {
        if (third || !second || !thirdAvailable(context)) return false
        val combined = details + "\n" + P2pTunnel.lastError() + "\n" + P2pTunnel.diagnostics()
        if (primaryDenied || DahuaEnginePolicy.authorizationDenied(combined) ||
            !DahuaEnginePolicy.mayTrySecond(combined, deadlineReached)) return false
        P2pTunnel.stop()
        if (DahuaEnginePolicy.authorizationDenied(P2pTunnel.lastError() + "\n" + P2pTunnel.diagnostics())) return false
        third = true
        return Third.start(context, serial, username, password, count)
    }

    @Synchronized
    internal fun startRememberedThird(context: Context, serial: String, username: String, password: String,
                                      route: DahuaRoute): Boolean {
        require(route.engine == DahuaRoute.Engine.THIRD)
        P2pTunnel.stop()
        if (!Third.stop()) return false
        primaryDenied = false
        second = false
        third = true
        return Third.start(context, serial, username, password, route.streams, route.preferredWire(), route.profile)
    }

    @Synchronized
    internal fun confirmedThirdRoute(): DahuaRoute? = if (third) Third.route() else null

    @Synchronized
    internal fun confirmedSecondaryRoute(): DahuaRoute? {
        if (third || !second || P2pTunnel.status() != STATUS_READY) return null
        val logs = P2pTunnel.diagnostics()
        val profile = P2pTunnel.detectedAppProfile().lowercase().let {
            if (it.contains("dmss")) "dmss" else "smartpss"
        }
        return DahuaRoute(
            DahuaRoute.Engine.SECONDARY, profile,
            DahuaRoute.primaryTransport(logs, DahuaRoute.Transport.AUTO),
            1, activeRtspPortCount().coerceIn(1, 7)
        )
    }

    @Synchronized fun stop() {
        P2pTunnel.stop()
        if (Third.stop()) third = false
        second = false
        primaryDenied = false
    }

    @Synchronized
    private fun observePrimaryAuthorization() {
        if (!third && !primaryDenied) {
            val details = P2pTunnel.lastError() + "\n" + P2pTunnel.diagnostics()
            if (DahuaEnginePolicy.authorizationDenied(details)) primaryDenied = true
        }
    }

    @Synchronized
    fun status(): Int {
        if (third) return Third.status()
        observePrimaryAuthorization()
        return if (primaryDenied) STATUS_ERROR else P2pTunnel.status()
    }
    fun activeRtspPortCount() = if (third) Third.activeCount() else DahuaEnginePolicy.contiguousRtspPortCount(P2pTunnel.portStatus(), LOCAL_PORT)
    fun detectedAppProfile() = if (third) Third.profile() else P2pTunnel.detectedAppProfile()
    fun portStatus() = if (third) Third.portStatus() else P2pTunnel.portStatus()
    @Synchronized fun lastError(): String {
        if (third) return Third.error()
        observePrimaryAuthorization()
        return if (primaryDenied) "AUTHORIZATION_DENIED | " + P2pTunnel.lastError() else P2pTunnel.lastError()
    }
    @Synchronized
    fun diagnostics(): String {
        if (third) return Third.diagnostics()
        observePrimaryAuthorization()
        return (if (second) "Motor: dh-fwd (alternatif profil)\n" else "Motor: dh-fwd\n") +
            P2pTunnel.diagnostics()
    }

    private object Third {
        private const val MAX_STREAMS = 7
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
        fun start(context: Context, serial: String, user: String, password: String, count: Int, preferred: String = "", appProfile: String = ""): Boolean {
            if (!stop()) return false
            val streamCount = count.coerceIn(1, MAX_STREAMS)
            val expectedPorts = (0 until streamCount).map { LOCAL_PORT + it }.toSet() + 18080 + VIDEO_PORT
            lines.clear()
            mediaRoute = null
            remoteRtspPort = 554
            activeProfile = when (appProfile.lowercase()) { "dmss" -> "dmss"; "smartpss", "easy4ip" -> "smartpss"; else -> "" }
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
                    .put("PreferredTransport", preferred).put("AppProfile", activeProfile).toString()
                child.outputStream.write((config + "\n").toByteArray(Charsets.UTF_8))
                child.outputStream.flush()
                // Keep stdin open as a lifetime token; the Go process shuts down on EOF.
                Thread({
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
                                state = STATUS_ERROR
                                ports = emptySet()
                                if (lines.lastOrNull() != reason) addLine(reason)
                            }
                        }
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
            return DahuaRoute(DahuaRoute.Engine.THIRD, activeProfile.ifBlank { "smartpss" }, transport, 1, activeCount(), remoteRtspPort)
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
