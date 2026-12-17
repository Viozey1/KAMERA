from pathlib import Path

ROOT = Path("source/bulutkamera-work")
TUNNEL = ROOT / "app/src/main/java/com/bulut/kamera/P2pTunnel.kt"
MAIN = ROOT / "app/src/main/java/com/bulut/kamera/MainActivity.kt"
TEST = ROOT / "app/src/test/java/com/bulut/kamera/P2pTunnelLogParserTest.kt"
MARK = "P2P_PORT_PARSER_RETRY_V1"

s = TUNNEL.read_text(encoding="utf-8")
if MARK not in s:
    anchor = '    fun available(context: android.content.Context): Boolean {'
    if anchor not in s:
        raise SystemExit("P2pTunnel.available anchor missing")
    helpers = r'''
    @Volatile private var activePorts: Set<Int> = emptySet()
    private val droppedPorts = java.util.Collections.synchronizedList(mutableListOf<String>())

    internal fun parseListeningPorts(line: String): Set<Int> {
        val match = Regex("""Listening\\s+on\\s+:\\s*([0-9,\\s]+)""", RegexOption.IGNORE_CASE).find(line) ?: return emptySet()
        return match.groupValues[1].split(',').mapNotNull { it.trim().toIntOrNull() }.toSet()
    }

    internal fun parseDroppedPort(line: String): String? {
        val match = Regex("""Dropping\\s+([^\\s:]+):(\\d+)\\s*\\(([^)]*)\\)""", RegexOption.IGNORE_CASE).find(line) ?: return null
        return match.groupValues[1] + ":" + match.groupValues[2] + " (" + match.groupValues[3] + ")"
    }

    fun activeRtspPortCount(): Int = activePorts.count { it >= LOCAL_PORT && it < LOCAL_PORT + 9 }

    fun portStatus(): String {
        val active = activePorts.sorted().joinToString(", ").ifBlank { "yok" }
        val dropped = synchronized(droppedPorts) { droppedPorts.distinct().joinToString(", ") }.ifBlank { "yok" }
        return "Ayakta portlar: " + active + " | Düşen portlar: " + dropped
    }

    /** P2P_PORT_PARSER_RETRY_V1 */
'''
    s = s.replace(anchor, helpers + "\n" + anchor, 1)
    old = '''                                if (line.contains("Listening on :$LOCAL_PORT") ||
                                    line.contains("Listening on $LOCAL_PORT ->")) {
                                    currentStatus = STATUS_READY
                                }'''
    new = '''                                parseDroppedPort(clean)?.let { droppedPorts.add(it) }
                                val listening = parseListeningPorts(clean)
                                if (listening.isNotEmpty()) {
                                    activePorts = listening
                                    if (LOCAL_PORT in listening && 18080 in listening) {
                                        currentStatus = STATUS_READY
                                    } else {
                                        val missing = listOf(LOCAL_PORT, 18080).filterNot { it in listening }
                                        errorMessage = "P2P gerekli portlar eksik: " + missing + " | " + portStatus()
                                        currentStatus = STATUS_ERROR
                                        process.destroy()
                                    }
                                }'''
    if old not in s:
        raise SystemExit("P2pTunnel Listening log anchor missing")
    s = s.replace(old, new, 1)
    old = '''        diagnosticLines.clear()
        return try {'''
    new = '''        diagnosticLines.clear()
        activePorts = emptySet()
        droppedPorts.clear()
        return try {'''
    if old not in s:
        raise SystemExit("P2pTunnel diagnostic reset anchor missing")
    s = s.replace(old, new, 1)
    old = '''    fun lastError(): String = errorMessage.ifBlank { "DMSS P2P bağlantısı kurulamadı" }'''
    new = '''    fun lastError(): String = errorMessage.ifBlank { "DMSS P2P bağlantısı kurulamadı" } + " | " + portStatus()'''
    if old not in s:
        raise SystemExit("P2pTunnel.lastError anchor missing")
    s = s.replace(old, new, 1)
    P2P_EXIT_MARK = 'errorMessage = "DMSS işlemi kapandı (kod $exit)"'
    if P2P_EXIT_MARK not in s:
        raise SystemExit("P2pTunnel process exit anchor missing")
    s = s.replace(P2P_EXIT_MARK, P2P_EXIT_MARK + '\n                        errorMessage += " | " + portStatus()', 1)
    P = TUNNEL
    P.write_text(s, encoding="utf-8")

m = MAIN.read_text(encoding="utf-8")
if MARK not in m:
    old = '''        val streams = channels.ifEmpty { listOf(DahuaChannelDiscovery.Channel(1, "Kanal 1")) }
            .take(MAX_SIMULTANEOUS_CAMERAS)'''
    new = '''        val streams = channels.ifEmpty { listOf(DahuaChannelDiscovery.Channel(1, "Kanal 1")) }
            .take(if (p2p) P2pTunnel.activeRtspPortCount().coerceAtLeast(1) else MAX_SIMULTANEOUS_CAMERAS)'''
    if old not in m:
        raise SystemExit("P2P channel grid limit anchor missing")
    m = m.replace(old, new, 1)
    MAIN.write_text(m, encoding="utf-8")

TEST.parent.mkdir(parents=True, exist_ok=True)
test = TEST.read_text(encoding="utf-8") if TEST.exists() else ""
if MARK not in test:
    test = """package com.bulut.kamera

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class P2pTunnelLogParserTest {
    @Test fun parsesListeningPorts() {
        assertEquals(setOf(1554, 1555, 1556, 18080), P2pTunnel.parseListeningPorts("Listening on :1554, 1555, 1556, 18080"))
    }
    @Test fun parsesDroppedPort() {
        assertEquals("ABCD1234:18080 (address already in use)", P2pTunnel.parseDroppedPort("[-] Dropping ABCD1234:18080 (address already in use)"))
    }
    @Test fun ignoresUnrelatedLines() {
        assertEquals(emptySet<Int>(), P2pTunnel.parseListeningPorts("Starting tunnel"))
        assertNull(P2pTunnel.parseDroppedPort("Listening on :1554, 18080"))
    }
    // P2P_PORT_PARSER_RETRY_V1
}
"""
    TEST.write_text(test, encoding="utf-8")

print("P2P port log parser and active-channel limit applied")
