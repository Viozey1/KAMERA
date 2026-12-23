package com.bulut.kamera

import java.io.ByteArrayInputStream
import java.net.URLDecoder
import java.util.Base64
import java.util.zip.GZIPInputStream
import org.json.JSONArray
import org.json.JSONObject

/**
 * Dahua/DMSS QR payload normalizer.
 *
 * Supports formats that can be decoded without vendor secrets: plain serials,
 * URLs/query parameters, nested JSON, percent encoding, Base64/Base64URL and
 * gzip-wrapped Base64. Encrypted DMSS share payloads remain opaque until their
 * vendor key/algorithm or a documented plaintext sample is available.
 */
internal object DahuaQrPayloadDecoder {
    data class Result(val serial: String?, val kind: Kind, val decodedLayers: Int)
    enum class Kind { DEVICE_SERIAL, DEVICE_SHARE, LOCAL_DEVICE, CLOUD_DEVICE, TEMP_PASSWORD, OPAQUE_OR_UNKNOWN }

    private val serialPattern = Regex("(?i)^[A-Z0-9]{15}$")
    private val serialKeys = setOf("sn", "serial", "serialnumber", "devicesn", "devsn", "devserial", "dvrserial")
    private val tokenKeys = setOf("sharecode", "shareinfo", "sharetoken", "qrcontent", "qrcode", "content", "data", "shareid")
    private val passwordKeys = setOf("password", "passwd", "pwd", "devicepassword", "temppassword", "verifycode")
    private val kindKeys = setOf("type", "qrtype", "qrcodetype", "devicetype", "source", "mode")

    fun decode(input: String): Result? {
        val candidates = decodeLayers(input.trim())
        if (candidates.isEmpty()) return null
        var serial: String? = null
        var kind = classify(input)
        for (candidate in candidates) {
            val json = extractJson(candidate)
            val jsonSerial = findJsonValue(json, serialKeys)
            val candidateSerial = jsonSerial?.let(::normalizeSerial) ?: findSerial(candidate)
                ?: findParameter(candidate, serialKeys)?.let(::normalizeSerial)
            if (candidateSerial != null) {
                serial = candidateSerial
                kind = classify(candidate, json)
                if (kind == Kind.OPAQUE_OR_UNKNOWN) kind = Kind.DEVICE_SERIAL
                break
            }
            val candidateKind = classify(candidate, json)
            if (candidateKind != Kind.OPAQUE_OR_UNKNOWN) kind = candidateKind
        }
        if (serial == null && kind == Kind.OPAQUE_OR_UNKNOWN) return null
        return Result(serial, if (serial != null && kind == Kind.OPAQUE_OR_UNKNOWN) Kind.DEVICE_SERIAL else kind,
            (candidates.size - 1).coerceAtLeast(0))
    }

    private fun decodeLayers(input: String): List<String> {
        val seen = linkedSetOf<String>()
        var frontier = listOf(input)
        repeat(6) {
            val next = mutableListOf<String>()
            for (value in frontier) {
                if (value.isBlank() || !seen.add(value)) continue
                val urlDecoded = runCatching { URLDecoder.decode(value, "UTF-8") }.getOrNull()
                if (!urlDecoded.isNullOrBlank() && urlDecoded != value) next.add(urlDecoded)
                for (part in parseParameters(value).values) if (part.length >= 4) next.add(part)
                val token = value.trim().substringAfterLast('/').substringBefore('?').substringBefore('#')
                    .ifBlank { value.trim() }
                val bytes = decodeBase64(token)
                if (bytes != null && bytes.isNotEmpty()) {
                    val expanded = inflateGzip(bytes)
                    val decoded = bytes.toString(Charsets.UTF_8)
                    if (expanded != null) next.add(expanded)
                    if (looksLikeText(decoded)) next.add(decoded)
                }
            }
            frontier = next.distinct().take(64)
        }
        return seen.toList()
    }

    private fun decodeBase64(value: String): ByteArray? {
        val cleaned = value.trim().replace('-', '+').replace('_', '/')
        if (cleaned.length < 8 || !cleaned.matches(Regex("[A-Za-z0-9+/]*={0,2}"))) return null
        val padded = cleaned + "=".repeat((4 - cleaned.length % 4) % 4)
        return runCatching { Base64.getDecoder().decode(padded) }.getOrNull()
    }

    private fun inflateGzip(bytes: ByteArray): String? {
        if (bytes.size < 2 || bytes[0] != 0x1f.toByte() || bytes[1] != 0x8b.toByte()) return null
        return runCatching {
            GZIPInputStream(ByteArrayInputStream(bytes)).bufferedReader(Charsets.UTF_8).use { it.readText() }
        }.getOrNull()
    }

    private fun looksLikeText(value: String): Boolean =
        value.isNotBlank() && value.any { it.isLetterOrDigit() || it in "{}[]:=&?_" } &&
            value.count { it == '\u0000' } < value.length / 8

    private fun extractJson(value: String): Any? {
        val starts = listOf(value.indexOf('{'), value.indexOf('[')).filter { it >= 0 }
        val start = starts.minOrNull() ?: return null
        val json = value.substring(start).trim()
        return runCatching { if (json.startsWith("{")) JSONObject(json) else JSONArray(json) }.getOrNull()
    }

    private fun findJsonValue(root: Any?, keys: Set<String>): String? = when (root) {
        is JSONObject -> {
            val iterator = root.keys()
            var found: String? = null
            while (iterator.hasNext() && found == null) {
                val key = iterator.next()
                val value = root.opt(key)
                if (normalizeKey(key) in keys && value != null && value !is JSONObject && value !is JSONArray) {
                    found = value.toString()
                } else found = findJsonValue(value, keys)
            }
            found
        }
        is JSONArray -> {
            var found: String? = null
            var index = 0
            while (index < root.length() && found == null) {
                found = findJsonValue(root.opt(index), keys)
                index++
            }
            found
        }
        else -> null
    }

    private fun findSerial(value: String): String? {
        val patterns = listOf(
            Regex("(?i)(?:sn|serial(?:number)?|device[_-]?sn|dvr[_-]?sn)\\s*[:=]\\s*[\\\"']?([A-Z0-9]{15})"),
            Regex("(?i)(?:^|[^A-Z0-9])([A-Z0-9]{15})(?:$|[^A-Z0-9])")
        )
        for (pattern in patterns) {
            val found = pattern.find(value)?.groupValues?.getOrNull(1)?.let(::normalizeSerial)
            if (found != null) return found
        }
        return null
    }

    private fun findParameter(value: String, keys: Set<String>): String? {
        for ((key, item) in parseParameters(value)) {
            if (normalizeKey(key) in keys) return item
        }
        return null
    }

    private fun parseParameters(value: String): Map<String, String> {
        val query = value.substringAfter('?', value).substringBefore('#')
        val result = linkedMapOf<String, String>()
        for (part in query.split('&', ';')) {
            val index = part.indexOf('=')
            if (index <= 0) continue
            val key = runCatching { URLDecoder.decode(part.substring(0, index), "UTF-8") }.getOrNull() ?: continue
            val item = runCatching { URLDecoder.decode(part.substring(index + 1), "UTF-8") }.getOrNull() ?: continue
            result[key] = item
        }
        return result
    }

    private fun classify(value: String, json: Any? = null): Kind {
        val params = parseParameters(value)
        val labels = buildString {
            append(value.lowercase())
            append(' ')
            append(findJsonValue(json, kindKeys).orEmpty().lowercase())
            for (key in params.keys) append(' ').append(key.lowercase())
        }
        return when {
            labels.contains("temp") || labels.contains("verifycode") ||
                params.keys.any { normalizeKey(it) in passwordKeys } -> Kind.TEMP_PASSWORD
            labels.contains("share") || params.keys.any { normalizeKey(it) in tokenKeys } -> Kind.DEVICE_SHARE
            labels.contains("local") -> Kind.LOCAL_DEVICE
            labels.contains("cloud") || labels.contains("dmss") || labels.contains("easy4ip") -> Kind.CLOUD_DEVICE
            findSerial(value) != null -> Kind.DEVICE_SERIAL
            else -> Kind.OPAQUE_OR_UNKNOWN
        }
    }

    private fun normalizeSerial(value: String): String? =
        value.trim().trim('"', '\'', ' ', '\n', '\r').uppercase().takeIf { serialPattern.matches(it) }

    private fun normalizeKey(value: String): String = value.lowercase().replace(Regex("[^a-z0-9]"), "")
}
