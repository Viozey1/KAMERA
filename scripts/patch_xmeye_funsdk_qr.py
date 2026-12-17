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
# Repositories are centrally managed by settings.gradle; do not add project repositories.\ngradle.write_text(g, encoding="utf-8")

JAVA.mkdir(parents=True, exist_ok=True)
decoder = r'''package com.bulut.kamera

import android.util.Log
import java.lang.reflect.Modifier
import org.json.JSONObject

/** Android FunSDK: com.lib.FunSDK.DecQRCodeDevInfo(String): String. */
object XmeyeFunSdkQrDecoder {
    data class Result(val deviceId: String, val username: String, val password: String, val deviceType: Int, val infoTime: Int)
    private const val TAG = "XmeyeQrDecoder"

    fun decode(qr: String): Result? {
        if (qr.isBlank()) return null
        return runCatching {
            runCatching { System.loadLibrary("FunSDK") }
            val sdk = Class.forName("com.lib.FunSDK")
            for (name in listOf("DecQRCodeDevInfo", "DecDevInfo")) {
                val method = sdk.methods.firstOrNull {
                    it.name.equals(name, true) && Modifier.isStatic(it.modifiers) &&
                        it.parameterTypes.contentEquals(arrayOf(String::class.java)) && it.returnType == String::class.java
                } ?: continue
                val decoded = (method.invoke(null, qr) as? String)?.trim().orEmpty()
                if (decoded.isNotBlank()) parsePayload(decoded)?.let { return it }
            }
            null
        }.getOrElse {
            Log.w(TAG, "FunSDK QR decoder unavailable or rejected this QR", it)
            null
        }
    }

    private fun parsePayload(value: String): Result? {
        val json = runCatching { JSONObject(value) }.getOrNull() ?: return null
        fun pick(vararg keys: String): String? = keys.firstNotNullOfOrNull { key ->
            json.optString(key).takeIf { it.isNotBlank() && it != "null" }
        }
        val id = pick("DevId", "devId", "deviceId", "DeviceID", "sn", "SN", "serial", "SerialNo", "uid", "UID") ?: return null
        val user = pick("UserName", "username", "user", "User", "LoginName") ?: return null
        return Result(id, user, pick("Password", "password", "pwd", "PassWord").orEmpty(),
            json.optInt("type", json.optInt("nType", 0)), json.optInt("time", json.optInt("nInfoTime", 0)))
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
