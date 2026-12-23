package com.bulut.kamera

import android.util.Base64
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.net.URLDecoder
import java.util.zip.GZIPInputStream
import java.util.zip.InflaterInputStream

/**
 * Expands common camera QR transport wrappers without invoking vendor native SDKs.
 * It is deliberately bounded: QR data is untrusted input.
 */
internal object QrPayloadDecoder {
    private const val MAX_INPUT_BYTES = 64 * 1024
    private const val MAX_OUTPUT_BYTES = 256 * 1024
    private const val MAX_LAYERS = 4

    fun expand(input: String): List<String> {
        if (input.isBlank() || input.toByteArray(Charsets.UTF_8).size > MAX_INPUT_BYTES) return listOf(input)
        val found = linkedSetOf(input.trim())
        var frontier = listOf(input.trim())
        repeat(MAX_LAYERS) {
            val next = mutableListOf<String>()
            for (value in frontier) {
                val decodedUrl = runCatching { URLDecoder.decode(value, "UTF-8") }.getOrNull()
                if (!decodedUrl.isNullOrBlank() && decodedUrl != value && addBounded(found, decodedUrl)) next += decodedUrl

                val compact = value.trim()
                if (compact.length >= 16 && compact.length % 4 == 0 &&
                    compact.matches(Regex("[A-Za-z0-9_+/=-]+"))) {
                    val bytes = runCatching { Base64.decode(compact, Base64.DEFAULT) }.getOrNull()
                    if (bytes != null) {
                        val unwrapped = decompress(bytes)
                        if (unwrapped != null) {
                            val text = unwrapped.toString(Charsets.UTF_8).trim()
                            if (isReadablePayload(text) && addBounded(found, text)) next += text
                        } else {
                            val text = bytes.toString(Charsets.UTF_8).trim()
                            if (isReadablePayload(text) && addBounded(found, text)) next += text
                        }
                    }
                }
            }
            frontier = next
            if (frontier.isEmpty()) return@repeat
        }
        return found.toList()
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
        val useful = value.count { it == '{' || it == '[' || it == '<' || it == ':' || it.isLetterOrDigit() }
        return useful >= (value.length * 0.55).toInt()
    }

    private fun addBounded(target: MutableSet<String>, value: String): Boolean {
        if (value.toByteArray(Charsets.UTF_8).size > MAX_OUTPUT_BYTES || value.isBlank()) return false
        return target.add(value)
    }
}
