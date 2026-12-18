from pathlib import Path
import re

BASE = Path("source/bulutkamera-work")
APP = BASE / "app"
JAVA = APP / "src/main/java/com/bulut/kamera"
PARSER = JAVA / "QrCameraParser.kt"
MAIN = JAVA / "MainActivity.kt"

# Use Xiongmai's official FunSDK package for its own QR decoder.
gradle_files = list(APP.glob("build.gradle")) + list(APP.glob("build.gradle.kts"))
if not gradle_files:
    raise SystemExit("app/build.gradle not found")
gradle = gradle_files[0]
g = gradle.read_text(encoding="utf-8")
is_kts = gradle.suffix == ".kts"
dependency = 'implementation("io.github.xmcamera:libxmfunsdk:2.1")' if is_kts else "implementation 'io.github.xmcamera:libxmfunsdk:2.1'"
if "io.github.xmcamera:libxmfunsdk" not in g:
    if "dependencies {" not in g:
        raise SystemExit("Gradle dependencies block not found")
    g = g.replace("dependencies {", "dependencies {\n    " + dependency, 1)
# Use the vendor-documented stable FunSDK 2.1 package. It already contains the
# matching UI classes; adding a separate UILibrary AAR duplicates those classes.

# FunSDK only ships arm64-v8a / armeabi-v7a native libraries (no x86).
if "abiFilters" not in g and "defaultConfig {" in g:
    abi = 'ndk { abiFilters += listOf("armeabi-v7a", "arm64-v8a") }' if is_kts else 'ndk { abiFilters "armeabi-v7a", "arm64-v8a" }'
    g = g.replace("defaultConfig {", "defaultConfig {\n        " + abi, 1)

# Repositories are centrally managed by settings.gradle; do not add project repositories.
# FIX: the write was previously swallowed by the comment above, so the dependency was never saved.
gradle.write_text(g, encoding="utf-8")
if "io.github.xmcamera:libxmfunsdk" not in gradle.read_text(encoding="utf-8"):
    raise SystemExit("FunSDK dependency could not be written to " + str(gradle))

JAVA.mkdir(parents=True, exist_ok=True)
decoder = r'''package com.bulut.kamera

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
        if (qr.isBlank()) {
            lastDiagnostic = "QR metni boş"
            return null
        }
        return try {
            // XMEye share QR is a URL: https://d.jfapp.net/XMEye?shareInfo=...
            // Pass the shareInfo token (not the URL wrapper) to the isolated FunSDK decoder.
            val qrUri = runCatching { android.net.Uri.parse(qr.trim()) }.getOrNull()
            val shareInfo = if (qrUri != null &&
                qrUri.scheme in listOf("http", "https") &&
                qrUri.host?.equals("d.jfapp.net", ignoreCase = true) == true &&
                qrUri.path?.trimEnd('/')?.equals("/XMEye", ignoreCase = true) == true
            ) qrUri.getQueryParameter("shareInfo") else null
            val payload = shareInfo?.takeIf { it.isNotBlank() } ?: qr.trim()
            if (shareInfo != null && shareInfo.isBlank()) {
                lastDiagnostic = "XMEye paylaşım bağlantısında shareInfo boş"
                return null
            }
            val appContext = context.applicationContext
            val authority = "${appContext.packageName}.funsdkqr"
            val uri = android.net.Uri.parse("content://$authority")
            val providerInfo = appContext.packageManager.resolveContentProvider(authority, 0)
                ?: throw IllegalStateException("FunSDK sağlayıcısı manifestte bulunamadı: $authority")
            val client = appContext.contentResolver.acquireContentProviderClient(uri)
                ?: throw IllegalStateException("FunSDK ayrı süreç sağlayıcısına bağlanılamadı: ${providerInfo.processName}")
            val result = try {
                client.call("decode", payload, null)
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
            lastDiagnostic = "FunSDK ayrı süreç hatası: ${e.cause?.javaClass?.simpleName ?: e.javaClass.simpleName}: ${(e.cause?.message ?: e.message)?.take(240) ?: "Açıklama yok"}"
            Log.w(TAG, lastDiagnostic, e)
            null
        }
    }

    internal fun decodeNative(qr: String): Result? {
        if (qr.isBlank()) {
            lastDiagnostic = "QR metni boş"
            return null
        }
        return try {
            // FunSDK JNI is loaded and called only inside the isolated provider process.
            val nativeLoad = runCatching { System.loadLibrary("FunSDK") }
            if (nativeLoad.isFailure) {
                lastDiagnostic = "FunSDK native kütüphanesi yüklenemedi: ${nativeLoad.exceptionOrNull()?.javaClass?.simpleName}"
                Log.w(TAG, lastDiagnostic, nativeLoad.exceptionOrNull())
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
                            Log.w(TAG, lastDiagnostic, e)
                            return null
                        }
                    }
                }
            }

            var foundMethod = false
            for (name in listOf("DecGeneralDevInfo", "DecQRCodeDevInfo", "DecDevInfo")) {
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
                if (decoded.isBlank()) {
                    lastDiagnostic = "$name boş sonuç döndürdü"
                    continue
                }
                parsePayload(decoded)?.let {
                    lastDiagnostic = "$name ile cihaz bilgileri çözüldü"
                    return it
                }
                lastDiagnostic = "$name veri döndürdü ancak cihaz alanları tanınmadı (çıktı biçimi: ${decoded.take(1)})"
                // Some SDK builds wrap the decoder result in another Base64 layer.
                val nested = runCatching {
                    String(Base64.decode(decoded, Base64.DEFAULT), Charsets.UTF_8).trim()
                }.getOrNull()
                if (!nested.isNullOrBlank()) {
                    parsePayload(nested)?.let {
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
            Log.w(TAG, lastDiagnostic, e)
            null
        }
    }

    private fun parsePayload(input: String): Result? {
        val candidates = listOf(input.trim(), runCatching { URLDecoder.decode(input, "UTF-8") }.getOrDefault(input).trim())
        for (candidate in candidates.distinct()) {
            val jsonStart = candidate.indexOf('{')
            val jsonEnd = candidate.lastIndexOf('}')
            if (jsonStart >= 0 && jsonEnd > jsonStart) {
                val json = runCatching { JSONObject(candidate.substring(jsonStart, jsonEnd + 1)) }.getOrNull()
                if (json != null) findDevice(json)?.let { return it }
            }
            val flat = parseKeyValue(candidate)
            if (flat != null) return flat
        }
        return null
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

    private fun parseKeyValue(value: String): Result? {
        val fields = linkedMapOf<String, String>()
        val regex = Regex("""(?i)([A-Za-z][A-Za-z0-9_ -]{1,24})\s*[:=]\s*["']?([^,;\r\n"'&]+)""")
        for (match in regex.findAll(value)) fields[normalize(match.groupValues[1].trim())] = match.groupValues[2].trim()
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

    override fun call(method: String, arg: String?, extras: android.os.Bundle?): android.os.Bundle {
        val out = android.os.Bundle()
        if (method != "decode") {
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
            val decoded = XmeyeFunSdkQrDecoder.decodeNative(arg.orEmpty())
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
'''
(JAVA / "XmeyeFunSdkQrDecoder.kt").write_text(decoder, encoding="utf-8")

# Register the isolated ContentProvider. Android starts it in :funsdk_qr; a native
# crash in libFunSDK therefore cannot terminate MainActivity.
manifest = APP / "src/main/AndroidManifest.xml"
if not manifest.exists():
    raise SystemExit("AndroidManifest.xml not found: " + str(manifest))
xml = manifest.read_text(encoding="utf-8")
if "XmeyeFunSdkQrProvider" not in xml:
    app_open = re.search(r"<application\b[^>]*>", xml)
    if not app_open:
        raise SystemExit("AndroidManifest application tag not found")
    provider_tag = """
        <provider
            android:name=".XmeyeFunSdkQrProvider"
            android:authorities="${applicationId}.funsdkqr"
            android:exported="false"
            android:process=":funsdk_qr" />
"""
    xml = xml[:app_open.end()] + provider_tag + xml[app_open.end():]
    manifest.write_text(xml, encoding="utf-8")

p = PARSER.read_text(encoding="utf-8")
if "data class Xmeye(" not in p:
    p = p.replace(
        "    data class Did(val did: String) : QrCamera()",
        "    data class Did(val did: String) : QrCamera()\n    data class Xmeye(val userId: String, val deviceId: String, val username: String, val password: String, val deviceType: Int, val infoTime: Int) : QrCamera()",
        1
    )
if "XmeyeFunSdkQrDecoder.decode" not in p:
    marker = "    fun parse(rawInput: String): QrCamera {"
    if marker not in p:
        raise SystemExit("QrCameraParser.parse anchor not found")
    contextual_marker = "    fun parse(rawInput: String, context: android.content.Context): QrCamera {"
    p = p.replace(
        marker,
        contextual_marker + "\n        XmeyeFunSdkQrDecoder.decode(context, rawInput)?.let { decoded ->\n            return QrCamera.Xmeye(decoded.userId, decoded.deviceId, decoded.username, decoded.password, decoded.deviceType, decoded.infoTime)\n        }",
        1
    )
# Remove the unsafe 20-character substring heuristic. It could mistake random QR
# payload bytes for a UID and silently discard the username/password fields.
p = re.sub(
    r"\n\s*// XMEye UID:.*?\n\s*if \(xmeyeUid != null\) return QrCamera\.Did\(xmeyeUid\)\n",
    "\n",
    p,
    flags=re.S
)
PARSER.write_text(p, encoding="utf-8")

m = MAIN.read_text(encoding="utf-8")
# Pass the live Activity context explicitly; do not reflect into hidden Android internals.
old_parse_call = "QrCameraParser.parse(raw)"
if old_parse_call not in m:
    raise SystemExit("MainActivity QR parser call anchor not found")
m = m.replace(old_parse_call, "QrCameraParser.parse(raw, this)", 1)
# Surface the actual native decoder failure in the existing Unknown QR dialog.
# This prevents a generic UID warning from hiding a missing JNI/API problem.
m = m.replace(
    "Bu metin desteklenen UID biçimlerinden biri değil.",
    "Bu metin desteklenen UID biçimlerinden biri değil.\\n\\nFunSDK tanılama: ${XmeyeFunSdkQrDecoder.lastDiagnostic}"
)
if "is QrCamera.Xmeye ->" not in m:
    marker = "            is QrCamera.Did -> {"
    if marker not in m:
        raise SystemExit("MainActivity DID QR branch not found")
    branch = r'''            is QrCamera.Xmeye -> {
                val fields = android.widget.LinearLayout(this).apply {
                    orientation = android.widget.LinearLayout.VERTICAL
                    setPadding(24, 8, 24, 8)
                }
                fun field(label: String, value: String, secret: Boolean = false): android.widget.EditText {
                    val edit = android.widget.EditText(this).apply {
                        hint = label
                        setText(value)
                        isSingleLine = true
                        if (secret) inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
                    }
                    fields.addView(edit)
                    return edit
                }
                val userId = field("XMEye userId (bilgi)", parsed.userId)
                val deviceId = field("Kayıt cihazı UID / seri numarası", parsed.deviceId)
                val username = field("Kamera kullanıcı adı", parsed.username)
                val password = field("Kamera şifresi", parsed.password, true)
                val dialog = android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                    .setTitle("XMEye QR kodu çözüldü")
                    .setMessage("Bilgileri kontrol et. Ekle dediğinde XMEye ayrı cihaz profili olarak kaydedilir; Dahua P2P motoru kullanılmaz. Cihaz türü: ${parsed.deviceType}")
                    .setView(fields)
                    .setPositiveButton("Ekle", null)
                    .setNeutralButton("Bilgileri kopyala", null)
                    .setNegativeButton("Kapat", null)
                    .create()
                dialog.setOnShowListener {
                    dialog.getButton(android.app.AlertDialog.BUTTON_POSITIVE).setOnClickListener {
                        val uid = deviceId.text.toString().trim()
                        val login = username.text.toString().trim()
                        val secret = password.text.toString()
                        if (uid.isBlank() || login.isBlank() || secret.isBlank()) {
                            android.widget.Toast.makeText(this, "UID, kullanıcı adı ve şifre zorunlu.", android.widget.Toast.LENGTH_LONG).show()
                            return@setOnClickListener
                        }
                        val duplicate = cameraRepository.all().firstOrNull {
                            it.brand.equals("XMEye", true) && it.serialNumber.equals(uid, true)
                        }
                        if (duplicate != null) {
                            dialog.dismiss()
                            renderSavedCameras()
                            statusView.text = "${duplicate.name}: bu XMEye cihazı zaten kayıtlı."
                            return@setOnClickListener
                        }
                        val profile = runCatching {
                            CameraProfile(
                                id = java.util.UUID.randomUUID().toString(),
                                name = uid,
                                brand = "XMEye",
                                host = "XMEye-P2P",
                                username = login,
                                isP2p = true,
                                serialNumber = uid,
                                deviceUserId = userId.text.toString().trim(),
                                deviceType = parsed.deviceType
                            )
                        }.getOrElse {
                            android.widget.Toast.makeText(this, "Cihaz profili oluşturulamadı: ${it.message}", android.widget.Toast.LENGTH_LONG).show()
                            return@setOnClickListener
                        }
                        runCatching { cameraRepository.upsert(profile, secret) }
                            .onSuccess {
                                dialog.dismiss()
                                renderSavedCameras()
                                statusView.text = "XMEye cihazı ayrı P2P profili olarak kaydedildi. Bağlantı motoru henüz etkin değil."
                                android.widget.Toast.makeText(this, "XMEye cihazı eklendi.", android.widget.Toast.LENGTH_SHORT).show()
                            }
                            .onFailure {
                                android.widget.Toast.makeText(this, "Kayıt başarısız: ${it.message}", android.widget.Toast.LENGTH_LONG).show()
                            }
                    }
                    dialog.getButton(android.app.AlertDialog.BUTTON_NEUTRAL).setOnClickListener {
                        val text = "userId: ${userId.text}\\nKayıt cihazı UID: ${deviceId.text}\\nCihaz kullanıcı adı: ${username.text}\\nKayıt cihazı şifresi: ${password.text}"
                        val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                        clipboard.setPrimaryClip(android.content.ClipData.newPlainText("XMEye cihaz bilgileri", text))
                        android.widget.Toast.makeText(this, "XMEye bilgileri kopyalandı", android.widget.Toast.LENGTH_SHORT).show()
                    }
                }
                dialog.show()
            }
'''
    m = m.replace(marker, branch + marker, 1)
MAIN.write_text(m, encoding="utf-8")

# Persist XMEye identity metadata without changing the existing Dahua profile fields.
profile_file = JAVA / "CameraProfile.kt"
profile_text = profile_file.read_text(encoding="utf-8")
if "val deviceUserId:" not in profile_text:
    profile_text = profile_text.replace(
        '    val httpPort: Int = 80',
        '    val httpPort: Int = 80,' + chr(10) + '    val deviceUserId: String = "",' + chr(10) + '    val deviceType: Int = 0',
        1
    )
profile_file.write_text(profile_text, encoding="utf-8")

repo_file = JAVA / "CameraRepository.kt"
repo_text = repo_file.read_text(encoding="utf-8")
if '.put("deviceUserId"' not in repo_text:
    repo_text = repo_text.replace(
        '.put("httpPort", profile.httpPort))',
        '.put("httpPort", profile.httpPort)' + chr(10) + '                .put("deviceUserId", profile.deviceUserId)' + chr(10) + '                .put("deviceType", profile.deviceType))',
        1
    )
if 'deviceUserId = optString("deviceUserId"' not in repo_text:
    repo_text = repo_text.replace(
        'httpPort = optInt("httpPort", 80)',
        'httpPort = optInt("httpPort", 80),' + chr(10) + '        deviceUserId = optString("deviceUserId", ""),' + chr(10) + '        deviceType = optInt("deviceType", 0)',
        1
    )
repo_file.write_text(repo_text, encoding="utf-8")

# Keep XMEye profiles completely out of the existing Dahua P2P tunnel path.
playback_marker = '        val cachedP2p = savedProfile?.takeIf { it.isP2p }'
playback_guard = '''        if (savedProfile?.brand.equals("XMEye", true)) {
            statusView.text = "XMEye cihazı kayıtlı. Ayrı XMEye FunSDK P2P bağlantı motoru henüz bağlanmadı; Dahua P2P motoru kullanılmadı."
            connectBtn.text = "Bağlan"
            return
        }
'''
if playback_marker not in m:
    raise SystemExit("Saved P2P playback anchor not found")
if "Ayrı XMEye FunSDK P2P bağlantı motoru henüz bağlanmadı" not in m:
    m = m.replace(playback_marker, playback_guard + playback_marker, 1)
    MAIN.write_text(m, encoding="utf-8")



# FunVideoView is sample-app source, not part of the published SDK AAR.
# Use the documented FunSDK.MediaRealPlay API with the vendor GLSurfaceView20.
connection = r'''package com.bulut.kamera

import android.content.Context
import android.graphics.Color
import android.os.Message
import android.util.Log
import com.video.opengl.GLSurfaceView20
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.TextView
import com.basic.G
import com.lib.EFUN_ATTR
import com.lib.EUIMSG
import com.lib.FunSDK
import com.lib.IFunSDKResult
import com.lib.MsgContent
import com.lib.sdk.struct.SInitParam
import java.io.File

class XmeyeFunSdkConnection(
    context: Context,
    private val deviceId: String,
    private val username: String,
    private val password: String,
    private val channelIndex: Int,
    private val onStatus: (String) -> Unit,
    private val onReady: () -> Unit
) : FrameLayout(context), IFunSDKResult {

    private val appContext = context.applicationContext
    private val requestSeq = (System.nanoTime().toInt() and 0x7fffffff).coerceAtLeast(1)
    private val stateSeq = (requestSeq xor 0x13579BDF).coerceAtLeast(1)
    private var userHandle = -1
    private var playerHandle = 0
    private var loginRequested = false
    private var loginComplete = false
    private var startPlayCallbackReceived = false
    private var stopped = false
    private lateinit var videoSurface: GLSurfaceView20
    private val background = TextView(context).apply {
        text = "XMEye FunSDK hazırlanıyor…"
        setTextColor(Color.WHITE)
        textSize = 13f
        gravity = android.view.Gravity.CENTER
        setBackgroundColor(Color.BLACK)
    }

    init {
        setBackgroundColor(Color.BLACK)
        addView(background, LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
    }

    fun start() {
        if (loginRequested || stopped) return
        loginRequested = true
        Log.i("XmeyeFunSDK", "DIAG_V298 start deviceId=$deviceId channel=$channelIndex")
        onStatus("XMEye tanılama v298: FunSDK oturumu başlatılıyor…")
        try {
            ensureLocalSdk()
            videoSurface = GLSurfaceView20(context)
            videoSurface.setBackgroundColor(Color.BLACK)
            removeView(background)
            addView(videoSurface, LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))

            userHandle = FunSDK.RegUser(this)
            if (userHandle < 0) throw IllegalStateException("FunSDK kullanıcı oturumu açılamadı: $userHandle")
            FunSDK.SetFunIntAttr(EFUN_ATTR.FUN_MSG_HANDLE, userHandle)

            // Vendor API: device state can be queried by UID without DevLogin.
            val stateRequest = FunSDK.SysGetDevState(userHandle, deviceId, stateSeq)
            Log.i("XmeyeFunSDK", "DIAG_DEVICE_STATE request=$stateRequest uid=$deviceId seq=$stateSeq")
            onStatus("XMEye cihaz durumu sorgulanıyor; durum isteği=$stateRequest. Ardından cihaz girişi başlatılıyor…")

            onStatus("XMEye cihazına giriş yapılıyor…")
            val result = FunSDK.DevLogin(userHandle, deviceId, username, password, requestSeq)
            if (result != 0) throw IllegalStateException("DevLogin isteği reddedildi: $result")
        } catch (error: Throwable) {
            onStatus("XMEye başlatılamadı: ${error.cause?.message ?: error.message ?: error.javaClass.simpleName}")
            releaseSdkUser()
        }
    }

    override fun OnFunSDKResult(msg: Message, msgContent: MsgContent?): Int {
        if (stopped) return 0
        val diagnostic = "what=${msg.what}, arg1=${msg.arg1}, arg2=${msg.arg2}, seq=${msgContent?.seq}, arg3=${msgContent?.arg3}, playerHandle=${playerHandle}, requestSeq=${requestSeq}"
        Log.i("XmeyeFunSDK", "DIAG_CALLBACK $diagnostic")
        if (msg.what != EUIMSG.DEV_LOGIN && msg.what != EUIMSG.START_PLAY &&
            (msg.arg1 < 0 || (msgContent?.arg3 ?: 0) < 0)) {
            post {
                if (!stopped) onStatus("XMEye FunSDK hata/yanıtı: $diagnostic")
            }
        }
        when (msg.what) {
            509 -> {
                if (msgContent?.seq == stateSeq) {
                    val stateInfo = "cihaz durumu yanıtı: arg1=${msg.arg1}, arg2=${msg.arg2}, sonuç=${msgContent.arg3}, str=${msgContent.str}, veriBayt=${msgContent.pData?.size}, seq=${msgContent.seq}"
                    Log.i("XmeyeFunSDK", "DIAG_DEVICE_STATE $stateInfo")
                    post { if (!stopped) onStatus("XMEye $stateInfo") }
                }
            }
            EUIMSG.DEV_LOGIN -> {
                if (msgContent?.seq != requestSeq) return 0
                // FunSDK MsgContent.arg3 is the documented operation result; Message.arg1 is not the login result.
                val loginResult = msgContent.arg3
                if (loginResult >= 0) {
                    loginComplete = true
                    post {
                        if (stopped) return@post
                        onStatus("XMEye girişi başarılı; canlı yayın açılıyor…")
                        try {
                            // Official FunSDK API: MediaRealPlay(hUser, devId, channel, stream, hWnd, seq).
                            playerHandle = FunSDK.MediaRealPlay(
                                userHandle,
                                deviceId,
                                channelIndex.coerceAtLeast(0),
                                0,
                                videoSurface,
                                requestSeq
                            )
                            Log.i("XmeyeFunSDK", "DIAG_V298 MediaRealPlay returned playerHandle=$playerHandle userHandle=$userHandle deviceId=$deviceId channel=$channelIndex seq=$requestSeq")
                            onStatus("XMEye tanılama v298: MediaRealPlay dönüşü=$playerHandle; START_PLAY bekleniyor…")
                            postDelayed({
                                if (!stopped && !startPlayCallbackReceived) {
                                    onStatus("XMEye tanılama: MediaRealPlay çağrısından 15 saniye geçti ancak START_PLAY cevabı gelmedi. playerHandle=$playerHandle, userHandle=$userHandle, kanal=$channelIndex, stream=0, seq=$requestSeq. FunSDK callback akışında yayın yanıtı yok.")
                                }
                            }, 15_000L)
                            if (playerHandle < 0) {
                                onStatus("XMEye MediaRealPlay isteği reddedildi: dönüş=$playerHandle")
                            }
                        } catch (error: Throwable) {
                            onStatus("XMEye yayın başlatılamadı: ${error.message ?: error.javaClass.simpleName}")
                        }
                    }
                } else {
                    post {
                        if (!stopped) onStatus("XMEye cihaz girişi başarısız (sonuç $loginResult, mesaj arg1=${msg.arg1}, arg2=${msg.arg2}, seq=${msgContent?.seq}). UID/kullanıcı/şifre ve P2P erişimini kontrol edin.")
                    }
                }
            }
            EUIMSG.START_PLAY -> {
                startPlayCallbackReceived = true
                val callbackInfo = "what=${msg.what}, arg1=${msg.arg1}, arg2=${msg.arg2}, seq=${msgContent?.seq}, playerHandle=$playerHandle, requestSeq=$requestSeq"
                Log.i("XmeyeFunSDK", "DIAG_V298 START_PLAY $callbackInfo")
                if (msg.arg1 == 0) {
                    post {
                        if (!stopped) {
                            onStatus("XMEye START_PLAY başarılı (0). $callbackInfo")
                            onReady()
                        }
                    }
                } else if (msg.arg1 < 0) {
                    post {
                        if (!stopped) onStatus("XMEye START_PLAY başarısız. $callbackInfo")
                    }
                } else {
                    post {
                        if (!stopped) onStatus("XMEye START_PLAY beklenmeyen pozitif sonuç. $callbackInfo")
                    }
                }
            }
        }
        return 0
    }

    fun stop() {
        if (stopped) return
        stopped = true
        if (playerHandle > 0) {
            runCatching { FunSDK.MediaStop(playerHandle) }
            playerHandle = 0
        }
        if (loginComplete && userHandle >= 0) {
            runCatching { FunSDK.DevLogout(userHandle, deviceId, requestSeq) }
        }
        releaseSdkUser()
        if (::videoSurface.isInitialized) runCatching { removeView(videoSurface) }
    }

    private fun releaseSdkUser() {
        if (userHandle >= 0) {
            runCatching { FunSDK.UnRegUser(userHandle) }
            userHandle = -1
        }
    }

    private fun ensureLocalSdk() {
        synchronized(SDK_LOCK) {
            if (sdkInitialized) return
            val initParam = SInitParam().apply {
                st_0_nAppType = SInitParam.LOGIN_TYPE_MOBILE
            }
            val initResult = FunSDK.Init(0, G.ObjToBytes(initParam))
            if (initResult != 0) throw IllegalStateException("FunSDK.Init başarısız: $initResult")
            FunSDK.MyInitNetSDK()

            // Match the XMEye app's own P2P/RPS encryption setup before local device sessions.
            // Reflection keeps this compatible with FunSDK 2.1 builds that may omit the optional wrapper.
            val p2pEncryptMethod = FunSDK::class.java.methods.firstOrNull { method ->
                method.name == "SetP2PDataEncryptEnable" && method.parameterTypes.size == 1 &&
                    (method.parameterTypes[0] == Int::class.javaPrimitiveType || method.parameterTypes[0] == Int::class.java)
            }
            if (p2pEncryptMethod != null) {
                runCatching { p2pEncryptMethod.invoke(null, 1) }
                    .onFailure { Log.w("XmeyeFunSDK", "SetP2PDataEncryptEnable failed", it) }
            } else {
                Log.w("XmeyeFunSDK", "SetP2PDataEncryptEnable is not exposed by this FunSDK build")
            }
            runCatching { FunSDK.SetFunIntAttr(26, 1) }
                .onFailure { Log.w("XmeyeFunSDK", "SET_RPS_DATA_ENCRYPT_ENABLE failed", it) }

            val appPath = File(appContext.filesDir, "funsdk").apply { mkdirs() }
            val configPath = File(appPath, "local").apply { mkdirs() }
            FunSDK.SetFunStrAttr(EFUN_ATTR.APP_PATH, appPath.absolutePath)
            FunSDK.SetFunStrAttr(EFUN_ATTR.CONFIG_PATH, configPath.absolutePath)
            val localResult = FunSDK.SysInitLocal(configPath.absolutePath)
            if (localResult != 0) throw IllegalStateException("SysInitLocal başarısız: $localResult")
            sdkInitialized = true
        }
    }

    companion object {
        private val SDK_LOCK = Any()
        @Volatile private var sdkInitialized = false
    }
}
'''
(JAVA / "XmeyeFunSdkConnection.kt").write_text(connection, encoding="utf-8")

# Wire only saved XMEye profiles to the independent FunSDK session.
main = MAIN.read_text(encoding="utf-8")
if "private var xmeyeConnection:" not in main:
    anchor = "    private var p2pActive = false"
    if anchor not in main:
        raise SystemExit("XMEye connection state anchor not found")
    main = main.replace(anchor, anchor + "\n    private var xmeyeConnection: XmeyeFunSdkConnection? = null", 1)

old_guard = '''        if (!P2pTunnel.available(this)) {
            statusView.text = "Hata: P2P kutuphanesi (libdhp2p.so) APK icinde yok. README'ye bakin."
            connectBtn.text = "Baglan"
            return
        }

        p2pRelayRetried = relay
        p2pTcpRelayRetried = false
        p2pLegacyTypeRetried = false
        if (savedProfile?.brand.equals("XMEye", true)) {
            statusView.text = "XMEye cihazı kayıtlı. Ayrı XMEye FunSDK P2P bağlantı motoru henüz bağlanmadı; Dahua P2P motoru kullanılmadı."
            connectBtn.text = "Bağlan"
            return
        }
'''
new_guard = '''        if (savedProfile?.brand.equals("XMEye", true)) {
            val xmeyeProfile = savedProfile ?: run {
                statusView.text = "XMEye cihaz profili bulunamadı."
                connectBtn.text = "Bağlan"
                return
            }
            xmeyeConnection?.let { old ->
                old.stop()
                (old.parent as? ViewGroup)?.removeView(old)
            }
            playerView.player = null
            playerView.visibility = View.GONE
            multiCameraGrid.visibility = View.GONE
            val session = XmeyeFunSdkConnection(
                this,
                xmeyeProfile.serialNumber,
                xmeyeProfile.username,
                pass,
                (channel - 1).coerceAtLeast(0),
                onStatus = { message ->
                    statusView.text = message
                    if (::detailStateValue.isInitialized) detailStateValue.text = message
                },
                onReady = { markLive() }
            )
            xmeyeConnection = session
            detailViewer.addView(session, FrameLayout.LayoutParams(-1, -1))
            connectBtn.text = "Durdur"
            session.start()
            return
        }

        if (!P2pTunnel.available(this)) {
            statusView.text = "Hata: P2P kutuphanesi (libdhp2p.so) APK icinde yok. README'ye bakin."
            connectBtn.text = "Baglan"
            return
        }

        p2pRelayRetried = relay
        p2pTcpRelayRetried = false
        p2pLegacyTypeRetried = false
'''
if old_guard not in main:
    raise SystemExit("Existing XMEye/Dahua routing anchor not found")
main = main.replace(old_guard, new_guard, 1)

if "xmeyeConnection != null" not in main:
    main = main.replace(
        "if (multiPlayers.isNotEmpty() || player != null || p2pActive) stopPlayback()",
        "if (multiPlayers.isNotEmpty() || player != null || p2pActive || xmeyeConnection != null) stopPlayback()",
        1
    )

if "val activeXmeye = xmeyeConnection" not in main:
    stop_anchor = "    private fun stopPlayback(keepStatus: Boolean = false) {\n"
    if stop_anchor not in main:
        raise SystemExit("stopPlayback anchor not found")
    main = main.replace(stop_anchor, stop_anchor + '''        val activeXmeye = xmeyeConnection
        if (activeXmeye != null) {
            activeXmeye.stop()
            (activeXmeye.parent as? ViewGroup)?.removeView(activeXmeye)
            xmeyeConnection = null
            playerView.visibility = View.VISIBLE
        }
''', 1)
MAIN.write_text(main, encoding="utf-8")

print("Installed isolated XMEye FunSDK local-login and live-view connection flow.")

print("Installed official FunSDK QR decoder adapter and XMEye credential result UI.")
