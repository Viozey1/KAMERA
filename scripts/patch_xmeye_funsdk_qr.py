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
dependency = "implementation 'io.github.xmcamera:libxmfunsdk:2.1'"
if "io.github.xmcamera:libxmfunsdk" not in g:
    if "dependencies {" not in g:
        raise SystemExit("Gradle dependencies block not found")
    g = g.replace("dependencies {", "dependencies {\n    " + dependency, 1)
if "mavenCentral()" not in g:
    # A project-level repository block is valid for the app module.
    g += "\nrepositories { mavenCentral() }\n"
gradle.write_text(g, encoding="utf-8")

JAVA.mkdir(parents=True, exist_ok=True)
decoder = r'''package com.bulut.kamera

import android.util.Log
import java.lang.reflect.Modifier
import java.nio.charset.Charset

/**
 * Adapter for Xiongmai FunSDK's FUN_DecDevInfo QR decoder.
 *
 * The official iOS SDK exposes:
 * FUN_DecDevInfo(qr, deviceId, user, password, type, infoTime).
 * The Android SDK is loaded as the official Maven artifact; reflection keeps
 * this app buildable across FunSDK releases with slightly different wrappers.
 */
object XmeyeFunSdkQrDecoder {
    data class Result(
        val deviceId: String,
        val username: String,
        val password: String,
        val deviceType: Int,
        val infoTime: Int
    )

    private const val TAG = "XmeyeQrDecoder"

    fun decode(qr: String): Result? {
        if (qr.isBlank()) return null
        return runCatching {
            // The Maven AAR contains libFunSDK.so. Load lazily so devices without
            // a supported ABI can still use every non-XMEye feature.
            runCatching { System.loadLibrary("FunSDK") }
            val candidates = listOf(
                "com.lib.funsdk.FunSDK",
                "com.lib.funsdk.support.FunSDK",
                "com.lib.funsdk.utils.FunSDK"
            )
            val sdkClass = candidates.firstNotNullOfOrNull { name ->
                runCatching { Class.forName(name) }.getOrNull()
            } ?: return null

            val methods = sdkClass.declaredMethods.filter {
                it.name.equals("DecDevInfo", true) ||
                    it.name.equals("FUN_DecDevInfo", true)
            }
            for (method in methods) {
                if (!Modifier.isStatic(method.modifiers)) continue
                method.isAccessible = true
                val p = method.parameterTypes
                try {
                    if (p.size == 6 &&
                        p[0] == String::class.java &&
                        p[1] == ByteArray::class.java &&
                        p[2] == ByteArray::class.java &&
                        p[3] == ByteArray::class.java &&
                        p[4] == IntArray::class.java &&
                        p[5] == IntArray::class.java
                    ) {
                        val id = ByteArray(256)
                        val user = ByteArray(64)
                        val pass = ByteArray(128)
                        val type = intArrayOf(0)
                        val time = intArrayOf(0)
                        method.invoke(null, qr, id, user, pass, type, time)
                        val decodedId = cString(id)
                        val decodedUser = cString(user)
                        if (decodedId.isNotBlank() && decodedUser.isNotBlank()) {
                            return Result(decodedId, decodedUser, cString(pass), type[0], time[0])
                        }
                    }

                    // Some SDK builds expose the compact char* result overload.
                    if (p.size == 2 && p[0] == String::class.java && p[1] == ByteArray::class.java) {
                        val output = ByteArray(512)
                        val returned = method.invoke(null, qr, output)
                        val payload = (returned as? String)?.takeIf { it.isNotBlank() }
                            ?: cString(output)
                        parseCompactPayload(payload)?.let { return it }
                    }
                } catch (e: Throwable) {
                    Log.w(TAG, "FunSDK QR decoder overload failed: ${method.name}", e)
                }
            }
            null
        }.getOrElse {
            Log.w(TAG, "FunSDK QR decoder unavailable or rejected this QR", it)
            null
        }
    }

    private fun cString(bytes: ByteArray): String {
        val end = bytes.indexOf(0).let { if (it < 0) bytes.size else it }
        return String(bytes, 0, end, Charset.forName("UTF-8")).trim()
    }

    private fun parseCompactPayload(value: String): Result? {
        // The compact overload's output format varies by SDK generation.
        // Accept only explicit JSON key/value fields; never guess substrings.
        val json = runCatching { org.json.JSONObject(value) }.getOrNull() ?: return null
        val id = first(json, "DevId", "devId", "sn", "serial", "uid") ?: return null
        val user = first(json, "UserName", "username", "user") ?: return null
        val pass = first(json, "Password", "password", "pwd").orEmpty()
        val type = json.optInt("type", json.optInt("nType", 0))
        val time = json.optInt("time", json.optInt("nInfoTime", 0))
        return Result(id, user, pass, type, time)
    }

    private fun first(json: org.json.JSONObject, vararg keys: String): String? =
        keys.firstNotNullOfOrNull { key ->
            json.optString(key).takeIf { it.isNotBlank() && it != "null" }
        }
}
'''
(JAVA / "XmeyeFunSdkQrDecoder.kt").write_text(decoder, encoding="utf-8")

p = PARSER.read_text(encoding="utf-8")
if "data class Xmeye(" not in p:
    p = p.replace(
        "    data class Did(val did: String) : QrCamera()",
        "    data class Did(val did: String) : QrCamera()\n    data class Xmeye(val deviceId: String, val username: String, val password: String, val deviceType: Int, val infoTime: Int) : QrCamera()",
        1
    )
if "XmeyeFunSdkQrDecoder.decode" not in p:
    marker = "    fun parse(rawInput: String): QrCamera {"
    if marker not in p:
        raise SystemExit("QrCameraParser.parse anchor not found")
    p = p.replace(
        marker,
        marker + "\n        XmeyeFunSdkQrDecoder.decode(rawInput)?.let { decoded ->\n            return QrCamera.Xmeye(decoded.deviceId, decoded.username, decoded.password, decoded.deviceType, decoded.infoTime)\n        }",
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
                val deviceId = field("XMEye cihaz UID / seri numarası", parsed.deviceId)
                val username = field("Kullanıcı adı", parsed.username)
                val password = field("Kamera şifresi", parsed.password, true)
                android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                    .setTitle("XMEye QR kodu çözüldü")
                    .setMessage("Xiongmai FunSDK ile çözümlendi. Cihaz türü: ${parsed.deviceType}")
                    .setView(fields)
                    .setPositiveButton("Bilgileri kopyala") { _, _ ->
                        val text = "UID: ${deviceId.text}\nKullanıcı: ${username.text}\nŞifre: ${password.text}"
                        val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                        clipboard.setPrimaryClip(android.content.ClipData.newPlainText("XMEye cihaz bilgileri", text))
                        android.widget.Toast.makeText(this, "XMEye bilgileri kopyalandı", android.widget.Toast.LENGTH_SHORT).show()
                    }
                    .setNegativeButton("Kapat", null).show()
            }
'''
    m = m.replace(marker, branch + marker, 1)
MAIN.write_text(m, encoding="utf-8")
print("Installed official FunSDK QR decoder adapter and XMEye credential result UI.")
