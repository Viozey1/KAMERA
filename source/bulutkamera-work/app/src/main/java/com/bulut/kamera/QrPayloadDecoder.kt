package com.bulut.kamera

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.net.URLDecoder
import java.util.zip.GZIPInputStream
import java.util.zip.InflaterInputStream

/**
 * Expands common camera QR transport wrappers without invoking vendor native SDKs.
 * QR data is untrusted input, so every decoding step is bounded.
 */
internal object QrPayloadDecoder {
    private const val MAX_INPUT_BYTES = 64 * 1024
    private const val MAX_OUTPUT_BYTES = 256 * 1024
    private const val MAX_LAYERS = 4

    data class HikvisionDevice(
        val name: String,
        val ip: String,
        val port: Int,
        val usernameEncrypted: String,
        val passwordEncrypted: String
    )

    data class HikvisionExport(val header: String, val devices: List<HikvisionDevice>)

    fun expand(input: String): List<String> {
        if (input.isBlank() || input.toByteArray(Charsets.UTF_8).size > MAX_INPUT_BYTES) return listOf(input)
        val found = linkedSetOf(input.trim())
        var frontier = listOf(input.trim())
        repeat(MAX_LAYERS) {
            val next = mutableListOf<String>()
            for (value in frontier) {
                if (value.contains("%")) {
                    val decodedUrl = runCatching { URLDecoder.decode(value, "UTF-8") }.getOrNull()
                    if (!decodedUrl.isNullOrBlank() && decodedUrl != value && addBounded(found, decodedUrl)) next += decodedUrl
                }
                val compact = value.trim()
                if (compact.length >= 8 &&
                    compact.matches(Regex("[A-Za-z0-9_+/=-]+"))) {
                    val bytes = runCatching { decodeBase64(compact) }.getOrNull()
                    if (bytes != null) {
                        val unwrapped = decompress(bytes)
                        val text = (unwrapped ?: bytes).toString(Charsets.UTF_8).trim()
                        if (isReadablePayload(text) && addBounded(found, text)) next += text
                    }
                }
            }
            frontier = next
            if (frontier.isEmpty()) return@repeat
        }
        return found.toList()
    }

    /**
     * Hikvision/HiLook local-device export QR formats:
     * QRC03010003, QRC01010001 and DVR/NVR010001.
     * Public metadata is decoded; encrypted credential fields remain ciphertext.
     */
    fun decodeHikvisionExport(input: String): HikvisionExport? {
        if (input.toByteArray(Charsets.UTF_8).size > MAX_INPUT_BYTES) return null
        val match = Regex("^(QRC03010003|QRC01010001|DVR/NVR010001)(.+)$", RegexOption.IGNORE_CASE)
            .matchEntire(input.trim()) ?: return null
        val header = match.groupValues[1].uppercase()
        val encoded = match.groupValues[2].trim()
        val bytes = runCatching { decodeBase64(encoded) }.getOrNull() ?: return null
        val plain = decompress(bytes)?.toString(Charsets.UTF_8)?.trim() ?: return null
        if (plain.isBlank() || plain.toByteArray(Charsets.UTF_8).size > MAX_OUTPUT_BYTES) return null

        val recordSeparator = if (plain.contains(36.toChar())) 36.toChar() else ";".first()
        val fieldSeparator = if (plain.contains("&")) "&" else ","
        val devices = plain.split(recordSeparator).mapNotNull { record ->
            val body = record.substringAfter(":", record).trim()
            val fields = body.split(fieldSeparator)
            if (fields.size < 7) return@mapNotNull null

            fun decodeText(value: String): String = runCatching {
                decodeBase64(value.trim()).toString(Charsets.UTF_8)
            }.getOrDefault(value).trim()

            val name = decodeText(fields[0]).ifBlank { "Hikvision / HiLook cihazı" }
            val ip = decodeText(fields[2])
            val port = fields[3].toIntOrNull() ?: return@mapNotNull null
            if (!ip.matches(Regex("^[A-Za-z0-9.:-]{3,64}$")) || port !in 1..65535) return@mapNotNull null

            HikvisionDevice(
                name = name,
                ip = ip,
                port = port,
                usernameEncrypted = fields[5].trim(),
                passwordEncrypted = fields[6].substringBefore(36.toChar()).trim()
            )
        }
        return devices.takeIf { it.isNotEmpty() }?.let { HikvisionExport(header, it) }
    }

    private fun decodeBase64(value: String): ByteArray? {
        val alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        val output = ByteArrayOutputStream()
        var buffer = 0
        var bitCount = 0
        for (char in value) {
            if (char.isWhitespace()) continue
            if (char == '=') break
            val index = when (char) {
                '-' -> 62
                '_' -> 63
                else -> alphabet.indexOf(char)
            }
            if (index < 0) return null
            buffer = (buffer shl 6) or index
            bitCount += 6
            if (bitCount >= 8) {
                bitCount -= 8
                output.write((buffer shr bitCount) and 0xff)
            }
        }
        return output.toByteArray().takeIf { it.isNotEmpty() }
    }

    private fun decompress(bytes: ByteArray): ByteArray? {
        val gzip = bytes.size >= 2 && bytes[0] == 0x1f.toByte() && bytes[1] == 0x8b.toByte()
        val zlib = bytes.size >= 2 && (bytes[0].toInt() and 0xff) == 0x78
        if (!gzip && !zlib) return null
        return runCatching {
            val stream = if (gzip) GZIPInputStream(ByteArrayInputStream(bytes))
                else InflaterInputStream(ByteArrayInputStream(bytes))
            stream.use { input ->
                val output = ByteArrayOutputStream()
                val buffer = ByteArray(4096)
                var total = 0
                while (true) {
                    val count = input.read(buffer)
                    if (count < 0) break
                    total += count
                    require(total <= MAX_OUTPUT_BYTES) { "QR decompressed payload too large" }
                    output.write(buffer, 0, count)
                }
                output.toByteArray()
            }
        }.getOrNull()
    }

    private fun isReadablePayload(value: String): Boolean {
        if (value.isBlank() || value.toByteArray(Charsets.UTF_8).size > MAX_OUTPUT_BYTES) return false
        val useful = value.count { it == "{"[0] || it == "["[0] || it == "<"[0] || it == ":"[0] || it.isLetterOrDigit() }
        return useful >= (value.length * 0.55).toInt()
    }

    private fun addBounded(target: MutableSet<String>, value: String): Boolean {
        if (value.toByteArray(Charsets.UTF_8).size > MAX_OUTPUT_BYTES || value.isBlank()) return false
        return target.add(value)
    }
}
