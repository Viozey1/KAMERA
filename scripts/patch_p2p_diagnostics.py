from pathlib import Path
ROOT = Path("source/bulutkamera-work")
MAIN = ROOT / "app/src/main/java/com/bulut/kamera/MainActivity.kt"
TUNNEL = ROOT / "app/src/main/java/com/bulut/kamera/P2pTunnel.kt"
s = MAIN.read_text()
t = TUNNEL.read_text()

if "import java.net.InetSocketAddress" not in s:
    package_line = next((line for line in s.splitlines() if line.startswith("package ")), None)
    if package_line is None:
        raise SystemExit("MainActivity package declaration not found")
    s = s.replace(package_line, package_line + "\n\nimport java.net.Socket\nimport java.net.InetSocketAddress", 1)

marker = '    fun lastError(): String = errorMessage.ifBlank { "DMSS P2P bağlantısı kurulamadı" }\n'
if "fun diagnostics(): String" not in t:
    if marker not in t: raise SystemExit("P2pTunnel insertion point not found")
    t = t.replace(marker, marker + '''
    /** Son motor çıktıları; parola gibi gizli bilgiler yazdırılmaz. */
    fun diagnostics(): String = synchronized(diagnosticLines) {
        diagnosticLines.takeLast(12).joinToString("\\n")
    }

''', 1)

old = "            var alternateStreamTried = false\n            exo.addListener(object : Player.Listener {"
new = "            var alternateStreamTried = false\n            var firstStreamError = \"\"\n            var firstFrameRendered = false\n            exo.addListener(object : Player.Listener {"
if old not in s: raise SystemExit("alternate-stream insertion point not found")
s = s.replace(old, new, 1)

old = """                        Player.STATE_READY -> {
                            loading.visibility = View.GONE
                            errorOverlay.visibility = View.GONE
                        }"""
new = """                        Player.STATE_READY -> {
                            loading.visibility = View.GONE
                            errorOverlay.visibility = View.GONE
                            if (p2p) statusView.text = "P2P RTSP hazır: kanal ${channel.number}, yerel port ${P2pTunnel.LOCAL_PORT + index}. Video boyutu bekleniyor."
                        }"""
if old not in s: raise SystemExit("READY block not found")
s = s.replace(old, new, 1)

old = """                override fun onPlayerError(error: PlaybackException) {
                    if (p2p && !alternateStreamTried) {"""
new = """                override fun onVideoSizeChanged(videoSize: androidx.media3.common.VideoSize) {
                    if (p2p) statusView.text = "P2P video bilgisi alındı: kanal ${channel.number}, ${videoSize.width}x${videoSize.height}."
                }
                override fun onRenderedFirstFrame() {
                    if (p2p) {
                        firstFrameRendered = true
                        errorOverlay.visibility = View.GONE
                        loading.visibility = View.GONE
                    }
                }
                override fun onPlayerError(error: PlaybackException) {
                    val detail = (error.message ?: error.cause?.message ?: error.errorCodeName).take(220)
                    if (p2p && !alternateStreamTried) {
                        firstStreamError = detail"""
if old not in s: raise SystemExit("Player error block not found")
s = s.replace(old, new, 1)

old = """                        errorOverlay.text = "RTSP hata: ${error.errorCodeName}"
                        errorOverlay.visibility = View.VISIBLE
                        statusView.text = "Kanal ${channel.number} bağlantı hatası: ${error.errorCodeName}"
"""
new = """                        errorOverlay.text = "RTSP hata: ${error.errorCodeName}\\n${detail}"
                        errorOverlay.visibility = View.VISIBLE
                        statusView.text = "Kanal ${channel.number} RTSP hatası: ${detail}" +
                            if (firstStreamError.isNotBlank()) "\\nİlk akış: $firstStreamError" else ""
"""
if old not in s: raise SystemExit("Final RTSP error display block not found")
s = s.replace(old, new, 1)

old = """            handler.postDelayed({
                if (multiPlayers.any { it.second === exo }) exo.prepare()
            }, index * 650L)
"""
new = """            handler.postDelayed({
                if (multiPlayers.any { it.second === exo }) exo.prepare()
            }, index * 650L)

            if (p2p) {
                val diagnosticPort = streamPort
                handler.postDelayed({
                    if (multiPlayers.any { it.second === exo } &&
                        exo.playbackState != Player.STATE_READY &&
                        exo.playbackState != Player.STATE_ENDED) {
                        Thread {
                            val socketResult = runCatching {
                                Socket().use { socket ->
                                    socket.connect(InetSocketAddress("127.0.0.1", diagnosticPort), 1800)
                                    "TCP AÇIK"
                                }
                            }.fold({ it }, { "TCP KAPALI: ${it.javaClass.simpleName}: ${it.message ?: "bağlantı reddedildi"}" })
                            val engineLog = P2pTunnel.diagnostics().ifBlank { "Motor günlüğü boş." }
                            handler.post {
                                if (multiPlayers.any { it.second === exo } &&
                                    exo.playbackState != Player.STATE_READY) {
                                    loading.visibility = View.GONE
                                    errorOverlay.text = "Görüntü gelmedi\\n127.0.0.1:$diagnosticPort\\n$socketResult"
                                    errorOverlay.visibility = View.VISIBLE
                                    statusView.text = "P2P teşhis — kanal ${channel.number}\\n" +
                                        "RTSP: ${if (sub) "alt" else "ana"} akış\\n$socketResult\\n" +
                                        engineLog.takeLast(900)
                                }
                            }
                        }.start()
                    }
                }, 22_000L + index * 650L)
                handler.postDelayed({
                    if (multiPlayers.any { it.second === exo } &&
                        exo.playbackState == Player.STATE_READY && !firstFrameRendered) {
                        loading.visibility = View.GONE
                        errorOverlay.text = "RTSP hazır ancak ilk video karesi görüntü alanına ulaşmadı.\\nAkış boyutu: ${exo.videoSize.width}x${exo.videoSize.height}\\nP2P görüntü yüzeyi kontrolü."
                        errorOverlay.visibility = View.VISIBLE
                    }
                }, 25_000L + index * 650L)
            }
"""
if old not in s: raise SystemExit("Delayed prepare block not found")
s = s.replace(old, new, 1)

MAIN.write_text(s)
TUNNEL.write_text(t)
print("P2P diagnostics patch applied")
