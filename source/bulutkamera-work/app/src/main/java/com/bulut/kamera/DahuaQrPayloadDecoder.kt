package com.bulut.kamera

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.net.URLDecoder
import java.util.Base64
import java.util.zip.GZIPInputStream

/**
 * Independent Dahua/DMSS QR payload normalizer.
 *
 * Handles visible/plain payload fields and common transport encodings. It does
 * not pretend to decrypt vendor-encrypted share blobs or call DMSS cloud APIs.
 */
object DahuaQrPayloadDecoder {
    // QR scanner input is untrusted. Bound every expansion stage before parsing.
    private const val MAX_INPUT_CHARS = 16 * 1024
    private const val MAX_DECODED_BYTES = 64 * 1024
    private const val MAX_GZIP_OUTPUT_BYTES = 256 * 1024
    private const val MAX_JSON_CHARS = 64 * 1024

    data class Result(
        val serial: String?,
        val kind: Kind,
        val decodedLayers: Int,
        val deviceId: String? = null,
        val username: String? = null,
        val password: String? = null,
        val host: String? = null,
        val port: Int? = null,
        val deviceType: String? = null,
        val shareToken: String? = null,
        val temporaryPassword: String? = null,
        val isCloud: Boolean? = null,
        val sharePayloadEncoding: String? = null,
        val sharePayloadFormat: String? = null,
        val sharePayloadByteLength: Int? = null,
        val appProfileHint: AppProfileHint = AppProfileHint.UNKNOWN
    )

    enum class AppProfileHint { DMSS, SMARTPSS, UNKNOWN }

    enum class Kind {
        DEVICE_SERIAL, DEVICE_ID, DEVICE_SHARE, LOCAL_DEVICE, CLOUD_DEVICE, TEMP_PASSWORD, OPAQUE_OR_UNKNOWN
    }

    private val serialPattern = Regex("(?i)^[A-Z0-9]{15}$")
    private val serialKeys = setOf(
        "sn", "serial", "serialnumber", "devicesn", "devsn", "devserial", "dvrserial",
        "sncode", "deviceserial", "deviceserialno", "devserialno"
    )
    private val deviceIdKeys = setOf("deviceid", "device_id", "did", "di", "hwid", "p2pid", "p2puid")
    private val usernameKeys = setOf("username", "user", "account", "loginname")
    private val passwordKeys = setOf("password", "passwd", "pwd", "devicepassword", "devpwd")
    private val tempPasswordKeys = setOf("temppassword", "temppwd", "verifycode", "securitycode", "sharepassword")
    private val shareKeys = setOf("sharecode", "shareinfo", "sharetoken", "shareid", "sharedata", "sharedinfo")
    private val hostKeys = setOf("ip", "host", "address", "deviceip", "localip")
    private val portKeys = setOf("port", "httpport", "rtspport", "serviceport")
    private val typeKeys = setOf("type", "devicetype", "dt", "model", "producttype")
    private val kindKeys = setOf("type", "qrtype", "qrcodetype", "devicetype", "mode", "addway", "iscloud")

    fun decode(input: String): Result? {
        val normalizedInput = input.trim()
        if (normalizedInput.isEmpty() || normalizedInput.length > MAX_INPUT_CHARS) return null
        val candidates = decodeLayers(normalizedInput)
        if (candidates.isEmpty()) return null

        var json: Any? = null
        var serial: String? = null
        var kind = Kind.OPAQUE_OR_UNKNOWN
        var deviceId: String? = null
        var username: String? = null
        var password: String? = null
        var host: String? = null
        var port: Int? = null
        var deviceType: String? = null
        var shareToken: String? = null
        var temporaryPassword: String? = null
        var isCloud: Boolean? = null
        var appProfileHint = AppProfileHint.UNKNOWN

        for (candidate in candidates) {
            val parsed = extractJson(candidate)
            if (parsed != null) json = parsed

            serial = serial ?: findValue(parsed, serialKeys)
                ?.let(::normalizeSerial)
                ?: findSerial(candidate)
                ?: findParameter(candidate, serialKeys)?.let(::normalizeSerial)

            deviceId = deviceId ?: findValue(parsed, deviceIdKeys)
                ?: findParameter(candidate, deviceIdKeys)
            username = username ?: findValue(parsed, usernameKeys)
                ?: findParameter(candidate, usernameKeys)
            password = password ?: findValue(parsed, passwordKeys)
                ?: findParameter(candidate, passwordKeys)
            host = host ?: findValue(parsed, hostKeys) ?: findParameter(candidate, hostKeys)
            port = port ?: (findValue(parsed, portKeys) ?: findParameter(candidate, portKeys))?.toIntOrNull()
            deviceType = deviceType ?: findValue(parsed, typeKeys) ?: findParameter(candidate, typeKeys)
            // Only explicit share fields are treated as share tokens. Generic "data",
            // "content" and "qrcode" fields occur in unrelated vendor QR formats.
            shareToken = shareToken ?: findValue(parsed, shareKeys) ?: findParameter(candidate, shareKeys)
            temporaryPassword = temporaryPassword ?: findValue(parsed, tempPasswordKeys)
                ?: findParameter(candidate, tempPasswordKeys)

            val candidateProfile = detectAppProfile(candidate, parsed)
            if (candidateProfile != AppProfileHint.UNKNOWN) appProfileHint = candidateProfile

            val candidateKind = classify(candidate, parsed)
            // Keep the most informative QR meaning across nested URL/Base64/JSON layers.
            // An inner JSON serial must not downgrade an outer DMSS share envelope.
            if (kindPriority(candidateKind) > kindPriority(kind)) kind = candidateKind
            val cloudText = findValue(parsed, setOf("iscloud", "cloud", "isremote"))?.lowercase()
            if (cloudText != null) {
                isCloud = cloudText in setOf("1", "true", "yes", "cloud", "remote")
            }
        }

        if (serial != null && kind == Kind.OPAQUE_OR_UNKNOWN) kind = Kind.DEVICE_SERIAL
        if (temporaryPassword != null && kind == Kind.OPAQUE_OR_UNKNOWN) kind = Kind.TEMP_PASSWORD
        if (deviceId != null && kind == Kind.OPAQUE_OR_UNKNOWN) kind = Kind.DEVICE_ID
        if (shareToken != null && kind == Kind.OPAQUE_OR_UNKNOWN) kind = Kind.DEVICE_SHARE
        if (serial == null && deviceId == null && kind == Kind.OPAQUE_OR_UNKNOWN) return null

        return Result(
            serial = serial,
            kind = kind,
            decodedLayers = (candidates.size - 1).coerceAtLeast(0),
            deviceId = deviceId,
            username = username,
            password = password,
            host = host,
            port = port?.takeIf { it in 1..65535 },
            deviceType = deviceType,
            shareToken = shareToken,
            temporaryPassword = temporaryPassword,
            isCloud = isCloud,
            sharePayloadEncoding = inspectSharePayload(shareToken)?.encoding,
            sharePayloadFormat = inspectSharePayload(shareToken)?.format,
            sharePayloadByteLength = inspectSharePayload(shareToken)?.byteLength,
            appProfileHint = appProfileHint
        )
    }

    private fun decodeLayers(input: String): List<String> {
        val seen = linkedSetOf<String>()
        var frontier = listOf(input)
        repeat(8) {
            val next = mutableListOf<String>()
            for (value in frontier) {
                if (value.isBlank() || value in seen) continue
                if (seen.size >= 128) break
                if (value.length > MAX_INPUT_CHARS) continue
                seen.add(value)

                val decodedUrl = safeUrlDecode(value)
                if (!decodedUrl.isNullOrBlank() && decodedUrl != value) next.add(decodedUrl)

                for ((key, part) in parseParameters(value)) {
                    // Never interpret a password, username, or arbitrary query parameter as a serial.
                    if (normalizeKey(key) in (shareKeys + setOf("data", "payload", "content", "qrcode")) &&
                        part.isNotBlank() && part != value && !serialPattern.matches(part.trim())) next.add(part)
                }

                val trimmed = value.trim()
                val candidatesForBase64 = linkedSetOf<String>()
                if (!trimmed.contains("://") && !trimmed.contains('&') && !trimmed.contains('?') &&
                    trimmed.matches(Regex("[A-Za-z0-9+/_-]+={0,2}"))) {
                    candidatesForBase64.add(trimmed)
                }
                val pathToken = trimmed.substringBefore('?').substringBefore('#').substringAfterLast('/')
                if (pathToken != trimmed && pathToken.isNotBlank()) candidatesForBase64.add(pathToken)

                for (token in candidatesForBase64) {
                    val bytes = decodeBase64(token) ?: continue
                    if (bytes.isEmpty() || bytes.size > MAX_DECODED_BYTES) continue
                    inflateGzip(bytes)?.let(next::add)
                    val decoded = bytes.toString(Charsets.UTF_8)
                    if (looksLikeText(decoded)) next.add(decoded)
                }
            }
            frontier = next.asSequence()
                .filter { it.length <= MAX_INPUT_CHARS }
                .distinct()
                .take(32)
                .toList()
            if (frontier.isEmpty()) return@repeat
        }
        return seen.toList()
    }

    private fun safeUrlDecode(value: String): String? =
        runCatching { URLDecoder.decode(value.replace("+", "%2B"), "UTF-8") }.getOrNull()

    private fun decodeBase64(value: String): ByteArray? {
        val cleaned = value.trim().replace('-', '+').replace('_', '/')
        if (cleaned.length < 8 || !cleaned.matches(Regex("[A-Za-z0-9+/]*={0,2}"))) return null
        val padded = cleaned + "=".repeat((4 - cleaned.length % 4) % 4)
        return runCatching { Base64.getDecoder().decode(padded) }.getOrNull()
    }

    private fun inflateGzip(bytes: ByteArray): String? {
        if (bytes.size < 2 || bytes.size > MAX_DECODED_BYTES ||
            bytes[0] != 0x1f.toByte() || bytes[1] != 0x8b.toByte()) return null
        return try {
            GZIPInputStream(ByteArrayInputStream(bytes)).use { gzip ->
                val output = ByteArrayOutputStream()
                val buffer = ByteArray(4096)
                var total = 0
                while (true) {
                    val count = gzip.read(buffer)
                    if (count < 0) break
                    total += count
                    if (total > MAX_GZIP_OUTPUT_BYTES) return null
                    output.write(buffer, 0, count)
                }
                output.toString(Charsets.UTF_8.name())
            }
        } catch (_: Exception) {
            null
        }
    }

    private fun looksLikeText(value: String): Boolean =
        value.isNotBlank() &&
            value.any { it.isLetterOrDigit() || it in "{}[]:=&?_\"" } &&
            value.count { it == '\u0000' } < value.length / 8

    private fun extractJson(value: String): Any? {
        if (value.length > MAX_JSON_CHARS) return null
        val startObject = value.indexOf('{')
        val startArray = value.indexOf('[')
        val start = listOf(startObject, startArray).filter { it >= 0 }.minOrNull() ?: return null
        return runCatching { JsonValueParser(value.substring(start)).parse() }.getOrNull()
    }

    private fun findValue(root: Any?, keys: Set<String>): String? {
        when (root) {
            is Map<*, *> -> {
                for ((key, value) in root) {
                    if (key is String && normalizeKey(key) in keys && value !is Map<*, *> && value !is List<*>) {
                        val text = value?.toString()?.takeIf { it.isNotBlank() }
                        if (text != null) return text
                    }
                }
                for (value in root.values) {
                    val found = findValue(value, keys)
                    if (found != null) return found
                }
            }
            is List<*> -> {
                for (value in root) {
                    val found = findValue(value, keys)
                    if (found != null) return found
                }
            }
        }
        return null
    }

    private fun findSerial(value: String): String? {
        normalizeSerial(value.trim())?.let { return it }
        val labeled = Regex("(?i)^(?:sn|serial(?:number)?|device[_-]?sn|dvr[_-]?sn)\\s*[:=]\\s*[\"']?([A-Z0-9]{15})[\"']?$")
        return labeled.matchEntire(value.trim())?.groupValues?.getOrNull(1)?.let(::normalizeSerial)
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
            val key = safeUrlDecode(part.substring(0, index)) ?: continue
            val item = safeUrlDecode(part.substring(index + 1)) ?: continue
            result[key] = item
        }
        return result
    }

    /**
     * Non-invasive fingerprint for opaque DMSS share blobs.
     *
     * This deliberately reports only transport/container metadata. It never
     * exposes payload bytes or claims to decrypt proprietary ciphertext.
     */
    private data class SharePayloadInfo(
        val encoding: String,
        val format: String,
        val byteLength: Int
    )

    private fun inspectSharePayload(token: String?): SharePayloadInfo? {
        val value = token?.trim()?.takeIf { it.isNotEmpty() } ?: return null
        val compact = value.replace("-", "").replace("_", "").replace("=", "")
        if (compact.length < 8 || compact.length % 4 == 1 ||
            !value.matches(Regex("[A-Za-z0-9+/_-]+={0,2}"))) {
            return SharePayloadInfo("TEXT", "OPAQUE_TEXT", value.toByteArray(Charsets.UTF_8).size)
        }
        val normalized = value.replace('-', '+').replace('_', '/')
        val padded = normalized + "=".repeat((4 - normalized.length % 4) % 4)
        val bytes = runCatching { Base64.getDecoder().decode(padded) }.getOrNull()
            ?: return SharePayloadInfo("TEXT", "OPAQUE_TEXT", value.toByteArray(Charsets.UTF_8).size)
        if (bytes.isEmpty()) return SharePayloadInfo("BASE64", "EMPTY", 0)
        val format = when {
            bytes.size >= 2 && bytes[0] == 0x1f.toByte() && bytes[1] == 0x8b.toByte() -> "GZIP"
            bytes.size >= 4 && bytes[0] == 0x50.toByte() && bytes[1] == 0x4b.toByte() -> "ZIP"
            bytes.size >= 2 && bytes[0] == 0x78.toByte() &&
                (bytes[1].toInt() and 0xff) in setOf(0x01, 0x5e, 0x9c, 0xda) -> "ZLIB"
            bytes.toString(Charsets.UTF_8).trimStart().let { it.startsWith("{") || it.startsWith("[") } -> "JSON_TEXT"
            else -> {
                val printable = bytes.count { b ->
                    val c = b.toInt() and 0xff
                    c == 9 || c == 10 || c == 13 || c in 32..126
                }.toDouble() / bytes.size
                if (printable >= 0.85) "BASE64_TEXT" else "BINARY_OR_ENCRYPTED"
            }
        }
        return SharePayloadInfo(
            if (value.contains('-') || value.contains('_')) "BASE64URL" else "BASE64",
            format,
            bytes.size
        )
    }

    private fun kindPriority(kind: Kind): Int = when (kind) {
        Kind.OPAQUE_OR_UNKNOWN -> 0
        Kind.DEVICE_SERIAL -> 1
        Kind.DEVICE_ID -> 2
        Kind.CLOUD_DEVICE -> 3
        Kind.LOCAL_DEVICE -> 4
        Kind.TEMP_PASSWORD -> 5
        Kind.DEVICE_SHARE -> 6
    }

    private val appProfileKeys = setOf("app", "appname", "client", "clientname", "source",
        "platform", "from", "product", "productname", "application", "applicationname")

    /**
     * Identify an explicitly encoded originating client. QR type (share/cloud/device)
     * is deliberately kept separate from the client profile used by the P2P handshake.
     * Unknown remains unknown: never infer DMSS merely because a QR contains a share token.
     */
    private fun detectAppProfile(value: String, json: Any?): AppProfileHint {
        val explicit = findValue(json, appProfileKeys).orEmpty().lowercase()
        val source = (explicit + " " + value.lowercase())
        return when {
            Regex("(?:^|[^a-z0-9])dmss(?:$|[^a-z0-9])").containsMatchIn(source) -> AppProfileHint.DMSS
            Regex("(?:^|[^a-z0-9])smart\\s?pss(?:$|[^a-z0-9])").containsMatchIn(source) -> AppProfileHint.SMARTPSS
            else -> AppProfileHint.UNKNOWN
        }
    }

    private fun classify(value: String, json: Any? = null): Kind {
        val params = parseParameters(value)
        val labels = buildString {
            append(value.lowercase())
            append(' ')
            append(findValue(json, kindKeys).orEmpty().lowercase())
            for (key in params.keys) append(' ').append(key.lowercase())
        }
        return when {
            findValue(json, tempPasswordKeys) != null ||
                labels.contains("temppassword") || labels.contains("temp_password") ||
                labels.contains("verifycode") -> Kind.TEMP_PASSWORD
            labels.contains("share") || params.keys.any { normalizeKey(it) in shareKeys } -> Kind.DEVICE_SHARE
            labels.contains("local") -> Kind.LOCAL_DEVICE
            labels.contains("cloud") -> Kind.CLOUD_DEVICE
            findSerial(value) != null || findValue(json, serialKeys) != null -> Kind.DEVICE_SERIAL
            else -> Kind.OPAQUE_OR_UNKNOWN
        }
    }

    private fun normalizeSerial(value: String): String? =
        value.trim().trim('"', '\'', ' ', '\n', '\r').uppercase().takeIf { serialPattern.matches(it) }

    private fun normalizeKey(value: String): String =
        value.lowercase().replace(Regex("[^a-z0-9]"), "")

    /** Small dependency-free JSON reader so local JVM tests don't hit Android's org.json stubs. */
    private class JsonValueParser(private val source: String) {
        private var index = 0

        fun parse(): Any? {
            skipSpace()
            val value = readValue()
            skipSpace()
            require(index == source.length) { "Trailing JSON data" }
            return value
        }

        private fun readValue(): Any? {
            skipSpace()
            require(index < source.length) { "Unexpected end of JSON" }
            return when (source[index]) {
                '{' -> readObject()
                '[' -> readArray()
                '"' -> readString()
                't' -> readLiteral("true", true)
                'f' -> readLiteral("false", false)
                'n' -> readLiteral("null", null)
                '-', in '0'..'9' -> readNumber()
                else -> error("Invalid JSON value")
            }
        }

        private fun readObject(): Map<String, Any?> {
            expect('{')
            skipSpace()
            val result = linkedMapOf<String, Any?>()
            if (take('}')) return result
            while (true) {
                skipSpace()
                val key = readString()
                skipSpace()
                expect(':')
                result[key] = readValue()
                skipSpace()
                if (take('}')) return result
                expect(',')
            }
        }

        private fun readArray(): List<Any?> {
            expect('[')
            skipSpace()
            val result = mutableListOf<Any?>()
            if (take(']')) return result
            while (true) {
                result.add(readValue())
                skipSpace()
                if (take(']')) return result
                expect(',')
            }
        }

        private fun readString(): String {
            expect('"')
            val result = StringBuilder()
            while (index < source.length) {
                val char = source[index++]
                when (char) {
                    '"' -> return result.toString()
                    '\\' -> {
                        require(index < source.length) { "Incomplete JSON escape" }
                        when (val escaped = source[index++]) {
                            '"', '\\', '/' -> result.append(escaped)
                            'b' -> result.append('\b')
                            'f' -> result.append('\u000c')
                            'n' -> result.append('\n')
                            'r' -> result.append('\r')
                            't' -> result.append('\t')
                            'u' -> {
                                require(index + 4 <= source.length) { "Incomplete unicode escape" }
                                result.append(source.substring(index, index + 4).toInt(16).toChar())
                                index += 4
                            }
                            else -> error("Invalid JSON escape")
                        }
                    }
                    else -> result.append(char)
                }
            }
            error("Unterminated JSON string")
        }

        private fun readNumber(): Number {
            val start = index
            if (source[index] == '-') index++
            while (index < source.length && source[index].isDigit()) index++
            if (index < source.length && source[index] == '.') {
                index++
                while (index < source.length && source[index].isDigit()) index++
            }
            if (index < source.length && source[index] in "eE") {
                index++
                if (index < source.length && source[index] in "+-") index++
                while (index < source.length && source[index].isDigit()) index++
            }
            val value = source.substring(start, index)
            return value.toLongOrNull() ?: value.toDouble()
        }

        private fun readLiteral(literal: String, value: Any?): Any? {
            require(source.startsWith(literal, index)) { "Invalid JSON literal" }
            index += literal.length
            return value
        }

        private fun skipSpace() {
            while (index < source.length && source[index].isWhitespace()) index++
        }

        private fun expect(char: Char) {
            require(index < source.length && source[index] == char) { "Expected $char" }
            index++
        }

        private fun take(char: Char): Boolean {
            if (index < source.length && source[index] == char) {
                index++
                return true
            }
            return false
        }
    }
}
