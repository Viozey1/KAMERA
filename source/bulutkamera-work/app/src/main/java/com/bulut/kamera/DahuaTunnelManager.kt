package com.bulut.kamera

import android.content.Context
import org.json.JSONObject
import java.io.File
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
    @Volatile private var primaryDenied = false

    fun available(context: Context) = P2pTunnel.available(context)
    fun secondaryAvailable(context: Context) = P2pTunnel.available(context)

    @Synchronized
    fun start(context: Context, serial: String, username: String, password: String,
              relay: Boolean, tcpRelay: Boolean, deviceType: Int, rtspPortCount: Int = 9,
              app: String? = null, reconnect: Boolean = false): Boolean {
        Secondary.stop()
        second = false
        primaryDenied = false
        return P2pTunnel.start(context, serial, username, password, relay, tcpRelay,
            deviceType, rtspPortCount, app, reconnect)
    }

    @Synchronized
    fun startSecond(context: Context, serial: String, username: String, password: String,
                    rtspPortCount: Int, primaryDetails: String, deadlineReached: Boolean = false, appProfile: String? = null): Boolean {
        if (second) return false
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
        Secondary.stop()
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
    internal fun confirmedSecondaryRoute(): DahuaRoute? {
        if (!second || P2pTunnel.status() != STATUS_READY) return null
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
        Secondary.stop()
        second = false
        primaryDenied = false
    }

    @Synchronized
    private fun observePrimaryAuthorization() {
        if (!second && !primaryDenied) {
            val details = P2pTunnel.lastError() + "\n" + P2pTunnel.diagnostics()
            if (DahuaEnginePolicy.authorizationDenied(details)) primaryDenied = true
        }
    }

    @Synchronized
    fun status(): Int {
        observePrimaryAuthorization()
        return if (primaryDenied) STATUS_ERROR else P2pTunnel.status()
    }
    fun activeRtspPortCount() = DahuaEnginePolicy.contiguousRtspPortCount(P2pTunnel.portStatus(), LOCAL_PORT)
    fun detectedAppProfile() = P2pTunnel.detectedAppProfile()
    fun portStatus() = P2pTunnel.portStatus()
    @Synchronized fun lastError(): String {
        observePrimaryAuthorization()
        return if (primaryDenied) "AUTHORIZATION_DENIED | " + P2pTunnel.lastError() else P2pTunnel.lastError()
    }
    @Synchronized
    fun diagnostics(): String {
        observePrimaryAuthorization()
        return (if (second) "Motor: dh-fwd (alternatif profil)\n" else "Motor: dh-fwd\n") +
            P2pTunnel.diagnostics()
    }

    private object Secondary {
        private const val MAX_STREAMS = 7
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
            File(context.applicationInfo.nativeLibraryDir, "libdahuasecond.so")

        fun available(context: Context) = executable(context).let { it.isFile && it.canExecute() }

        @Synchronized
        fun start(context: Context, serial: String, user: String, password: String, count: Int, preferred: String = "", appProfile: String = ""): Boolean {
            if (!stop()) return false
            val streamCount = count.coerceIn(1, MAX_STREAMS)
            val expectedPorts = (0 until streamCount).map { LOCAL_PORT + it }.toSet() + 18080
            lines.clear()
            mediaRoute = null
            remoteRtspPort = 554
            activeProfile = when (appProfile.lowercase()) { "dmss" -> "dmss"; "smartpss", "easy4ip" -> "smartpss"; else -> "" }
            handshakeStage = ""
            reason = ""
            ports = emptySet()
            if (!available(context) || serial.isBlank() || user.isBlank() || password.isBlank()) {
                state = STATUS_ERROR
                reason = "İkinci motor veya gerekli bağlantı bilgileri bulunamadı"
                return false
            }
            state = STATUS_CONNECTING
            return try {
                val child = ProcessBuilder(executable(context).absolutePath, "--bulut-android")
                    .redirectErrorStream(true).start()
                process = child
                // Never carry credentials in command arguments or diagnostics.
                val config = JSONObject().put("Serial", serial).put("Username", user)
                    .put("Password", password).put("Streams", streamCount)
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
                                                reason = "İkinci motor gerekli portları açamadı"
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
                                                "INVALID_CONFIG" -> "İkinci motor bağlantı bilgileri geçersiz"
                                                "TUNNEL_CLOSED" -> "İkinci motor bağlantısı kapandı"
                                                else -> "İkinci motor hatası"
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
                                if (reason.isBlank()) reason = "İkinci motor işlemi kapandı"
                                state = STATUS_ERROR
                                ports = emptySet()
                                if (lines.lastOrNull() != reason) addLine(reason)
                            }
                        }
                    }
                }, "dahua-second-log").apply { isDaemon = true; start() }
                true
            } catch (_: Exception) {
                stop()
                state = STATUS_ERROR
                reason = "İkinci motor başlatılamadı"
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
                    reason = "İkinci motor işlemi kapatılamadı"
                    return false
                }
            }
            process = null
            state = STATUS_IDLE
            ports = emptySet()
            return true
        }

        @Synchronized
        fun route(): DahuaRoute? {
            val transport = mediaRoute ?: return null
            if (state != STATUS_READY || activeCount() <= 0) return null
            return DahuaRoute(DahuaRoute.Engine.SECONDARY, activeProfile.ifBlank { "smartpss" }, transport, 1, activeCount(), remoteRtspPort)
        }

        fun status() = state
        fun activeCount() = ports.count { it in LOCAL_PORT until LOCAL_PORT + MAX_STREAMS }
        fun portStatus() = "Ayakta portlar: " + ports.sorted().joinToString(", ").ifBlank { "yok" }
        fun error() = reason.ifBlank { "İkinci motor bağlantısı kurulamadı" } + " | " + portStatus()
        @Synchronized fun diagnostics() = "Motor: dahua-p2p ($activeProfile)\n" + lines.joinToString("\n")
    }
}
