from pathlib import Path

ROOT = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
main = ROOT / "MainActivity.kt"
s = main.read_text(encoding="utf-8")

parser = r'''package com.bulut.kamera

import android.net.Uri

sealed class QrCamera {
    data class Did(val did: String) : QrCamera()
    data class DahuaSerial(val serial: String) : QrCamera()
    data class Rtsp(val host: String, val port: Int, val user: String, val pass: String, val path: String) : QrCamera()
    data class Unknown(val raw: String) : QrCamera()
}

object QrCameraParser {
    private val didPattern = Regex("^[A-Z]{3,8}-\\d{5,8}-[A-Z]{5,7}$")
    private val dahuaPattern = Regex("^[0-9A-Z]{15}$")

    fun parse(rawInput: String): QrCamera {
        var value = rawInput.trim().replace('：', ':')
        Regex("^(?:DID|UID|SN|SERIAL)\\s*[:=]\\s*(.+)$", RegexOption.IGNORE_CASE)
            .find(value)?.let { value = it.groupValues[1].trim() }

        if (value.startsWith("rtsp://", ignoreCase = true)) {
            val uri = runCatching { Uri.parse(value) }.getOrNull() ?: return QrCamera.Unknown(rawInput)
            val host = uri.host ?: return QrCamera.Unknown(rawInput)
            val credentials = (uri.userInfo ?: "").split(":", limit = 2)
            val user = credentials.getOrNull(0).orEmpty()
            val pass = credentials.getOrNull(1).orEmpty()
            val path = uri.encodedPath.orEmpty().trimStart('/') + (uri.encodedQuery?.let { "?$it" } ?: "")
            val port = if (uri.port in 1..65535) uri.port else 554
            return QrCamera.Rtsp(host, port, user, pass, path)
        }

        val upper = value.uppercase()
        return when {
            didPattern.matches(upper) -> QrCamera.Did(upper)
            dahuaPattern.matches(upper) -> QrCamera.DahuaSerial(upper)
            else -> QrCamera.Unknown(rawInput)
        }
    }
}
'''
(ROOT / "QrCameraParser.kt").write_text(parser, encoding="utf-8")

callback_old = '''            val serial = extractCameraSerialFromQr(contents)
            if (serial != null) showAddCameraP2pScreen(serial)
            else android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                .setMessage("Geçersiz QR kod, tekrar deneyin.")
                .setPositiveButton("Tekrar tara") { _, _ -> startQrCameraScan() }
                .setNegativeButton("Vazgeç", null).show()'''
if callback_old not in s:
    raise SystemExit("QR result callback anchor not found")
s = s.replace(callback_old, "            handleQrCameraCode(contents)", 1)

handler = r'''
    private fun handleQrCameraCode(raw: String) {
        when (val parsed = QrCameraParser.parse(raw)) {
            is QrCamera.DahuaSerial -> showAddCameraP2pScreen(
                initialSerial = parsed.serial, initialName = parsed.serial,
                initialUser = "admin", autoConnect = true
            )
            is QrCamera.Rtsp -> addRtspCameraFromQr(parsed)
            is QrCamera.Did -> {
                android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                    .setTitle("Bu P2P türü desteklenmiyor")
                    .setMessage("Okunan DID kimliği: ${parsed.did}\n\nBu QR, mevcut Dahua/Imou P2P bağlantısından farklı bir platforma ait.")
                    .setPositiveButton("DID'yi kopyala") { _, _ ->
                        val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                        clipboard.setPrimaryClip(android.content.ClipData.newPlainText("DID", parsed.did))
                        android.widget.Toast.makeText(this, "DID kopyalandı", android.widget.Toast.LENGTH_SHORT).show()
                    }
                    .setNegativeButton("Kapat", null).show()
            }
            is QrCamera.Unknown -> {
                val legacySerial = extractCameraSerialFromQr(raw)?.takeIf { it.matches(Regex("^[0-9A-Z]{15}$")) }
                if (legacySerial != null) {
                    showAddCameraP2pScreen(
                        initialSerial = legacySerial, initialName = legacySerial,
                        initialUser = "admin", autoConnect = true
                    )
                } else {
                    android.widget.Toast.makeText(this, "QR kod tanınmadı veya desteklenmiyor.", android.widget.Toast.LENGTH_LONG).show()
                }
            }
        }
    }

    private fun addRtspCameraFromQr(camera: QrCamera.Rtsp) {
        val user = camera.user.ifBlank { "admin" }
        val duplicate = cameraRepository.all().firstOrNull {
            !it.isP2p && it.host.equals(camera.host, true) && it.rtspPort == camera.port &&
                it.username.equals(user, true) && it.rtspPath == camera.path
        }
        if (duplicate != null) {
            renderSavedCameras()
            statusView.text = "${duplicate.name}: bu kamera zaten kayıtlı."
            android.widget.Toast.makeText(this, "Bu kamera zaten ekli.", android.widget.Toast.LENGTH_SHORT).show()
            return
        }

        fun save(passwordValue: String) {
            val profile = runCatching {
                CameraProfile(
                    id = java.util.UUID.randomUUID().toString(), name = camera.host,
                    brand = "Genel RTSP", host = camera.host, rtspPort = camera.port,
                    username = user, rtspPath = camera.path, useSubStream = false
                )
            }.getOrElse {
                statusView.text = "QR kamera bilgileri geçersiz: ${it.message}"
                return
            }
            runCatching { cameraRepository.upsert(profile, passwordValue) }
                .onSuccess {
                    renderSavedCameras()
                    statusView.text = "${camera.host}: QR kodundan RTSP kamera eklendi."
                    android.widget.Toast.makeText(this, "Kamera eklendi.", android.widget.Toast.LENGTH_SHORT).show()
                }
                .onFailure {
                    statusView.text = "Kamera kaydedilemedi: ${it.message ?: it.javaClass.simpleName}"
                }
        }

        if (camera.pass.isNotBlank()) {
            save(camera.pass)
        } else {
            val password = EditText(this).apply {
                hint = "Kamera şifresi"
                inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
            }
            android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                .setTitle("Kamera şifresi")
                .setMessage("${camera.host} adresindeki kamera için şifre gerekli.")
                .setView(password)
                .setPositiveButton("Ekle") { _, _ -> save(password.text.toString()) }
                .setNegativeButton("İptal", null).show()
        }
    }
'''
anchor = "    private fun startQrCameraScan() {"
if anchor not in s:
    raise SystemExit("QR scanner method anchor not found")
s = s.replace(anchor, handler + "\n" + anchor, 1)

old_sig = '    private fun showAddCameraP2pScreen(initialSerial:String = "") {'
new_sig = '''    private fun showAddCameraP2pScreen(
        initialSerial: String = "", initialName: String = "",
        initialUser: String = "admin", initialPassword: String = "",
        autoConnect: Boolean = false
    ) {'''
if old_sig not in s:
    raise SystemExit("P2P add screen signature not found")
s = s.replace(old_sig, new_sig, 1)

# Update only the P2P form; keep the existing IP camera form unchanged.
p2p_start = s.index(new_sig)
p2p_end = s.index("    private fun saveCameraProfile()", p2p_start)
p2p = s[p2p_start:p2p_end]
replacements = [
    ('val user=EditText(this).apply { hint="Kullanıcı adı"; setText("admin") }',
     'val user=EditText(this).apply { hint="Kullanıcı adı"; setText(initialUser.ifBlank { "admin" }) }'),
    ('val pass=EditText(this).apply { hint="Şifre"; inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }',
     'val pass=EditText(this).apply { hint="Şifre"; setText(initialPassword); inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }')
]
for old, new in replacements:
    if old not in p2p:
        raise SystemExit("P2P form field anchor not found: " + old[:45])
    p2p = p2p.replace(old, new, 1)
s = s[:p2p_start] + p2p + s[p2p_end:]

layout_anchor = '''        d.window?.setLayout(resources.displayMetrics.widthPixels - (32*resources.displayMetrics.density).toInt(), -2)
        add.setOnClickListener {'''
layout_new = '''        d.window?.setLayout(resources.displayMetrics.widthPixels - (32*resources.displayMetrics.density).toInt(), -2)
        if (autoConnect) {
            val duplicate = cameraRepository.all().firstOrNull { it.isP2p && it.serialNumber.equals(initialSerial, true) }
            if (duplicate != null) {
                d.dismiss()
                renderSavedCameras()
                statusView.text = "${duplicate.name}: bu kamera zaten kayıtlı."
                android.widget.Toast.makeText(this, "Bu kamera zaten ekli.", android.widget.Toast.LENGTH_SHORT).show()
                return
            }
            name.visibility = View.GONE
            sn.visibility = View.GONE
            user.visibility = View.GONE
            relay.visibility = View.GONE
            if (initialPassword.isBlank()) {
                info.text = "QR kodu okundu. Yalnızca kamera şifresini girin."
                pass.requestFocus()
            } else {
                pass.visibility = View.GONE
                info.text = "QR kodu okundu. P2P bağlantısı doğrulanıyor..."
            }
        }
        add.setOnClickListener {'''
if layout_anchor not in s:
    raise SystemExit("P2P add layout anchor not found")
s = s.replace(layout_anchor, layout_new, 1)

end_anchor = '''        }
    }

    private fun saveCameraProfile() {'''
end_new = '''        }
        if (autoConnect && initialPassword.isNotBlank()) add.performClick()
    }

    private fun saveCameraProfile() {'''
if end_anchor not in s:
    raise SystemExit("P2P add screen ending anchor not found")
s = s.replace(end_anchor, end_new, 1)

main.write_text(s, encoding="utf-8")
print("Added automatic QR parsing, RTSP save, and prefilled Dahua P2P auto-connect.")
