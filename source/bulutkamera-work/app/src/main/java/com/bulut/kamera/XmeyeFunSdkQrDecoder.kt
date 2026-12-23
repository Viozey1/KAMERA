package com.bulut.kamera

import android.util.Log
import java.net.URLDecoder
import java.util.Locale
import android.util.Base64
import java.lang.reflect.Modifier
import org.json.JSONArray
import org.json.JSONObject

/** Xiongmai FunSDK QR decoder. Share QR payloads are decoded with DecGeneralDevInfo. */
object XmeyeFunSdkQrDecoder {
    data class Result(val userId: String, val deviceId: String, val username: String, val password: String, val deviceType: Int, val infoTime: Int)
    private const val TAG = "XmeyeQrDecoder"
    @Volatile var lastDiagnostic: String = "Henüz denenmedi"
        private set
    @Volatile private var sdkInitialized: Boolean = false

    fun decode(context: android.content.Context, qr: String): Result? {
        if (!XmeyeSharePolicy.bounded(qr, XmeyeSharePolicy.MAX_QR_BYTES)) {
            lastDiagnostic = "QR verisi boyut sınırını aşıyor"
            return null
        }
        if (qr.isBlank()) {
            lastDiagnostic = "QR metni boş"
            return null
        }
        return try {
            // XMEye share QR is a URL: https://d.jfapp.net/XMEye?shareInfo=...
            // Pass the shareInfo token (not the URL wrapper) to the isolated FunSDK decoder.
            val qrUri = runCatching { android.net.Uri.parse(qr.trim()) }.getOrNull()
            val isShareLink = XmeyeShareRoute.recognizes(qr)
            val shareValues = if (isShareLink) runCatching {
                qrUri?.getQueryParameters("shareInfo").orEmpty()
            }.getOrDefault(emptyList()) else emptyList()
            val shareInfo = shareValues.singleOrNull()?.takeIf { it.isNotBlank() }
            if (isShareLink && shareInfo == null) {
                lastDiagnostic = "XMEye paylaşım bağlantısında tek bir geçerli shareInfo gerekli"
                return null
            }
            val payload = shareInfo ?: qr.trim()
            val appContext = context.applicationContext
            val authority = "${appContext.packageName}.funsdkqr"
            val uri = android.net.Uri.parse("content://$authority")
            val providerInfo = appContext.packageManager.resolveContentProvider(authority, 0)
                ?: throw IllegalStateException("FunSDK sağlayıcısı manifestte bulunamadı: $authority")
            val client = appContext.contentResolver.acquireContentProviderClient(uri)
                ?: throw IllegalStateException("FunSDK ayrı süreç sağlayıcısına bağlanılamadı: ${providerInfo.processName}")
            val result = try {
                client.call("decode", payload, android.os.Bundle().apply {
                    putBoolean("recognizedShare", isShareLink)
                })
            } finally {
                client.close()
            } ?: throw IllegalStateException("FunSDK sağlayıcısı boş yanıt döndürdü: ${providerInfo.processName}")
            lastDiagnostic = result.getString("diagnostic") ?: "FunSDK yanıt verdi"
            if (!result.getBoolean("ok")) return null
            Result(
                result.getString("userId").orEmpty(),
                result.getString("deviceId").orEmpty(),
                result.getString("username").orEmpty(),
                result.getString("password").orEmpty(),
                result.getInt("deviceType"),
                result.getInt("infoTime")
            )
        } catch (e: Throwable) {
            lastDiagnostic = "FunSDK ayrı süreç hatası: ${e.cause?.javaClass?.simpleName ?: e.javaClass.simpleName}"
            Log.w(TAG, lastDiagnostic)
            null
        }
    }

    internal fun decodeNative(qr: String, recognizedShare: Boolean = false): Result? {
        if (!XmeyeSharePolicy.bounded(qr, XmeyeSharePolicy.MAX_QR_BYTES)) {
            lastDiagnostic = "QR verisi boyut sınırını aşıyor"
            return null
        }
        if (qr.isBlank()) {
            lastDiagnostic = "QR metni boş"
            return null
        }
        return try {
            // FunSDK JNI is loaded and called only inside the isolated provider process.
            val nativeLoad = runCatching { System.loadLibrary("FunSDK") }
            if (nativeLoad.isFailure) {
                lastDiagnostic = "FunSDK native kütüphanesi yüklenemedi: ${nativeLoad.exceptionOrNull()?.javaClass?.simpleName}"
                Log.w(TAG, lastDiagnostic)
                return null
            }
            val sdk = try {
                Class.forName("com.lib.FunSDK")
            } catch (e: Throwable) {
                lastDiagnostic = "FunSDK sınıfı yüklenemedi: ${e.javaClass.simpleName}"
                Log.w(TAG, lastDiagnostic)
                return null
            }

            // The FunSDK decoder JNI requires its network SDK core to be initialized first.
            // Keep initialization inside the isolated provider process, never the camera UI process.
            if (!sdkInitialized) {
                synchronized(this) {
                    if (!sdkInitialized) {
                        try {
                            val init = sdk.getMethod("MyInitNetSDK")
                            init.invoke(null)
                            sdkInitialized = true
                            lastDiagnostic = "FunSDK çekirdeği başlatıldı"
                        } catch (e: Throwable) {
                            lastDiagnostic = "FunSDK başlatılamadı: ${e.cause?.javaClass?.simpleName ?: e.javaClass.simpleName}"
                            Log.w(TAG, lastDiagnostic)
                            return null
                        }
                    }
                }
            }

            var foundMethod = false
            for (name in XmeyeSharePolicy.decoderNames(recognizedShare)) {
                val method = sdk.methods.firstOrNull {
                    it.name.equals(name, true) && Modifier.isStatic(it.modifiers) &&
                        it.parameterTypes.size == 1 && it.parameterTypes[0] == String::class.java &&
                        it.returnType == String::class.java
                } ?: continue
                foundMethod = true
                val decoded = try {
                    (method.invoke(null, qr) as? String)?.trim().orEmpty()
                } catch (e: Throwable) {
                    lastDiagnostic = "$name çağrısı başarısız: ${e.cause?.javaClass?.simpleName ?: e.javaClass.simpleName}"
                    Log.w(TAG, lastDiagnostic)
                    continue
                }
                if (!XmeyeSharePolicy.bounded(decoded, XmeyeSharePolicy.MAX_DECODED_BYTES)) {
                    lastDiagnostic = "FunSDK yanıtı boyut sınırını aşıyor"
                    return null
                }
                if (decoded.isBlank()) {
                    lastDiagnostic = "$name boş sonuç döndürdü"
                    continue
                }
                if (recognizedShare && rejectedPayload(decoded)) {
                    lastDiagnostic = "FunSDK paylaşımı reddetti"
                    return null
                }
                parsePayload(decoded, recognizedShare)?.let {
                    lastDiagnostic = "$name ile cihaz bilgileri çözüldü"
                    return it
                }
                lastDiagnostic = "$name veri döndürdü ancak cihaz alanları tanınmadı"
                // Some SDK builds wrap the decoder result in another Base64 layer.
                val nested = runCatching {
                    String(Base64.decode(decoded, Base64.DEFAULT), Charsets.UTF_8).trim()
                }.getOrNull()
                if (!nested.isNullOrBlank()) {
                    if (recognizedShare && rejectedPayload(nested)) {
                        lastDiagnostic = "FunSDK paylaşımı reddetti"
                        return null
                    }
                    parsePayload(nested, recognizedShare)?.let {
                        lastDiagnostic = "$name çift kodlu sonucu çözdü"
                        return it
                    }
                }
            }
            if (!foundMethod) lastDiagnostic = "FunSDK içinde desteklenen QR çözme metodu bulunamadı"
            Log.w(TAG, lastDiagnostic)
            null
        } catch (e: Throwable) {
            lastDiagnostic = "FunSDK QR çözme hatası: ${e.cause?.javaClass?.simpleName ?: e.javaClass.simpleName}"
            Log.w(TAG, lastDiagnostic)
            null
        }
    }

    private fun rejectedPayload(input: String): Boolean {
        val variants = listOf(input, runCatching { URLDecoder.decode(input, "UTF-8") }.getOrDefault(input))
        return variants.any { candidate ->
            val start = candidate.indexOf('{')
            val end = candidate.lastIndexOf('}')
            if (start < 0 || end <= start) {
                val decision = candidate.trim()
                decision.toLongOrNull()?.let { it < 0 } == true ||
                    decision.equals("false", true)
            } else {
                val json = runCatching { JSONObject(candidate.substring(start, end + 1)) }.getOrNull()
                if (json == null) false else {
                    rejectedObject(json, 0)
                }
            }
        }
    }

    private fun rejectedObject(value: Any?, depth: Int): Boolean {
        if (depth > XmeyeSharePolicy.MAX_DEPTH) return true
        return when (value) {
            is JSONObject -> {
                val fields = mutableMapOf<String, Any?>()
                val keys = value.keys()
                while (keys.hasNext()) {
                    val key = keys.next()
                    val child = value.opt(key)
                    val normalized = normalize(key)
                    if (normalized in setOf("success", "result", "ret", "expired", "isexpired", "valid", "isvalid")) {
                        if (fields.containsKey(normalized) && fields[normalized] != child) return true
                        fields[normalized] = child
                    }
                    if ((child is JSONObject || child is JSONArray) && rejectedObject(child, depth + 1)) return true
                }
                XmeyeSharePolicy.explicitlyRejected(fields["success"], fields["result"]) ||
                    XmeyeSharePolicy.explicitlyRejected(null, fields["ret"]) ||
                    XmeyeSharePolicy.explicitlyExpired(fields["expired"], fields["valid"]) ||
                    XmeyeSharePolicy.explicitlyExpired(fields["isexpired"], fields["isvalid"])
            }
            is JSONArray -> (0 until value.length()).any { rejectedObject(value.opt(it), depth + 1) }
            else -> false
        }
    }

    private fun parsePayload(input: String, strictShare: Boolean): Result? {
        if (!XmeyeSharePolicy.bounded(input, XmeyeSharePolicy.MAX_DECODED_BYTES)) return null
        val candidates = listOf(input.trim(), runCatching { URLDecoder.decode(input, "UTF-8") }.getOrDefault(input).trim())
        for (candidate in candidates.distinct()) {
            val jsonStart = candidate.indexOf('{')
            val jsonEnd = candidate.lastIndexOf('}')
            if (jsonStart >= 0 && jsonEnd > jsonStart) {
                val json = runCatching { JSONObject(candidate.substring(jsonStart, jsonEnd + 1)) }.getOrNull()
                if (strictShare) {
                    // A structured share is never reinterpreted as loose key/value text.
                    return json?.let { findSingleShareRecord(it) }
                }
                if (json != null) findDevice(json)?.let { return it }
            }
            val flat = parseKeyValue(candidate, strictShare)
            if (flat != null) return flat
        }
        return null
    }

    private fun findSingleShareRecord(root: JSONObject): Result? {
        val records = mutableListOf<Result>()
        var ambiguous = false
        fun visit(value: Any?, depth: Int) {
            if (depth > XmeyeSharePolicy.MAX_DEPTH) { ambiguous = true; return }
            when (value) {
                is JSONObject -> {
                    val flat = JSONObject()
                    val seen = mutableMapOf<String, String>()
                    val keys = value.keys()
                    while (keys.hasNext()) {
                        val key = keys.next()
                        val child = value.opt(key)
                        if (child is JSONObject || child is JSONArray) visit(child, depth + 1)
                        else if (child is String || child is Number) {
                            val normalized = normalize(key)
                            val text = child.toString()
                            if (seen.containsKey(normalized) && seen[normalized] != text) ambiguous = true
                            seen[normalized] = text
                            flat.put(key, child)
                        }
                    }
                    val uidFields = setOf("devid", "deviceid", "devmac", "devsn", "devno", "serial", "serialno",
                        "serialnumber", "sn", "uid", "did", "mac", "p2puid", "deviceuid")
                    val userFields = setOf("username", "loginname", "loginuser", "devuser", "user", "account", "loginaccount")
                    val passFields = setOf("password", "loginpwd", "loginpass", "devpwd", "pwd", "passwd", "pass", "loginpassword")
                    if (seen.keys.any { it in uidFields }) {
                        for (aliases in listOf(uidFields, userFields, passFields)) {
                            if (seen.filterKeys { it in aliases }.values.distinct().size > 1) ambiguous = true
                        }
                        findDevice(flat)?.let(records::add)
                    }
                }
                is JSONArray -> for (i in 0 until value.length()) visit(value.opt(i), depth + 1)
            }
        }
        visit(root, 0)
        return if (ambiguous) null else XmeyeSharePolicy.uniqueRecord(records)
    }

    private fun normalize(key: String): String =
        key.lowercase(Locale.ROOT).filter { it.isLetterOrDigit() }

    private fun findDevice(root: JSONObject): Result? {
        // XMEye shareInfo JSON has distinct userId, devId, pwd and loginName fields.
        // Never mistake userId (share/account identity) for the camera login name or device UID.
        val idKeys = setOf("devid", "deviceid", "devmac", "devsn", "devno", "serial", "serialno",
            "serialnumber", "sn", "uid", "did", "mac", "p2puid", "deviceuid")
        val userKeys = setOf("username", "loginname", "loginuser", "devuser", "user", "account", "loginaccount")
        val passKeys = setOf("password", "loginpwd", "loginpass", "devpwd", "pwd", "passwd", "pass", "loginpassword")
        var userId: String? = null
        var id: String? = null
        var user: String? = null
        var pass: String? = null
        var type = 0
        var time = 0

        fun walk(value: Any?) {
            when (value) {
                is JSONObject -> {
                    val keys = value.keys()
                    while (keys.hasNext()) {
                        val key = keys.next()
                        val child = value.opt(key)
                        val normalized = normalize(key)
                        val text = when (child) {
                            is String, is Number -> child.toString().trim().takeIf { it.isNotBlank() && it != "null" }
                            else -> null
                        }
                        if (text != null) {
                            if (normalized == "userid" && userId == null) userId = text
                            if (id == null && normalized in idKeys) id = text
                            if (user == null && normalized in userKeys) user = text
                            if (pass == null && normalized in passKeys) pass = text
                            if (normalized in setOf("type", "devtype", "devicetype", "ntype")) type = text.toIntOrNull() ?: type
                            if (normalized in setOf("time", "infotime", "ninfotime", "sharetimes")) time = text.toIntOrNull() ?: time
                        }
                        if (child is JSONObject || child is JSONArray) walk(child)
                    }
                }
                is JSONArray -> for (i in 0 until value.length()) walk(value.opt(i))
            }
        }
        walk(root)
        val deviceId = id?.takeIf { it.length >= 5 } ?: return null
        val username = user?.takeIf { it.isNotBlank() } ?: "admin"
        return Result(userId.orEmpty(), deviceId, username, pass.orEmpty(), type, time)
    }

    private fun parseKeyValue(value: String, strictShare: Boolean = false): Result? {
        val fields = linkedMapOf<String, String>()
        val regex = Regex("""(?i)([A-Za-z][A-Za-z0-9_ -]{1,24})\s*[:=]\s*["']?([^,;\r\n"'&]+)""")
        for (match in regex.findAll(value)) {
            val key = normalize(match.groupValues[1].trim())
            val text = match.groupValues[2].trim()
            if (strictShare && fields.containsKey(key) && fields[key] != text) return null
            fields[key] = text
        }
        if (strictShare) {
            val aliases = listOf(
                setOf("devid", "deviceid", "devmac", "devsn", "devno", "serial", "serialno", "serialnumber", "sn", "uid", "did", "mac"),
                setOf("username", "loginname", "loginuser", "devuser", "user", "account"),
                setOf("password", "loginpwd", "loginpass", "devpwd", "pwd", "passwd", "pass")
            )
            if (aliases.any { group -> fields.filterKeys { it in group }.values.distinct().size > 1 }) return null
            if (XmeyeSharePolicy.explicitlyRejected(fields["success"], fields["result"]) ||
                XmeyeSharePolicy.explicitlyRejected(null, fields["ret"]) ||
                XmeyeSharePolicy.explicitlyExpired(fields["expired"], fields["valid"]) ||
                XmeyeSharePolicy.explicitlyExpired(fields["isexpired"], fields["isvalid"])) return null
        }
        fun get(keys: Set<String>) = keys.firstNotNullOfOrNull { fields[it] }
        val userId = get(setOf("userid")).orEmpty()
        val id = get(setOf("devid", "deviceid", "devmac", "devsn", "devno", "serial", "serialno", "serialnumber", "sn", "uid", "did", "mac"))
            ?.takeIf { it.length >= 5 } ?: return null
        val user = get(setOf("username", "loginname", "loginuser", "devuser", "user", "account"))
            ?.takeIf { it.isNotBlank() } ?: "admin"
        val pass = get(setOf("password", "loginpwd", "loginpass", "devpwd", "pwd", "passwd", "pass")).orEmpty()
        return Result(userId, id, user, pass, 0, 0)
    }
}

/**
 * FunSDK runs in a dedicated process. A native SIGSEGV kills only this provider process,
 * never the camera UI process. A persisted pending flag disables the native decoder after
 * a previous native crash, preventing repeated crashes on subsequent scans.
 */
class XmeyeFunSdkQrProvider : android.content.ContentProvider() {
    override fun onCreate(): Boolean = true

    override fun query(
        uri: android.net.Uri, projection: Array<out String>?, selection: String?,
        selectionArgs: Array<out String>?, sortOrder: String?
    ): android.database.Cursor? = null

    override fun getType(uri: android.net.Uri): String? = null

    override fun insert(uri: android.net.Uri, values: android.content.ContentValues?): android.net.Uri? = null

    override fun delete(uri: android.net.Uri, selection: String?, selectionArgs: Array<out String>?): Int = 0

    override fun update(
        uri: android.net.Uri, values: android.content.ContentValues?, selection: String?,
        selectionArgs: Array<out String>?
    ): Int = 0

    @Synchronized
    override fun call(method: String, arg: String?, extras: android.os.Bundle?): android.os.Bundle {
        val out = android.os.Bundle()
        if (android.os.Binder.getCallingUid() != android.os.Process.myUid() || method != "decode") {
            out.putBoolean("ok", false)
            out.putString("diagnostic", "Desteklenmeyen FunSDK işlemi")
            return out
        }
        val ctx = context ?: run {
            out.putBoolean("ok", false)
            out.putString("diagnostic", "FunSDK servis bağlamı bulunamadı")
            return out
        }
        val prefs = ctx.getSharedPreferences("funsdk_guard", android.content.Context.MODE_PRIVATE)
        // Clear a stale crash-disable flag once after an app update. A crash in this
        // version still disables FunSDK for the rest of this installation version.
        val installedUpdateTime = ctx.packageManager.getPackageInfo(ctx.packageName, 0).lastUpdateTime
        if (prefs.getLong("guard_update_time", -1L) != installedUpdateTime) {
            prefs.edit().clear().putLong("guard_update_time", installedUpdateTime).commit()
        }
        if (prefs.getBoolean("pending", false)) {
            prefs.edit().putBoolean("pending", false).putBoolean("disabled", true).commit()
        }
        if (prefs.getBoolean("disabled", false)) {
            out.putBoolean("ok", false)
            out.putString("diagnostic", "Önceki QR okumasında FunSDK native kodu çöktü; güvenlik için QR çözümleyici devre dışı bırakıldı.")
            return out
        }
        prefs.edit().putBoolean("pending", true).commit()
        try {
            val decoded = XmeyeFunSdkQrDecoder.decodeNative(
                arg.orEmpty(), extras?.getBoolean("recognizedShare") == true
            )
            out.putBoolean("ok", decoded != null)
            out.putString("diagnostic", XmeyeFunSdkQrDecoder.lastDiagnostic)
            if (decoded != null) {
                out.putString("userId", decoded.userId)
                out.putString("deviceId", decoded.deviceId)
                out.putString("username", decoded.username)
                out.putString("password", decoded.password)
                out.putInt("deviceType", decoded.deviceType)
                out.putInt("infoTime", decoded.infoTime)
            }
        } catch (e: Throwable) {
            out.putBoolean("ok", false)
            out.putString("diagnostic", "FunSDK işlem hatası: ${e.javaClass.simpleName}")
        } finally {
            prefs.edit().putBoolean("pending", false).commit()
        }
        return out
    }
}
