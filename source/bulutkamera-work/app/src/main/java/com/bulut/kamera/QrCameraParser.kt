package com.bulut.kamera

import android.net.Uri
import org.json.JSONArray
import org.json.JSONObject

sealed class QrCamera {
    data class Did(val did: String) : QrCamera()
    data class Xmeye(val userId: String, val deviceId: String, val username: String, val password: String, val deviceType: Int, val infoTime: Int) : QrCamera()
    object XmeyeShareError : QrCamera()
    data class DahuaSerial(val serial: String) : QrCamera()
    data class DahuaShare(val serial: String, val name: String, val port: Int, val channels: Int) : QrCamera()
    data class HikvisionSerial(val serial: String, val verificationCode: String?, val manufacturer: String) : QrCamera()
    data class HikvisionExport(val header: String, val devices: List<QrPayloadDecoder.HikvisionDevice>) : QrCamera()
    data class ShareCode(val provider: String, val code: String) : QrCamera()
    data class Rtsp(val host: String, val port: Int, val user: String, val pass: String, val path: String) : QrCamera()
    data class Wifi(val ssid: String, val security: String) : QrCamera()
    data class Unknown(val raw: String) : QrCamera()
}

object QrCameraParser {
    private val dahuaPattern = Regex("^[0-9A-Z]{15}$")
    private val genericIdPattern = Regex("^[A-Z0-9]{3,16}[-_][A-Z0-9]{4,24}(?:[-_][A-Z0-9]{3,12})?$")
    private val longUidPattern = Regex("^[A-Z0-9]{16,32}$")
    private val rtspPattern = Regex("""(?i)rtsp://[^\s"'<>]+""")
    private val idKeys = setOf("did", "uid", "sn", "serial", "serialnumber", "serialno", "deviceid", "device_id", "device_sn", "p2puid", "p2pid", "cid", "cameraid", "camera_id", "cloudid", "cloud_id", "dev_id", "deviceno", "device_no", "deviceseq", "devicesequence", "mac", "macid")
    private val streamKeys = setOf("rtsp", "rtspurl", "streamurl", "stream_url", "videourl", "video_url")

    fun isXmeyeShare(raw: String): Boolean = XmeyeShareRoute.recognizes(raw)

    fun parse(rawInput: String, context: android.content.Context): QrCamera {
        QrPayloadDecoder.decodeHikvisionExport(rawInput)?.let {
            return QrCamera.HikvisionExport(it.header, it.devices)
        }
        val raw = QrPayloadDecoder.expand(rawInput).firstOrNull { candidate ->
            val value = candidate.trimStart()
            value.startsWith("{") || value.startsWith("[") ||
                value.startsWith("rtsp://", true) || value.startsWith("WIFI:", true) ||
                value.contains("UID", true) || value.contains("SERIAL", true) ||
                value.matches(Regex("(?i)^[A-Z0-9]{8,32}$"))
        }?.trim()?.replace('：', ':') ?: rawInput.trim().replace('：', ':')
        fun decodeXmeye(): QrCamera.Xmeye? =
            XmeyeFunSdkQrDecoder.decode(context, rawInput)?.let { decoded ->
                QrCamera.Xmeye(decoded.userId, decoded.deviceId, decoded.username, decoded.password, decoded.deviceType, decoded.infoTime)
            }
        if (isXmeyeShare(raw)) return decodeXmeye() ?: QrCamera.XmeyeShareError
        parseDahuaShare(raw)?.let { return it }
        parseShareCode(raw)?.let { return it }
        if (raw.isEmpty()) return QrCamera.Unknown(rawInput)
        parseWifi(raw)?.let { return it }

        findJsonValue(raw, streamKeys)?.let { parseRtsp(it)?.let { camera -> return camera } }
        rtspPattern.find(raw)?.value?.trimEnd(',', ';', ')', ']', '}')?.let {
            parseRtsp(it)?.let { camera -> return camera }
        }

        parseHikvisionSerial(raw)?.let { return it }

        findLabeledId(raw)?.let { (label, id) ->
            val normalized = id.trim().trim('"', '\'', ',', ';').uppercase()
            if (normalized.isNotBlank()) {
                if (label in setOf("sn", "serial", "serialnumber") && dahuaPattern.matches(normalized))
                    return QrCamera.DahuaSerial(normalized)
                return QrCamera.Did(normalized)
            }
        }

        findJsonValue(raw, setOf("ip"))?.trim()?.takeIf {
            it.matches(Regex("(?i)^[A-Z0-9]{8,32}$")) && !it.matches(Regex("^\\d{1,3}(?:\\.\\d{1,3}){3}$"))
        }?.let { return QrCamera.Did(it.uppercase()) }

        findJsonEntry(raw, idKeys)?.let { (key, value) ->
            classifyJsonDeviceId(key, value)?.let { return it }
        }

        val value = raw.removePrefix("DID:").removePrefix("UID:").trim().uppercase()
        return when {
            dahuaPattern.matches(value) -> QrCamera.DahuaSerial(value)
            genericIdPattern.matches(value) || longUidPattern.matches(value) -> QrCamera.Did(value)
            else -> QrCamera.Unknown(rawInput)
        }
    }

    /**
     * DMSS/Dahua device-export QR payloads are commonly Base64(GZIP(JSON)).
     * In this format the P2P serial may be carried in an "ip" property,
     * alongside port 37777, a device name and channel count. Do not classify
     * an arbitrary 15-character UID as Dahua: require this complete signature.
     */
    internal fun parseDahuaSharePayload(rawInput: String): QrCamera.DahuaShare? =
        QrPayloadDecoder.expand(rawInput).firstNotNullOfOrNull { candidate -> parseDahuaShare(candidate) }

    private fun parseDahuaShare(raw: String): QrCamera.DahuaShare? {
        val start = raw.indexOfFirst { it == '{' || it == '[' }
        if (start < 0) return null
        val json = raw.substring(start)
        fun scalar(obj: JSONObject, keys: Set<String>): String? {
            val names = obj.keys()
            while (names.hasNext()) {
                val key = names.next()
                if (key.lowercase() in keys) {
                    val value = obj.opt(key)
                    if (value is String && value.isNotBlank()) return value.trim()
                    if (value is Number) return value.toString()
                    if (value is JSONArray && value.length() > 0) return value.length().toString()
                }
            }
            return null
        }
        fun walk(value: Any?): QrCamera.DahuaShare? = when (value) {
            is JSONObject -> {
                val serial = scalar(value, setOf("ip", "sn", "serial", "serialnumber", "serialno"))
                    ?.uppercase()?.takeIf { dahuaPattern.matches(it) }
                val port = scalar(value, setOf("port", "p2pport"))?.toIntOrNull()
                val name = scalar(value, setOf("name", "devicename", "device_name", "title"))
                    ?.takeIf { it.isNotBlank() }
                val channels = scalar(value, setOf("channel", "channels", "channelcount", "channel_count", "channelnum", "chnnum"))
                    ?.toIntOrNull()
                if (serial != null && port == 37777 && name != null && channels != null && channels in 1..256) {
                    QrCamera.DahuaShare(serial, name, port, channels)
                } else {
                    val names = value.keys()
                    var found: QrCamera.DahuaShare? = null
                    while (names.hasNext() && found == null) found = walk(value.opt(names.next()))
                    found
                }
            }
            is JSONArray -> {
                var found: QrCamera.DahuaShare? = null
                for (i in 0 until value.length()) {
                    if (found != null) break
                    found = walk(value.opt(i))
                }
                found
            }
            else -> null
        }
        return runCatching {
            if (json.trimStart().startsWith("{")) walk(JSONObject(json)) else walk(JSONArray(json))
        }.getOrNull()
    }

    private fun parseShareCode(raw: String): QrCamera.ShareCode? {
        val shareKeys = setOf("sharecode", "share_code", "shareid", "share_id", "sharetoken", "share_token", "shareinfo", "sharekey")
        val jsonCode = findJsonValue(raw, shareKeys)?.takeIf { it.isNotBlank() }
        val uri = runCatching { Uri.parse(raw) }.getOrNull()
        val urlCode = if (uri?.scheme.isNullOrBlank()) null else
            shareKeys.mapNotNull { key -> uri?.getQueryParameter(key)?.takeIf { it.isNotBlank() } }.distinct().singleOrNull()
        val code = jsonCode ?: urlCode ?: return null
        val host = uri?.host.orEmpty().lowercase()
        val provider = when {
            host.contains("icsee") || raw.contains("icsee", true) -> "iCSee"
            host.contains("jfapp") || host.contains("xmeye") || raw.contains("xmeye", true) -> "XMEye"
            else -> "Genel üretici paylaşımı"
        }
        return QrCamera.ShareCode(provider, code)
    }

    private fun parseHikvisionSerial(raw: String): QrCamera.HikvisionSerial? {
        val vendorHint = Regex("(?i)\\b(HIKVISION|HIK-CONNECT|HIKCONNECT|HILOOK)\\b").containsMatchIn(raw)
        val uri = runCatching { Uri.parse(raw) }.getOrNull()
        val serial = findJsonValue(raw, setOf("serial", "serialnumber", "serialno", "sn", "deviceid"))
            ?: listOf("sn", "serial", "serialNumber", "deviceId").firstNotNullOfOrNull { uri?.getQueryParameter(it)?.takeIf { value -> value.isNotBlank() } }
            ?: Regex("""(?i)(?:HIKVISION|HIK-CONNECT|HILOOK)?\s*(?:S/?N|SERIAL(?:_?NUMBER)?|DEVICE[_ -]?ID)\s*[:=：" ]+([A-Z0-9-]{8,32})""")
                .find(raw)?.groupValues?.getOrNull(1)
            ?: return null
        val normalized = serial.trim().uppercase()
        if (!normalized.matches(Regex("^[A-Z0-9-]{8,32}$"))) return null
        val verification = findJsonValue(raw, setOf("verificationcode", "verifycode", "verification_code", "securitycode", "safetycode", "vc"))
            ?: listOf("verificationCode", "verifyCode", "securityCode", "vc").firstNotNullOfOrNull { uri?.getQueryParameter(it)?.takeIf { value -> value.isNotBlank() } }
            ?: Regex("""(?i)(?:VERIFICATION[_ -]?CODE|VERIFY[_ -]?CODE|SECURITY[_ -]?CODE|VC)\s*[:=：" ]+([A-Z0-9]{4,32})""")
                .find(raw)?.groupValues?.getOrNull(1)
        if (!vendorHint && verification == null) return null
        return QrCamera.HikvisionSerial(normalized, verification, if (raw.contains("HILOOK", true)) "HiLook" else "Hikvision")
    }

    private fun parseWifi(raw: String): QrCamera.Wifi? {
        if (!raw.startsWith("WIFI:", true)) return null
        val fields = raw.removePrefix("WIFI:").split(';').mapNotNull { part ->
            val i = part.indexOf(':')
            if (i <= 0) null else part.substring(0, i).uppercase() to part.substring(i + 1)
        }.toMap()
        val ssid = fields["S"]?.takeIf { it.isNotBlank() } ?: return null
        return QrCamera.Wifi(ssid, fields["T"].orEmpty().ifBlank { "Bilinmiyor" })
    }

    private fun findLabeledId(raw: String): Pair<String, String>? {
        val pattern = Regex("""(?i)["']?(DID|UID|SN|SERIAL|SERIALNUMBER|SERIALNO|DEVICEID|DEVICE_ID|DEVICE_SN|P2PUID|P2PID|CID|CAMERAID|CAMERA_ID|CLOUDID|CLOUD_ID|DEVICENO|DEVICE_NO|MAC)["']?\s*[:=]\s*["']?([A-Za-z0-9._-]{5,64})""")
        val match = pattern.find(raw) ?: return null
        return match.groupValues[1].lowercase() to match.groupValues[2]
    }

    internal fun classifyJsonDeviceId(key: String, value: String): QrCamera? {
        val id = value.trim().uppercase()
        if (id.isBlank()) return null
        // A 15-character UID is not proof that a QR belongs to Dahua.
        // Only explicit serial-number fields retain the legacy Dahua shortcut.
        return if (key.lowercase() in setOf("sn", "serial", "serialnumber", "serialno") &&
            dahuaPattern.matches(id)) QrCamera.DahuaSerial(id) else QrCamera.Did(id)
    }

    private fun findJsonValue(raw: String, keys: Set<String>): String? =
        findJsonEntry(raw, keys)?.second

    private fun findJsonEntry(raw: String, keys: Set<String>): Pair<String, String>? {
        fun walk(value: Any?): Pair<String, String>? {
            return when (value) {
                is JSONObject -> {
                    val names = value.keys()
                    while (names.hasNext()) {
                        val key = names.next()
                        val child = value.opt(key)
                        if (key.lowercase() in keys && child is String && child.isNotBlank()) {
                            return key.lowercase() to child
                        }
                        walk(child)?.let { return it }
                    }
                    null
                }
                is JSONArray -> {
                    for (i in 0 until value.length()) walk(value.opt(i))?.let { return it }
                    null
                }
                else -> null
            }
        }
        val start = raw.indexOfFirst { it == '{' || it == '[' }
        if (start < 0) return null
        val json = raw.substring(start)
        return runCatching {
            if (json.trimStart().startsWith("{")) walk(JSONObject(json)) else walk(JSONArray(json))
        }.getOrNull()
    }

    private fun parseRtsp(value: String): QrCamera.Rtsp? {
        val uri = runCatching { Uri.parse(value.trim().trim('"', '\'', ',', ';')) }.getOrNull() ?: return null
        if (!uri.scheme.equals("rtsp", true)) return null
        val host = uri.host ?: return null
        val credentials = Uri.decode(uri.userInfo.orEmpty()).split(":", limit = 2)
        val user = credentials.getOrNull(0).orEmpty()
        val pass = credentials.getOrNull(1).orEmpty()
        val path = uri.encodedPath.orEmpty().trimStart('/') + (uri.encodedQuery?.let { "?$it" } ?: "")
        val port = if (uri.port in 1..65535) uri.port else 554
        return QrCamera.Rtsp(host, port, user, pass, path)
    }
}
