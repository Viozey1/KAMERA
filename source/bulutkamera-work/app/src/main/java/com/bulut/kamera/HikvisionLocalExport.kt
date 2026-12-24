package com.bulut.kamera

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.charset.CodingErrorAction
import java.util.Base64
import java.util.zip.InflaterInputStream

/** Local-device metadata only. Export password, encrypted credentials and timestamp are never read. */
object HikvisionLocalExport {
    data class Device(val name: String, val host: String, val sdkPort: Int)
    private const val LIMIT = 16 * 1024
    private const val MAX_DEVICES = 32

    fun decode(raw: String): List<Device> {
        if (raw.length > LIMIT ||
            !(raw.startsWith("QRC03010002") || raw.startsWith("QRC03010003"))) return emptyList()
        return runCatching {
            val envelope = decodeBase64(raw.substring(11).trim())
            val text = InflaterInputStream(ByteArrayInputStream(envelope)).use { stream ->
                val out = ByteArrayOutputStream()
                val buffer = ByteArray(4096)
                while (true) {
                    val n = stream.read(buffer)
                    if (n < 0) break
                    if (out.size() + n > LIMIT) return emptyList()
                    out.write(buffer, 0, n)
                }
                strictText(out.toByteArray())
            }
            val fields = text.split(':', limit = 4)
            if (fields.size !in 2..3) return emptyList()
            val records = fields[1].split('$').filter { it.isNotBlank() }
            if (records.size !in 1..MAX_DEVICES) return emptyList()
            records.map { record ->
                val columns = record.split('&')
                if (columns.size != 7) return emptyList()
                val name = strictText(decodeBase64(columns[0]))
                val host = strictText(decodeBase64(columns[2]))
                val port = columns[3].toIntOrNull() ?: return emptyList()
                if (name.length !in 1..128 || name.any { it.isISOControl() } ||
                    !validHost(host) || port !in 1..65535) return emptyList()
                Device(name, host, port)
            }.distinct()
        }.getOrDefault(emptyList())
    }

    private fun decodeBase64(raw: String): ByteArray =
        Base64.getDecoder().decode(raw + "=".repeat((4 - raw.length % 4) % 4))

    private fun strictText(bytes: ByteArray): String =
        Charsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(bytes)).toString()

    private fun validHost(host: String): Boolean =
        host.length in 1..253 && host.split('.').all {
            it.length in 1..63 && it.matches(Regex("[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"))
        }
}
