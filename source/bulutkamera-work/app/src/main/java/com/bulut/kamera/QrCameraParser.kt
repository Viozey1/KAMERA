package com.bulut.kamera

import android.net.Uri
import org.json.JSONArray
import org.json.JSONObject

sealed class QrCamera {
    data class Did(val did: String, val vendor: String? = null, val name: String? = null, val deviceType: String? = null, val host: String? = null, val port: Int? = null) : QrCamera()
    data class ProtectedUid(val vendor: String) : QrCamera()
    data class HikvisionLocal(val devices: List<HikvisionLocalExport.Device>) : QrCamera()
    data class HikvisionSerial(val serial: String, val verificationCode: String?, val manufacturer: String) : QrCamera()
    data class ShareCode(val provider: String, val code: String) : QrCamera()
    object AmbiguousUid : QrCamera()
    data class Xmeye(val userId: String, val deviceId: String, val username: String, val password: String, val deviceType: Int, val infoTime: Int) : QrCamera()
    object XmeyeShareError : QrCamera()
    data class DahuaSerial(val serial: String, val username: String = "", val password: String = "", val host: String? = null, val isLocal: Boolean = false, val appProfileHint: DahuaQrPayloadDecoder.AppProfileHint = DahuaQrPayloadDecoder.AppProfileHint.UNKNOWN) : QrCamera()
    data class DahuaPayload(val payload: DahuaQrPayloadDecoder.Result) : QrCamera()
    data class Rtsp(val host: String, val port: Int, val user: String, val pass: String, val path: String) : QrCamera()
    data class Wifi(val ssid: String, val security: String) : QrCamera()
    data class Unknown(val raw: String) : QrCamera()
}

object QrCameraParser {
    private val dahuaPattern = Regex("^[0-9A-Z]{15}$")
    private val genericIdPattern = Regex("^[A-Z0-9]{3,16}[-_][A-Z0-9]{4,24}(?:[-_][A-Z0-9]{3,12})?$")
    private val longUidPattern = Regex("^[A-Z0-9]{16,32}$")
    private val rtspPattern = Regex("""(?i)rtsp://[^\s"'<>]+""")
    private val idKeys = setOf("did", "uid", "sn", "serial", "serialnumber", "serialno", "devicesn", "device_sn", "deviceid", "device_id", "p2puid", "p2pid", "cid", "cameraid", "camera_id", "cloudid", "cloud_id", "dev_id", "deviceno", "device_no", "deviceseq", "devicesequence", "mac", "macid")
    private val streamKeys = setOf("rtsp", "rtspurl", "streamurl", "stream_url", "videourl", "video_url")

    fun isXmeyeShare(raw: String): Boolean = CameraUidEnvelopeDecoder.inspect(raw) is CameraUidEnvelopeDecoder.Match.XmeyeShare

    internal fun dahuaSerial(payload: DahuaQrPayloadDecoder.Result): QrCamera.DahuaSerial? {
        val serial = payload.serial?.takeIf { payload.kind == DahuaQrPayloadDecoder.Kind.DEVICE_SERIAL } ?: return null
        return QrCamera.DahuaSerial(
            serial, payload.username.orEmpty(), payload.password.orEmpty(),
            payload.host, false, payload.appProfileHint
        )
    }

    fun parse(rawInput: String, context: android.content.Context): QrCamera {
        val raw = QrPayloadDecoder.expand(rawInput).firstOrNull { candidate ->
            val value = candidate.trim()
            value.startsWith("{") || value.startsWith("[") ||
                value.startsWith("rtsp://", true) || value.startsWith("WIFI:", true) ||
                value.startsWith("QRC", true) || value.startsWith("DVR/NVR", true) ||
                value.contains("UID", true) || value.contains("SERIAL", true) ||
                value.contains("DID", true) || value.matches(Regex("(?i)^[A-Z0-9]{8,32}$"))
        }?.trim()?.replace('：', ':') ?: rawInput.trim().replace('：', ':')
        fun decodeXmeye(): QrCamera.Xmeye? =
            XmeyeFunSdkQrDecoder.decode(context, rawInput)?.let { decoded ->
                QrCamera.Xmeye(decoded.userId, decoded.deviceId, decoded.username, decoded.password, decoded.deviceType, decoded.infoTime)
            }
        if (isXmeyeShare(raw)) return decodeXmeye() ?: QrCamera.XmeyeShareError
        if (raw.isEmpty() || raw.length > 64 * 1024) return QrCamera.Unknown(rawInput)
        parseWifi(raw)?.let { return it }
        parseHikvisionSerial(raw)?.let { return it }
        parseShareCode(raw)?.let { return it }

        when (val match = CameraUidEnvelopeDecoder.inspect(raw)) {
            is CameraUidEnvelopeDecoder.Match.XmeyeShare -> {
                val decoded = XmeyeFunSdkQrDecoder.decode(context, match.url)
                return decoded?.let {
                    QrCamera.Xmeye(it.userId, it.deviceId, it.username, it.password, it.deviceType, it.infoTime)
                } ?: QrCamera.XmeyeShareError
            }
            is CameraUidEnvelopeDecoder.Match.Uid -> return QrCamera.Did(
                match.id, match.vendor, match.name, match.type, match.host, match.port)
            is CameraUidEnvelopeDecoder.Match.Protected -> return QrCamera.ProtectedUid(match.vendor)
            is CameraUidEnvelopeDecoder.Match.HikvisionLocal -> return QrCamera.HikvisionLocal(match.devices)
            CameraUidEnvelopeDecoder.Match.Ambiguous -> return QrCamera.AmbiguousUid
            is CameraUidEnvelopeDecoder.Match.Dahua -> {
                val payload = DahuaQrPayloadDecoder.decode(match.text)
                if (payload != null) return dahuaSerial(payload) ?: QrCamera.DahuaPayload(payload)
            }
            null -> Unit
        }

        findJsonValue(raw, streamKeys)?.let { parseRtsp(it)?.let { camera -> return camera } }
        rtspPattern.find(raw)?.value?.trimEnd(',', ';', ')', ']', '}')?.let {
            parseRtsp(it)?.let { camera -> return camera }
        }

        findLabeledId(raw)?.let { (label, id) ->
            val normalized = id.trim().trim('"', '\'', ',', ';').uppercase()
            if (normalized.isNotBlank()) {
                if (label in setOf("sn", "serial", "serialnumber", "serialno") && dahuaPattern.matches(normalized))
                    return QrCamera.DahuaSerial(normalized)
                return QrCamera.Did(normalized)
            }
        }

        findJsonValue(raw, idKeys)?.let { value ->
            val id = value.trim().uppercase()
            if (id.isNotBlank()) {
                if (dahuaPattern.matches(id)) return QrCamera.DahuaSerial(id)
                return QrCamera.Did(id)
            }
        }

        val value = raw.removePrefix("DID:").removePrefix("UID:").trim().uppercase()
        return when {
            dahuaPattern.matches(value) -> QrCamera.DahuaSerial(value)
            genericIdPattern.matches(value) || longUidPattern.matches(value) -> QrCamera.Did(value)
            else -> decodeXmeye() ?: QrCamera.Unknown(rawInput)
        }
    }

    private fun parseShareCode(raw: String): QrCamera.ShareCode? {
        val keys = setOf("sharecode", "share_code", "shareid", "share_id", "sharetoken", "share_token", "shareinfo", "sharekey")
        // Keep DMSS/Dahua share envelopes on the dedicated Dahua decoder path.
        if (raw.contains("dahua", true) || raw.contains("dmss", true) || raw.contains("smartpss", true) || raw.contains("easy4ip", true)) return null
        val jsonCode = findJsonValue(raw, keys)?.takeIf { it.isNotBlank() }
        val uri = runCatching { Uri.parse(raw) }.getOrNull()
        val urlCode = if (uri?.scheme.isNullOrBlank()) null else
            keys.mapNotNull { key -> uri?.getQueryParameter(key)?.takeIf { it.isNotBlank() } }.distinct().singleOrNull()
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
            ?: listOf("sn", "serial", "serialNumber", "deviceId").firstNotNullOfOrNull {
                uri?.getQueryParameter(it)?.takeIf { value -> value.isNotBlank() }
            }
            ?: Regex("""(?i)(?:HIKVISION|HIK-CONNECT|HILOOK)?\\s*(?:S/?N|SERIAL(?:_?NUMBER)?|DEVICE[_ -]?ID)\\s*[:=：" ]+([A-Z0-9-]{8,32})""")
                .find(raw)?.groupValues?.getOrNull(1)
            ?: return null
        val normalized = serial.trim().uppercase()
        if (!normalized.matches(Regex("^[A-Z0-9-]{8,32}$"))) return null
        val verification = findJsonValue(raw, setOf("verificationcode", "verifycode", "verification_code", "securitycode", "safetycode", "vc"))
            ?: listOf("verificationCode", "verifyCode", "securityCode", "vc").firstNotNullOfOrNull {
                uri?.getQueryParameter(it)?.takeIf { value -> value.isNotBlank() }
            }
            ?: Regex("""(?i)(?:VERIFICATION[_ -]?CODE|VERIFY[_ -]?CODE|SECURITY[_ -]?CODE|VC)\\s*[:=：" ]+([A-Z0-9]{4,32})""")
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

    private fun findJsonValue(raw: String, keys: Set<String>): String? {
        fun walk(value: Any?): String? {
            return when (value) {
                is JSONObject -> {
                    val names = value.keys()
                    while (names.hasNext()) {
                        val key = names.next()
                        val child = value.opt(key)
                        if (key.lowercase() in keys && child is String && child.isNotBlank()) return child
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
