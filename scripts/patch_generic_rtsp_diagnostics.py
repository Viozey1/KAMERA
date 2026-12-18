#!/usr/bin/env python3
"""Add a standalone RTSP diagnostic screen without changing any camera engine."""
from pathlib import Path

root = Path("source/bulutkamera-work")
java = root / "app/src/main/java/com/bulut/kamera"
manifest = root / "app/src/main/AndroidManifest.xml"
main = java / "MainActivity.kt"

activity = r'''package com.bulut.kamera

import android.app.Activity
import android.os.Bundle
import android.view.Gravity
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.io.BufferedInputStream
import java.net.Socket
import android.util.Base64
import java.util.concurrent.Executors

/**
 * Standalone diagnostics for ordinary RTSP endpoints.
 * It deliberately does not create, modify, or reuse the app's P2P/XMEye sessions.
 */
class RtspDiagnosticsActivity : Activity() {
    private val executor = Executors.newSingleThreadExecutor()
    private lateinit var hostInput: EditText
    private lateinit var portInput: EditText
    private lateinit var pathInput: EditText
    private lateinit var userInput: EditText
    private lateinit var passwordInput: EditText
    private lateinit var resultView: TextView
    private lateinit var testButton: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val density = resources.displayMetrics.density
        val pad = (18 * density).toInt()
        fun field(hintText: String, value: String = "") = EditText(this).apply {
            hint = hintText
            setText(value)
            isSingleLine = true
        }
        hostInput = field("Kamera IP adresi veya alan adı")
        portInput = field("RTSP portu", "554")
        pathInput = field("RTSP yolu", "/")
        userInput = field("Kullanıcı adı (isteğe bağlı)")
        passwordInput = field("Şifre (isteğe bağlı)").apply {
            inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
        }
        resultView = TextView(this).apply {
            text = "Bu test yalnızca standart RTSP sunucusunu kontrol eder. P2P ve XMEye bağlantılarını başlatmaz."
            textSize = 14f
            setPadding(0, pad, 0, pad)
        }
        testButton = Button(this).apply {
            text = "RTSP bağlantısını test et"
            setOnClickListener { runTest() }
        }
        val back = Button(this).apply {
            text = "Geri"
            setOnClickListener { finish() }
        }
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
            addView(TextView(this@RtspDiagnosticsActivity).apply {
                text = "RTSP bağlantı testi"
                textSize = 23f
            })
            addView(TextView(this@RtspDiagnosticsActivity).apply {
                text = "Bağlantı süresi, RTSP yanıtı ve desteklenen video codec bilgisi"
                textSize = 13f
            })
            listOf(hostInput, portInput, pathInput, userInput, passwordInput, testButton, resultView, back).forEach {
                addView(it, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
            }
        }
        setContentView(ScrollView(this).apply { addView(content) })
    }

    private fun runTest() {
        val host = hostInput.text.toString().trim()
        val port = portInput.text.toString().toIntOrNull()
        val path = pathInput.text.toString().trim().ifBlank { "/" }.let { if (it.startsWith("/")) it else "/$it" }
        val username = userInput.text.toString()
        val password = passwordInput.text.toString()
        if (host.isBlank() || port == null || port !in 1..65535) {
            resultView.text = "Geçerli IP/alan adı ve 1-65535 arası port gir."
            return
        }
        testButton.isEnabled = false
        resultView.text = "TCP bağlantısı deneniyor…"
        executor.execute {
            val report = runCatching { probe(host, port, path, username, password) }
                .fold({ it }, { "Bağlantı testi başarısız: ${it.javaClass.simpleName}: ${it.message ?: "ayrıntı yok"}" })
            runOnUiThread {
                resultView.text = report
                testButton.isEnabled = true
            }
        }
    }

    private fun probe(host: String, port: Int, path: String, username: String, password: String): String {
        val report = StringBuilder()
        val started = System.nanoTime()
        Socket().use { socket ->
            socket.tcpNoDelay = true
            socket.connect(java.net.InetSocketAddress(host, port), 4000)
            val connectedMs = (System.nanoTime() - started) / 1_000_000
            report.append("TCP bağlantısı: başarılı (${connectedMs} ms)\n")
            socket.soTimeout = 4000
            val uri = "rtsp://$host:$port$path"
            val auth = if (username.isNotBlank()) {
                "Authorization: Basic " + Base64.encodeToString("$username:$password".toByteArray(Charsets.UTF_8), Base64.NO_WRAP) + "\r\n"
            } else ""
            val options = request(socket, "OPTIONS", uri, 1, auth)
            report.append("OPTIONS: ${options.code} ${options.reason}\n")
            if (options.code == 401) {
                report.append("Kimlik doğrulama gerekli veya Digest yetkilendirmesi kullanılıyor.\n")
            } else if (options.code in 200..299) {
                val methods = options.headers["public"].orEmpty()
                if (methods.isNotBlank()) report.append("Komutlar: $methods\n")
            }
            val describeStarted = System.nanoTime()
            val describe = request(socket, "DESCRIBE", uri, 2, auth, "Accept: application/sdp\r\n")
            val describeMs = (System.nanoTime() - describeStarted) / 1_000_000
            report.append("DESCRIBE: ${describe.code} ${describe.reason} (${describeMs} ms)\n")
            if (describe.code == 401) {
                report.append("Sunucu yetki istedi. Kamera Digest auth kullanıyorsa bu temel test DESCRIBE aşamasını doğrulayamaz.\n")
            } else if (describe.code in 200..299) {
                val sdp = describe.body
                val codecs = Regex("(?im)^a=rtpmap:\\d+\\s+([^/\\r\\n]+)").findAll(sdp)
                    .map { it.groupValues[1].uppercase() }.distinct().toList()
                val resolution = Regex("(?im)^a=framesize:\\d+\\s+(\\d+)-(\\d+)").find(sdp)
                report.append("SDP alındı: ${sdp.length} bayt\n")
                report.append("Codec: ${codecs.ifEmpty { listOf("SDP içinde belirtilmedi") }.joinToString(", ")}\n")
                if (resolution != null) report.append("Çözünürlük: ${resolution.groupValues[1]}x${resolution.groupValues[2]}\n") else Unit
            } else {
                report.append("DESCRIBE yanıtı başarılı değil; RTSP kodunu kontrol et.\\n")
            }
        }
        report.append("\nNot: Bu test canlı video çözümlemeyi, P2P bağlantısını veya kamera model uyumluluğunu garanti etmez.")
        return report.toString()
    }

    private data class RtspResponse(val code: Int, val reason: String, val headers: Map<String, String>, val body: String)

    private fun request(
        socket: Socket, method: String, uri: String, cseq: Int, auth: String, extra: String = ""
    ): RtspResponse {
        val output = socket.getOutputStream()
        val message = "$method $uri RTSP/1.0\r\nCSeq: $cseq\r\nUser-Agent: BulutKamera-Diagnostics\r\n$auth$extra\r\n"
        output.write(message.toByteArray(Charsets.US_ASCII))
        output.flush()
        val input = BufferedInputStream(socket.getInputStream())
        val headerBytes = java.io.ByteArrayOutputStream()
        var state = 0
        while (headerBytes.size() < 32768 && state < 4) {
            val b = input.read()
            if (b < 0) break
            headerBytes.write(b)
            state = when {
                state == 0 && b == 13 -> 1
                state == 1 && b == 10 -> 2
                state == 2 && b == 13 -> 3
                state == 3 && b == 10 -> 4
                b == 13 -> 1
                else -> 0
            }
        }
        val raw = headerBytes.toString("UTF-8")
        val lines = raw.split("\r\n")
        val status = Regex("^RTSP/\\d\\.\\d\\s+(\\d{3})(?:\\s+(.*))?$").find(lines.firstOrNull().orEmpty())
            ?: throw IllegalStateException("Geçersiz RTSP yanıtı")
        val headers = lines.drop(1).mapNotNull { line ->
            val index = line.indexOf(':')
            if (index <= 0) null else line.substring(0, index).trim().lowercase() to line.substring(index + 1).trim()
        }.toMap()
        val length = headers["content-length"]?.toIntOrNull()?.coerceIn(0, 256 * 1024) ?: 0
        val body = ByteArray(length)
        var offset = 0
        while (offset < length) {
            val count = input.read(body, offset, length - offset)
            if (count < 0) break
            offset += count
        }
        return RtspResponse(status.groupValues[1].toInt(), status.groupValues.getOrElse(2) { "" }, headers, String(body, 0, offset, Charsets.UTF_8))
    }

    override fun onDestroy() {
        executor.shutdownNow()
        super.onDestroy()
    }
}
'''
activity_path = java / "RtspDiagnosticsActivity.kt"
if not activity_path.exists():
    activity_path.write_text(activity, encoding="utf-8")
else:
    existing = activity_path.read_text(encoding="utf-8")
    if "class RtspDiagnosticsActivity" not in existing:
        raise SystemExit("Existing diagnostics activity has unexpected content")

m = manifest.read_text(encoding="utf-8")
entry = '<activity android:name=".RtspDiagnosticsActivity" android:exported="false" />'
if entry not in m:
    anchor = '<activity android:name=".BulutQrCaptureActivity" android:exported="false" android:screenOrientation="fullSensor" />'
    if anchor not in m:
        raise SystemExit("Manifest activity insertion point missing")
    m = m.replace(anchor, anchor + "\n        " + entry, 1)
    manifest.write_text(m, encoding="utf-8")

s = main.read_text(encoding="utf-8")
menu_anchor = '        menuButton("QR Kod ile Ekle", "Cihaz üzerindeki QR kodu tara") { startQrCameraScan() }'
menu_entry = menu_anchor + '\n        menuButton("RTSP bağlantı testi", "IP kameranın RTSP yanıtını ve codec bilgisini ölç") { startActivity(android.content.Intent(this, RtspDiagnosticsActivity::class.java)) }'
if "menuButton(\"RTSP bağlantı testi\"" not in s:
    if menu_anchor not in s:
        raise SystemExit("Add-menu insertion point missing; no MainActivity changes made")
    s = s.replace(menu_anchor, menu_entry, 1)
    main.write_text(s, encoding="utf-8")

print("Added isolated generic RTSP diagnostics screen. Existing QR/P2P/XMEye connection methods were not modified.")
