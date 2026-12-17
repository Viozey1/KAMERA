from pathlib import Path

root = Path("source/bulutkamera-work")
p = root / "app/src/main/java/com/bulut/kamera/P2pTunnel.kt"
s = p.read_text()
start = s.index("object P2pTunnel {")
# Allow dh-fwd to negotiate the compatible Dahua P2P cloud profile instead of hard-pinning DMSS.
replacement = r'''object P2pTunnel {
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
        deviceType: Int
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
        errorMessage = ""
        diagnosticLines.clear()
        return try {
            val command = mutableListOf(
                binary.absolutePath,
                "--cloud", "dahua",
                // Keep the version-56 dh-fwd profile negotiation; do not force --app.
                "--type", deviceType.toString(),
                "--username", username,
                "--password", password,
                "--port",
                (0 until 9).map { LOCAL_PORT + it }.joinToString(",") +
                    ",18080,13777:" +
                    List(9) { REMOTE_RTSP_PORT }.joinToString(",") +
                    ",80,37777",
                "--log-retries",
                "--yes"
            )
            // dh-fwd 0.2.1 requires the combined --creds flag for authenticated Type-1 P2P.
            // Keep legacy username/password flags for compatibility with the existing bridge.
            if (deviceType == 1) {
                command.add("--creds")
                command.add("$username:$password")
            }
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
                                if (line.contains("Listening on :$LOCAL_PORT") ||
                                    line.contains("Listening on $LOCAL_PORT ->")) {
                                    currentStatus = STATUS_READY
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
                        errorMessage = "DMSS işlemi kapandı (kod $exit)" + if (detail.isNotBlank()) ": $detail" else ": motor ayrıntılı çıktı üretmedi"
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

    fun lastError(): String = errorMessage.ifBlank { "DMSS P2P bağlantısı kurulamadı" }
}
'''
p.write_text(s[:start] + replacement)

main = root / "app/src/main/java/com/bulut/kamera/MainActivity.kt"
m = main.read_text()
old = "if (!P2pTunnel.available) {"
new = "if (!P2pTunnel.available(this)) {"
if old not in m:
    raise SystemExit("P2pTunnel.available kontrolü bulunamadı")
m = m.replace(old, new, 1)
old_call = "if (!P2pTunnel.start(serial, username, password, relay)) {"
new_call = "if (!P2pTunnel.start(this@MainActivity, serial, username, password, relay)) {"
if old_call not in m:
    raise SystemExit("P2pTunnel.start çağrısı bulunamadı")
m = m.replace(old_call, new_call, 1)

# Extend the connection fallback: direct P2P -> UDP relay -> TCP relay.
state = "    private var p2pRelayRetried = false\n"
if state not in m:
    raise SystemExit("P2P retry state anchor missing")
m = m.replace(state, state + "    private var p2pTcpRelayRetried = false\n    private var p2pLegacyTypeRetried = false\n", 1)

old_start_call = "        p2pRelayRetried = relay\n        startTunnel(serial, user, pass, relay) {"
new_start_call = "        p2pRelayRetried = relay\n        p2pTcpRelayRetried = false\n        p2pLegacyTypeRetried = false\n        startTunnel(serial, user, pass, relay, false, 1) {"
if old_start_call not in m:
    raise SystemExit("Initial P2P tunnel call anchor missing")
m = m.replace(old_start_call, new_start_call, 1)

old_tunnel = """    private fun startTunnel(serial: String, username: String, password: String, relay: Boolean, onReady: () -> Unit) {
        p2pActive = true
        statusView.text = if (relay) "Durum: P2P (role) baglaniyor..." else "Durum: P2P baglaniyor..."
        if (!P2pTunnel.start(this@MainActivity, serial, username, password, relay)) {"""
new_tunnel = """    private fun startTunnel(serial: String, username: String, password: String, relay: Boolean, tcpRelay: Boolean, deviceType: Int, onReady: () -> Unit) {
        p2pActive = true
        statusView.text = when {
            deviceType == 0 -> "Durum: Eski tip Dahua P2P baglaniyor..."
            tcpRelay -> "Durum: P2P TCP relay baglaniyor..."
            relay -> "Durum: P2P UDP relay baglaniyor..."
            else -> "Durum: P2P dogrudan baglaniyor..."
        }
        if (!P2pTunnel.start(this@MainActivity, serial, username, password, relay, tcpRelay, deviceType)) {"""
if old_tunnel not in m:
    raise SystemExit("startTunnel implementation anchor missing")
m = m.replace(old_tunnel, new_tunnel, 1)

old_fallback = """                        if (!authorizationDenied && !relay && !p2pRelayRetried) {
                            p2pRelayRetried = true
                            startTunnel(serial, username, password, true, onReady)
                        } else {
                            failP2p("P2P baglantisi kurulamadi: $err")
                        }"""
new_fallback = """                        val legacyTypeNeeded = deviceType == 1 && !p2pLegacyTypeRetried &&
                            (err.contains("randsalt", ignoreCase = true) ||
                             err.contains("Info field", ignoreCase = true) ||
                             err.contains("device info probe", ignoreCase = true) ||
                             err.contains("404", ignoreCase = true) ||
                             err.contains("Not Found", ignoreCase = true))
                        if (legacyTypeNeeded) {
                            // Older Dahua DVR/XVR/NVR firmware may use the legacy Type-0
                            // channel handshake. A channel-endpoint 404 is a protocol
                            // negotiation failure candidate, not proof the recorder is absent.
                            p2pLegacyTypeRetried = true
                            startTunnel(serial, username, password, false, false, 0, onReady)
                        } else if (!authorizationDenied && !relay && !tcpRelay && !p2pRelayRetried) {
                            p2pRelayRetried = true
                            startTunnel(serial, username, password, true, false, deviceType, onReady)
                        } else if (!authorizationDenied && relay && !tcpRelay && !p2pTcpRelayRetried) {
                            p2pTcpRelayRetried = true
                            startTunnel(serial, username, password, false, true, deviceType, onReady)
                        } else {
                            failP2p("P2P baglantisi kurulamadi: $err")
                        }"""
if old_fallback not in m:
    raise SystemExit("P2P fallback block anchor missing")
m = m.replace(old_fallback, new_fallback, 1)
main.write_text(m)

manifest = root / "app/src/main/AndroidManifest.xml"
ms = manifest.read_text()
if 'android:extractNativeLibs=' not in ms:
    ms = ms.replace("<application", '<application android:extractNativeLibs="true"', 1)
manifest.write_text(ms)

print("DMSS native process bridge patched")
