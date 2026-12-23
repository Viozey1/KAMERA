package com.bulut.kamera

import java.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.util.zip.GZIPInputStream
import java.net.URLDecoder

/**
 * Independent Dahua QR payload normalizer.
 *
 * Handles only formats that can be decoded without vendor secrets:
 * plain text, URL/query parameters, JSON, percent encoding, Base64 and gzip-wrapped
 * Base64. Encrypted DMSS share tokens are deliberately reported as opaque.
 */
internal object DahuaQrPayloadDecoder {
    data class Result(
        val serial: String?,
        val kind: Kind,
        val decodedLayers: Int
    )

    enum class Kind { DEVICE_SERIAL, DEVICE_SHARE, LOCAL_DEVICE, CLOUD_DEVICE, TEMP_PASSWORD, OPAQUE_OR_UNKNOWN }

    private val serialPattern = Regex("(?i)^[A-Z0-9]{15}$")
    private val serialKeys = setOf("sn", "serial", "serialnumber", "devicesn", "devsn", "devserial")
    private val tokenKeys = setOf("sharecode", "shareinfo", "sharetoken", "qrcontent", "qrcode", "content", "data")
    private val userKeys = setOf("username", "user", "deviceuser", "loginuser")
    private val passwordKeys = setOf("password", "passwd", "pwd", "devicepassword")
    private val kindKeys = setOf("type", "qrtype", "qrcode_type", "devicetype", "source")

    fun decode(input: String): Result? {
        val candidates = decodeLayers(input.trim())
        if (candidates.isEmpty()) return null
        var foundSerial: String? = null
        var kind = classify(input)
        for (candidate in candidates) {
            val json = extractJson(candidate)
            if (json != null) {
                val serial = findJsonString(json, serialKeys)
                if (serial != null && serialPattern.matches(serial.trim())) {
                    foundSerial = serial.trim().uppercase()
                    kind = classify(candidate, json)
                    break
                }
            }
            findSerial(candidate)?.let {
                foundSerial = it
                kind = classify(candidate)
                break
            }
            val params = parseParameters(candidate)
            params.entries.firstOrNull { normalizeKey(it.key) in serialKeys }?.value
                ?.takeIf { serialPattern.matches(it.trim()) }?.let {
                    foundSerial = it.trim().uppercase()
                    kind = classify(candidate)
                    break
                }
        }
        if (foundSerial == null && kind == Kind.OPAQUE_OR_UNKNOWN) return null
        return Result(foundSerial, kind, (candidates.size - 1).coerceAtLeast(0))
    }

    private fun decodeLayers(input: String): List<String> {
        val seen = linkedSetOf<String>()
        var frontier = listOf(input)
        repeat(5) {
            val next = mutableListOf<String>()
            for (value in frontier) {
                if (value.isBlank() || !seen.add(value)) continue
                val decodedUrl = runCatching { URLDecoder.decode(value, "UTF-8") }.getOrNull()
                if (!decodedUrl.isNullOrBlank() && decodedUrl != value) next += decodedUrl
                parseParameters(value).values.filter { it.length >= 8 }.forEach { next += it }
                val token = value.trim().substringAfterLast('/').substringBefore('?').ifBlank { value.trim() }
                val bytes = runCatching { Base64.getUrlDecoder().decode(token) }.getOrNull()
                    ?: runCatching { Base64.getDecoder().decode(token) }.getOrNull()
                if (bytes != null && bytes.isNotEmpty()) {
                    val gzipText = if (bytes.size > 2 && bytes[0] == 0x1f.toByte() && bytes[1] == 0x8b.toByte()) {
                        runCatching { GZIPInputStream(ByteArrayInputStream(bytes)).bufferedReader().use { it.readText() } }.getOrNull()
                    } else null
                    val text = bytes.toString(Charsets.UTF_8).takeIf { decoded ->
                        decoded.any { it == '{' || it == ':' || it.isLetterOrDigit() } &&
                            decoded.count { it == '\u0000' } < decoded.length / 8
                    }
                    (gzipText ?: text)?.let { next += it }
                }
            }
            frontier = next.distinct().take(32)
        }
        return seen.toList()
    }

    private fun extractJson(value: String): Any? {
        val startObj = value.indexOf('{')
        val startArray = value.indexOf('[')
        val start = listOf(startObj, startArray).filter { it >= 0 }.minOrNull() ?: return null
        val json = value.substring(start).trim()
        return runCatching {
            if (json.startsWith("{")) JSONObject(json) else JSONArray(json)
        }.getOrNull()
    }

    private fun findJsonString(root: Any?, keys: Set<String>): String? = when (root) {
        is JSONObject -> {
            val it = root.keys()
            var result: String? = null
            while (it.hasNext() && result == null) {
                val key = it.next()
                val value = root.opt(key)
                if (normalizeKey(key) in keys && value is String && value.isNotBlank()) result = value
                else result = findJsonString(value, keys)
            }
            result
        }
        is JSONArray -> (0 until root.length()).firstNotNullOfOrNull { findJsonString(root.opt(it), keys) }
        else -> null
    }

    private fun findSerial(value: String): String? {
        val patterns = listOf(
            Regex("(?i)(?:sn|serial(?:number)?|device[_-]?sn)\\s*[:=]\\s*[\\\"']?([A-Z0-9]{15})"),
            Regex("(?i)(?:^|[^A-Z0-9])([A-Z0-9]{15})(?:$|[^A-Z0-9])")
        )
        return patterns.firstNotNullOfOrNull { it.find(value)?.groupValues?.getOrNull(1) }
            ?.takeIf { serialPattern.matches(it) }?.uppercase()
    }

    private fun parseParameters(value: String): Map<String, String> {
        val query = value.substringAfter('?', value)
        return query.split('&', ';').mapNotNull { part ->
            val index = part.indexOf('=')
            if (index <= 0) null else URLDecoder.decode(part.substring(0, index), "UTF-8") to
                URLDecoder.decode(part.substring(index + 1), "UTF-8")
        }.toMap()
    }

    private fun classify(value: String, json: Any? = null): Kind {
        val params = parseParameters(value)
        val text = (value + " " + findJsonString(json, kindKeys).orEmpty()).lowercase()
        return when {
            text.contains("temp") || text.contains("password") || params.keys.any { normalizeKey(it) in passwordKeys } -> Kind.TEMP_PASSWORD
            text.contains("share") || params.keys.any { normalizeKey(it) in tokenKeys } -> Kind.DEVICE_SHARE
            text.contains("local") -> Kind.LOCAL_DEVICE
            text.contains("cloud") || text.contains("dmss") -> Kind.CLOUD_DEVICE
            findSerial(value) != null -> Kind.DEVICE_SERIAL
            else -> Kind.OPAQUE_OR_UNKNOWN
        }
    }

    private fun normalizeKey(value: String) = value.lowercase().replace(Regex("[^a-z0-9]"), "")
}
