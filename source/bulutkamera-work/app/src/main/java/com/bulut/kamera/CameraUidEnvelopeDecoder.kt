package com.bulut.kamera

import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.net.URLDecoder
import java.nio.ByteBuffer
import java.nio.charset.CodingErrorAction
import java.util.Base64
import java.util.zip.GZIPInputStream

/** Independent UID-only format reader. No network, native code or credential extraction. */
internal object CameraUidEnvelopeDecoder {
    private const val LIMIT = 16 * 1024
    private val uid = Regex("[A-Za-z0-9][A-Za-z0-9._-]{4,63}")
    private val dahua = Regex("[A-Za-z0-9]{15}")
    private val ids = setOf("uid", "did", "sn", "serial", "serialnumber", "devicesn", "devsn",
        "deviceserial", "devserial", "sncode", "deviceserialno", "devserialno", "dvrserial",
        "devid", "deviceid", "deviceuid", "devno", "p2puid", "p2pid", "cameraid", "cid", "hwid")
    private val serials = setOf("sn", "serial", "serialnumber", "devicesn", "devsn",
        "deviceserial", "devserial", "sncode", "deviceserialno", "devserialno", "dvrserial")
    private val brandKeys = setOf("brand", "vendor", "manufacturer", "app", "source", "clientname", "appname")
    private val wrappers = setOf("data", "payload", "content", "qrcode", "deviceinfo")
    private val shareKeys = setOf("sharecode", "shareinfo", "sharetoken", "shareid", "sharedata", "sharedinfo",
        "temppassword", "temppwd", "verifycode", "securitycode", "sharepassword")
    private fun key(s: String) = s.lowercase(java.util.Locale.ROOT).filter { it.isLetterOrDigit() }

    sealed class Match {
        data class Uid(val id: String, val vendor: String? = null, val name: String? = null,
            val type: String? = null, val host: String? = null, val port: Int? = null) : Match()
        data class Dahua(val text: String) : Match()
        data class XmeyeShare(val url: String) : Match()
        data class Protected(val vendor: String) : Match()
        data class HikvisionLocal(val devices: List<HikvisionLocalExport.Device>) : Match()
        object Ambiguous : Match()
    }

    fun inspect(input: String): Match? = inspect(input.trim(), 0, true)

    private fun inspect(raw: String, depth: Int, allowPlain: Boolean): Match? {
        if (depth > 5 || raw.isBlank() || raw.length > LIMIT) return null
        if (XmeyeShareRoute.recognizes(raw)) return Match.XmeyeShare(raw)
        if (raw.startsWith("QRC03010002") || raw.startsWith("QRC03010003")) {
            val devices = HikvisionLocalExport.decode(raw)
            return if (devices.isEmpty()) Match.Protected("Hikvision") else Match.HikvisionLocal(devices)
        }
        if (raw.startsWith("V380^", true)) {
            val fields = raw.split('^')
            return fields.getOrNull(1)?.takeIf { fields.size >= 3 && it.matches(Regex("[0-9]{5,20}")) }
                ?.let { Match.Uid(it, "V380") }
        }
        val prefix = raw.substringBefore(':')
        val fields = raw.substringAfter(':', "").split('&')
        if (dahua.matches(prefix) && fields.size >= 7 && fields[3].toIntOrNull()?.let { it in 1..65535 } == true) {
            val name = readableField(fields[0])
            val host = readableField(fields[2])
            val type = fields[1].takeIf { it.length in 1..64 }
            return Match.Uid(prefix.uppercase(java.util.Locale.ROOT), "Dahua", name, type, host, fields[3].toInt())
        }
        val structured = mutableListOf<Pair<String, String>>()
        var nodes = 0
        fun walk(value: Any?, depth: Int) {
            if (depth > 12 || ++nodes > 256) return
            when (value) {
                is JSONObject -> {
                    val it = value.keys()
                    while (it.hasNext() && nodes <= 256) {
                        val k = it.next()
                        val child = value.opt(k)
                        if (child is String || child is Number) structured.add(key(k) to child.toString())
                        else if (child is JSONObject || child is JSONArray) walk(child, depth + 1)
                        nodes++
                    }
                }
                is JSONArray -> for (i in 0 until minOf(value.length(), 256)) walk(value.opt(i), depth + 1)
            }
        }
        if (raw.startsWith("{") || raw.startsWith("[")) {
            // Bound JSON nesting before the platform parser (including malformed inputs).
            var nesting = 0
            var quoted = false
            var escape = false
            for (c in raw) {
                if (escape) { escape = false; continue }
                if (quoted && c == '\\') { escape = true; continue }
                if (c == '"') { quoted = !quoted; continue }
                if (!quoted && (c == '{' || c == '[') && ++nesting > 12) return null
                if (!quoted && (c == '}' || c == ']')) nesting--
            }
            val json = runCatching { if (raw.startsWith("{")) JSONObject(raw) else JSONArray(raw) }.getOrNull() ?: return null
            walk(json, 0)
            if (nodes > 256) return Match.Ambiguous
        } else {
            val parts = if (raw.contains("://")) raw.substringAfter('?', "").substringBefore('#') else raw
            val pairs = parts.split('&', ';', '\n')
            for (part in pairs) {
                val separator = part.indexOf('=').takeIf { it >= 0 } ?: part.indexOf(':')
                if (separator <= 0) continue
                val k = key(part.substring(0, separator))
                val v = unescape(part.substring(separator + 1).trim().trim('"', '\''))
                if (v != null) structured.add(k to v)
            }
        }
        val brand = structured.filter { it.first in brandKeys }.mapNotNull { (_, v) ->
            when (key(v)) {
                "dahua", "dmss", "gdmss", "idmss", "smartpss", "easy4ip" -> "Dahua"
                "xmeye", "icsee", "icseepro", "xiongmai" -> "XMEye"
                "hikvision", "hikconnect" -> "Hikvision"
                "v380", "v380pro" -> "V380"
                else -> null
            }
        }.distinct()
        if (brand.size > 1) return Match.Ambiguous
        val vendor = brand.singleOrNull()
        val candidates = structured.filter { (k, v) -> k in ids && uid.matches(v) }
        val distinct = candidates.map { it.second }.distinct()
        // Dahua can legitimately contain both a hardware serial and a separate cloud device ID.
        val serialCandidates = candidates.filter { (k, v) -> k in serials && dahua.matches(v) }.map { it.second.uppercase(java.util.Locale.ROOT) }.distinct()
        val dahuaContext = vendor == "Dahua" || (vendor == null && serialCandidates.isNotEmpty())
        if (serialCandidates.size > 1 || (distinct.size > 1 && !(dahuaContext && serialCandidates.size == 1 && distinct.size == 2)))
            return Match.Ambiguous
        if (dahuaContext && (serialCandidates.isNotEmpty() || structured.any { it.first in shareKeys } || candidates.any { it.first in setOf("deviceid", "did", "hwid", "p2pid", "p2puid") })) return Match.Dahua(raw)
        if (structured.any { it.first in shareKeys }) {
            // An explicitly identified DMSS share must retain its existing share route.
            if (vendor == null && distinct.isEmpty()) return Match.Dahua(raw)
            return Match.Protected(vendor ?: "Bilinmeyen üretici")
        }
        if (distinct.size == 1) return Match.Uid(distinct.single(), vendor)
        val wrapped = structured.filter { it.first in wrappers }.mapNotNull {
            inspect(it.second, depth + 1, false)
        }.distinct()
        if (wrapped.size > 1) return Match.Ambiguous
        wrapped.singleOrNull()?.let { return it }
        if (allowPlain) {
            if (dahua.matches(raw) && raw.any { it.isLetter() })
                return Match.Dahua(raw)
            if (raw.matches(Regex("[A-Za-z0-9]{16,32}|[0-9]{5,20}|[A-Za-z0-9]{3,16}[-_][A-Za-z0-9]{4,24}(?:[-_][A-Za-z0-9]{3,12})?")))
                return Match.Uid(raw)
        }
        val decoded = decodeText(raw)
        if (decoded != null && decoded != raw) return inspect(decoded.trim(), depth + 1, false)
        if ('%' in raw) unescape(raw)?.takeIf { it != raw }?.let { return inspect(it, depth + 1, false) }
        return null
    }

    private fun unescape(s: String): String? =
        runCatching { URLDecoder.decode(s.replace("+", "%2B"), "UTF-8") }.getOrNull()

    private fun readableField(raw: String): String? =
        (decodeText(raw)?.takeIf { it.isNotBlank() } ?: raw).takeIf { it.length in 1..256 && it.none { c -> c.isISOControl() } }

    private fun decodeText(raw: String): String? {
        if (raw.length !in 8..LIMIT || !raw.matches(Regex("[A-Za-z0-9+/_-]+={0,2}"))) return null
        return runCatching {
            val normalized = raw.replace('-', '+').replace('_', '/')
            var bytes = Base64.getDecoder().decode(normalized + "=".repeat((4 - normalized.length % 4) % 4))
            if (bytes.size >= 2 && bytes[0] == 0x1f.toByte() && bytes[1] == 0x8b.toByte()) {
                bytes = GZIPInputStream(ByteArrayInputStream(bytes)).use { stream ->
                    val out = ByteArrayOutputStream()
                    val buffer = ByteArray(4096)
                    while (true) {
                        val n = stream.read(buffer)
                        if (n < 0) break
                        if (out.size() + n > LIMIT) return null
                        out.write(buffer, 0, n)
                    }
                    out.toByteArray()
                }
            }
            Charsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(bytes)).toString()
                .takeIf { it.none { c -> c.isISOControl() && c !in "\r\n\t" } }
        }.getOrNull()
    }
}
