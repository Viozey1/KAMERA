package com.bulut.kamera

/**
 * dh-p2p (Rust) kutuphanesine JNI koprusu.
 * Seri numarasi ile Dahua P2P bulutuna baglanir ve
 * 127.0.0.1:<localPort> uzerinde kameranin RTSP portuna giden bir tunel acar.
 */
object P2pTunnel {
    const val STATUS_IDLE = 0
    const val STATUS_CONNECTING = 1
    const val STATUS_READY = 2
    const val STATUS_ERROR = 3

    const val LOCAL_PORT = 1554
    const val REMOTE_RTSP_PORT = 554

    @Volatile private var child: Process? = null
    @Volatile private var currentStatus = STATUS_IDLE
    @Volatile private var errorMessage = ""
    @Volatile private var logReader: Thread? = null
    private val diagnosticLines = java.util.Collections.synchronizedList(mutableListOf<String>())


    @Volatile private var activePorts: Set<Int> = emptySet()
    @Volatile private var currentSerial: String = ""
    fun isReadyFor(serial: String): Boolean = currentSerial.equals(serial, ignoreCase = true) && status() == STATUS_READY
    fun detectedAppProfile(): String = synchronized(diagnosticLines) { diagnosticLines.lastOrNull { it.contains("Trying", true) && it.contains("profile", true) }?.let { Regex("(?i)Trying\\s+(.+?)\\s+profile").find(it)?.groupValues?.get(1)?.trim() }.orEmpty() }
    private val droppedPorts = java.util.Collections.synchronizedList(mutableListOf<String>())

    internal fun parseListeningPorts(line: String): Set<Int> {
        val match = Regex("Listening\\s+on\\s+:\\s*([0-9,\\s]+)", RegexOption.IGNORE_CASE).find(line) ?: return emptySet()
        return match.groupValues[1].split(',').mapNotNull { it.trim().toIntOrNull() }.toSet()
    }

    internal fun parseDroppedPort(line: String): String? {
        val match = Regex("Dropping\\s+([^\\s:]+):(\\d+)\\s*\\(([^)]*)\\)", RegexOption.IGNORE_CASE).find(line) ?: return null
        return match.groupValues[1] + ":" + match.groupValues[2] + " (" + match.groupValues[3] + ")"
    }

    fun activeRtspPortCount(): Int = activePorts.count { it >= LOCAL_PORT && it < LOCAL_PORT + 9 }

    fun portStatus(): String {
        val active = activePorts.sorted().joinToString(", ").ifBlank { "yok" }
        val dropped = synchronized(droppedPorts) { droppedPorts.distinct().joinToString(", ") }.ifBlank { "yok" }
        return "Ayakta portlar: " + active + " | Düşen portlar: " + dropped
    }

    /** P2P_PORT_PARSER_RETRY_V1 */
    // P2P_SPEED_RELIABILITY_V2

    fun available(context: android.content.Context): Boolean {
        val binary = java.io.File(context.applicationInfo.nativeLibraryDir, "libdhfwd.so")
        return binary.isFile && binary.canExecute()
    }

    @Synchronized
    fun start(
        context: android.content.Context,
        serial: String,
        username: String,
        password: String,
        relay: Boolean,
        tcpRelay: Boolean,
        deviceType: Int,
        rtspPortCount: Int = 9,
        app: String? = null,
        reconnect: Boolean = false,
        appRelay: Boolean = false,
        preferredApp: String? = null
    ): Boolean {
        stop()
        val binary = java.io.File(context.applicationInfo.nativeLibraryDir, "libdhfwd.so")
        if (!binary.isFile || !binary.canExecute()) {
            currentStatus = STATUS_ERROR
            errorMessage = "DMSS P2P motoru APK içinde bulunamadı (" + binary.name + ")"
            return false
        }
        if (serial.isBlank() || username.isBlank() || password.isBlank()) {
            currentStatus = STATUS_ERROR
            errorMessage = "Seri numarası, kullanıcı adı ve parola gerekli"
            return false
        }

        currentStatus = STATUS_CONNECTING
        currentSerial = serial
        errorMessage = ""
        diagnosticLines.clear()
        activePorts = emptySet()
        droppedPorts.clear()
        return try {
            val command = mutableListOf(
                binary.absolutePath,
                "--cloud", "dahua",
                // Keep the version-56 dh-fwd profile negotiation; do not force --app.
                "--type", deviceType.toString(),
                "--username", username,
                "--password", password,
                "--port",
                (0 until rtspPortCount.coerceIn(1, 9)).map { LOCAL_PORT + it }.joinToString(",") +
                    ",18080:" + List(rtspPortCount.coerceIn(1, 9)) { REMOTE_RTSP_PORT }.joinToString(",") + ",80",
                "--threads", (rtspPortCount.coerceIn(1, 9) + 1).toString(),
                "--log-retries",
                "--yes"
            )
            // dh-fwd 0.2.1 requires the combined --creds flag for authenticated Type-1 P2P.
            // Keep legacy username/password flags for compatibility with the existing bridge.
            if (deviceType == 1) {
                command.add("--creds")
                command.add("$username:$password")
            }
            if (!app.isNullOrBlank()) { command.add("--app"); command.add(app) }
            else if (!preferredApp.isNullOrBlank()) { command.add("--prefer-app"); command.add(preferredApp) }
            if (reconnect) command.add("--reconnect")
            if (appRelay) command.add("--app-relay")
            if (tcpRelay) command.add("--tcp-relay") else if (relay) command.add("--relay")
            command.add(serial)
            val process = ProcessBuilder(command)
                .redirectErrorStream(true)
                .start()
            child = process
            logReader = Thread({
                try {
                    process.inputStream.bufferedReader().useLines { lines ->
                        lines.forEach { line ->
                            if (line.isNotBlank()) {
                                val cleanLine = line.replace(Regex("\\u001B\\[[;\\d]*m"), "").trim()
                                diagnosticLines.add(cleanLine)
                                while (diagnosticLines.size > 40) diagnosticLines.removeAt(0)
                                parseDroppedPort(cleanLine)?.let { droppedPorts.add(it) }
                                val listening = parseListeningPorts(cleanLine)
                                if (listening.isNotEmpty()) {
                                    activePorts = listening
                                    if (LOCAL_PORT in listening && 18080 in listening) currentStatus = STATUS_READY
                                    else {
                                        val missing = listOf(LOCAL_PORT, 18080).filterNot { it in listening }
                                        errorMessage = "P2P gerekli portlar eksik: " + missing + " | " + portStatus()
                                        currentStatus = STATUS_ERROR
                                        process.destroy()
                                    }
                                }
                                if (line.contains("Tunnel failed") ||
                                    line.contains("failed, reason") ||
                                    line.contains("Error:")) {
                                    errorMessage = line.replace(Regex("\\u001B\\[[;\\d]*m"), "").trim()
                                }
                            }
                        }
                    }
                    val exit = process.waitFor()
                    if (child === process && currentStatus != STATUS_IDLE) {
                        currentStatus = STATUS_ERROR
                        val detail = diagnosticLines.takeLast(12).joinToString(" | ")
                        val previousError = errorMessage
                        errorMessage = if (previousError.contains("gerekli portlar eksik", ignoreCase = true)) previousError
                            else "DMSS işlemi kapandı (kod $exit) | " + portStatus() + if (detail.isNotBlank()) ": $detail" else ": motor ayrıntılı çıktı üretmedi"
                    }
                } catch (e: Exception) {
                    if (child === process) {
                        currentStatus = STATUS_ERROR
                        errorMessage = e.message ?: "DMSS bağlantı çıktısı okunamadı"
                    }
                }
            }, "dmss-p2p-log").apply { isDaemon = true; start() }
            true
        } catch (e: Exception) {
            child = null
            currentStatus = STATUS_ERROR
            errorMessage = e.message ?: "DMSS P2P işlemi başlatılamadı"
            false
        }
    }

    @Synchronized
    fun stop() {
        val process = child
        child = null
        currentStatus = STATUS_IDLE
        currentSerial = ""
        if (process != null) {
            runCatching { process.destroy() }
            runCatching {
                if (!process.waitFor(700, java.util.concurrent.TimeUnit.MILLISECONDS)) {
                    process.destroyForcibly()
                }
            }
        }
    }

    fun status(): Int {
        val process = child
        if (process != null && !process.isAlive && currentStatus != STATUS_IDLE) {
            currentStatus = STATUS_ERROR
            if (errorMessage.isBlank()) errorMessage = "DMSS P2P işlemi kapandı"
        }
        return currentStatus
    }

    fun lastError(): String = errorMessage.ifBlank { "DMSS P2P bağlantısı kurulamadı" } + " | " + portStatus()

    /** Son motor çıktıları; parola gibi gizli bilgiler yazdırılmaz. */
    fun diagnostics(): String = synchronized(diagnosticLines) {
        diagnosticLines.takeLast(12).joinToString("\n")
    }

}
