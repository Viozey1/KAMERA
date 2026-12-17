from pathlib import Path

ROOT = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
parser_path = ROOT / "QrCameraParser.kt"
main_path = ROOT / "MainActivity.kt"

parser = r'''package com.bulut.kamera

import android.net.Uri
import org.json.JSONArray
import org.json.JSONObject

sealed class QrCamera {
    data class Did(val did: String) : QrCamera()
    data class DahuaSerial(val serial: String) : QrCamera()
    data class Rtsp(val host: String, val port: Int, val user: String, val pass: String, val path: String) : QrCamera()
    data class Wifi(val ssid: String, val security: String) : QrCamera()
    data class Unknown(val raw: String) : QrCamera()
}

object QrCameraParser {
    private val dahuaPattern = Regex("^[0-9A-Z]{15}$")
    private val genericIdPattern = Regex("^[A-Z0-9]{3,16}[-_][A-Z0-9]{4,24}(?:[-_][A-Z0-9]{3,12})?$")
    private val longUidPattern = Regex("^[A-Z0-9]{16,32}$")
    private val rtspPattern = Regex("""(?i)rtsp://[^\s"'<>]+""")
    private val idKeys = setOf("did", "uid", "sn", "serial", "serialnumber", "deviceid", "device_id", "p2puid", "p2pid", "cid", "cameraid", "camera_id")
    private val streamKeys = setOf("rtsp", "rtspurl", "streamurl", "stream_url", "videourl", "video_url")

    fun parse(rawInput: String): QrCamera {
        val raw = rawInput.trim().replace('：', ':')
        if (raw.isEmpty()) return QrCamera.Unknown(rawInput)
        parseWifi(raw)?.let { return it }

        findJsonValue(raw, streamKeys)?.let { parseRtsp(it)?.let { camera -> return camera } }
        rtspPattern.find(raw)?.value?.trimEnd(',', ';', ')', ']', '}')?.let {
            parseRtsp(it)?.let { camera -> return camera }
        }

        findLabeledId(raw)?.let { (label, id) ->
            val normalized = id.trim().trim('"', '\'', ',', ';').uppercase()
            if (normalized.isNotBlank()) {
                if (label in setOf("sn", "serial", "serialnumber") && dahuaPattern.matches(normalized))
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

        // XMEye UID: 20 karakterlik kimliği hem tek başına hem gömülü QR metninde tanı.
        val xmeyeUid = Regex("""(?i)(?<![A-Z0-9])[A-Z0-9]{20}(?![A-Z0-9])""")
            .find(raw)?.value?.uppercase()
        if (xmeyeUid != null) return QrCamera.Did(xmeyeUid)

        val value = raw.removePrefix("DID:").removePrefix("UID:").trim().uppercase()
        return when {
            dahuaPattern.matches(value) -> QrCamera.DahuaSerial(value)
            genericIdPattern.matches(value) || longUidPattern.matches(value) -> QrCamera.Did(value)
            else -> QrCamera.Unknown(rawInput)
        }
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
        val pattern = Regex("""(?i)["']?(DID|UID|SN|SERIAL|SERIALNUMBER|DEVICEID|DEVICE_ID|P2PUID|P2PID|CID|CAMERAID|CAMERA_ID)["']?\s*[:=]\s*["']?([A-Za-z0-9._-]{5,64})""")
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
'''
parser_path.write_text(parser, encoding="utf-8")

s = main_path.read_text(encoding="utf-8")
old = '''            is QrCamera.Did -> {
                android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                    .setTitle("Bu P2P türü desteklenmiyor")
                    .setMessage("Okunan DID kimliği: ${parsed.did}\\n\\nBu QR, mevcut Dahua/Imou P2P bağlantısından farklı bir platforma ait.")'''
new = '''            is QrCamera.Did -> {
                android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                    .setTitle("Genel P2P cihaz kimliği tanındı")
                    .setMessage("Okunan cihaz kimliği: ${parsed.did}\\n\\nQR kodu çözüldü. Üreticinin P2P sunucusu ve protokol bilgileri uygulamada bulunmadığından bağlantı başlatılamıyor. Kimliği kopyalayabilirsin.")'''
if old not in s:
    raise SystemExit("DID dialog anchor not found; refusing partial patch")
s = s.replace(old, new, 1)
anchor = '''            is QrCamera.Unknown -> {'''
wifi = '''            is QrCamera.Wifi -> {
                android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                    .setTitle("Wi-Fi kurulum QR kodu")
                    .setMessage("Ağ adı: ${parsed.ssid}\\nGüvenlik: ${parsed.security}\\n\\nBu bir kamera görüntü/cihaz kimliği QR kodu değil; kablosuz ağ kurulum bilgisidir.")
                    .setPositiveButton("Tamam", null).show()
            }
'''
if anchor not in s:
    raise SystemExit("Unknown QR handler anchor not found")
s = s.replace(anchor, wifi + anchor, 1)

old_unknown = '''                    android.widget.Toast.makeText(this, "QR kod tanınmadı veya desteklenmiyor.", android.widget.Toast.LENGTH_LONG).show()'''
new_unknown = '''                    android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                        .setTitle("QR içeriği tanınamadı")
                        .setMessage("Tarayıcının okuduğu içerik:\\n\\n$raw\\n\\nBu metin desteklenen UID biçimlerinden biri değil.")
                        .setPositiveButton("İçeriği kopyala") { _, _ ->
                            val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                            clipboard.setPrimaryClip(android.content.ClipData.newPlainText("QR içeriği", raw))
                            android.widget.Toast.makeText(this, "QR içeriği kopyalandı", android.widget.Toast.LENGTH_SHORT).show()
                        }
                        .setNegativeButton("Kapat", null).show()'''
if old_unknown not in s:
    raise SystemExit("Unknown QR toast anchor not found")
s = s.replace(old_unknown, new_unknown, 1)
main_path.write_text(s, encoding="utf-8")
print("Universal QR parser installed with XMEye UID fallback.")
