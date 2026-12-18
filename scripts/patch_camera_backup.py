from pathlib import Path

root = Path("source/bulutkamera-work/app/src/main")
pkg = root / "java/com/bulut/kamera"
main = pkg / "MainActivity.kt"
manifest = root / "AndroidManifest.xml"

s = main.read_text()
anchor = "        settingsPanel.addView(updateSetting)\n"
if "CameraBackupActivity::class.java" not in s:
    if s.count(anchor) != 1:
        raise SystemExit("Settings insertion anchor mismatch")
    s = s.replace(anchor, anchor + """        val backupSetting = TextView(this).apply {
            text = "⇄   Kamera yedeği oluştur / geri yükle"
            textSize = 16f
            setTextColor(Color.WHITE)
            setPadding((16*density).toInt(), (17*density).toInt(), (16*density).toInt(), (17*density).toInt())
            background = GradientDrawable().apply {
                setColor(Color.argb(38,255,255,255)); cornerRadius=18f*density
                setStroke((1*density).toInt(), Color.argb(90,255,255,255))
            }
            setOnClickListener { startActivity(Intent(this@MainActivity, CameraBackupActivity::class.java)) }
        }
        settingsPanel.addView(backupSetting)
""", 1)
    main.write_text(s)

decl = '        <activity android:name=".CameraBackupActivity" android:exported="false" />\n'
m = manifest.read_text()
if ".CameraBackupActivity" not in m:
    a = '        <activity android:name=".RtspDiagnosticsActivity" android:exported="false" />\n'
    if m.count(a) != 1:
        raise SystemExit("Manifest insertion anchor mismatch")
    manifest.write_text(m.replace(a, decl + a, 1))

activity = pkg / "CameraBackupActivity.kt"
code = r'''package com.bulut.kamera

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.util.Base64
import android.view.Gravity
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.PBEKeySpec
import javax.crypto.spec.SecretKeySpec

/** Portable, passphrase-encrypted backup of camera profiles and credentials. */
class CameraBackupActivity : Activity() {
    private val repository by lazy { CameraRepository(this) }
    private var pendingPassphrase: CharArray? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val d = resources.displayMetrics.density
        fun dp(n: Int) = (n * d).toInt()
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(dp(22), dp(28), dp(22), dp(24))
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(10,57,130), Color.rgb(18,101,197), Color.rgb(48,145,218)))
        }
        root.addView(TextView(this).apply {
            text = "Kamera yedeği"; textSize = 24f; setTextColor(Color.WHITE)
            setTypeface(null, android.graphics.Typeface.BOLD)
        })
        root.addView(TextView(this).apply {
            text = "Kamera profillerini ve parolalarını şifreli tek bir dosyada taşı. Yedek yalnızca belirlediğin parola ile açılır."
            textSize = 14f; setTextColor(Color.rgb(220,239,255)); setPadding(0, dp(12), 0, dp(24))
        })
        fun addAction(label: String, action: () -> Unit) {
            root.addView(Button(this).apply {
                text = label; isAllCaps = false; setTextColor(Color.WHITE)
                background = GradientDrawable().apply {
                    setColor(Color.argb(42,255,255,255)); cornerRadius = dp(16).toFloat()
                    setStroke(dp(1), Color.argb(110,255,255,255))
                }
                setOnClickListener { action() }
            }, LinearLayout.LayoutParams(-1, dp(54)).apply { bottomMargin = dp(12) })
        }
        addAction("Yedek dosyası oluştur") { exportBackup() }
        addAction("Yedekten geri yükle") { importBackup() }
        root.addView(TextView(this).apply {
            text = "AES-GCM şifreleme kullanılır. Yedek parolasını unutursan dosya açılamaz."
            textSize = 12f; setTextColor(Color.rgb(220,239,255)); setPadding(0, dp(14), 0, 0)
        })
        setContentView(root)
    }

    private fun exportBackup() {
        if (repository.all().isEmpty()) { toast("Yedeklenecek kamera yok."); return }
        askPassword("Yedek parolası belirle", true) { pass ->
            pendingPassphrase = pass
            val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE); type = "application/json"
                putExtra(Intent.EXTRA_TITLE, "Bulut-Kamera-Yedek.json")
            }
            startActivityForResult(intent, EXPORT)
        }
    }

    private fun importBackup() {
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE); type = "application/json"
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        startActivityForResult(intent, IMPORT)
    }

    @Deprecated("Compatibility with current app setup")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode != RESULT_OK) {
            pendingPassphrase?.fill('\u0000'); pendingPassphrase = null; return
        }
        val uri = data?.data ?: return
        if (requestCode == EXPORT) {
            val pass = pendingPassphrase ?: return
            pendingPassphrase = null
            try {
                val bytes = makeBackup(pass)
                contentResolver.openOutputStream(uri)?.use { it.write(bytes) }
                    ?: throw IllegalStateException("Dosya yazılamadı")
                toast(repository.all().size.toString() + " kamera şifreli olarak yedeklendi.")
            } catch (e: Exception) {
                toast("Yedek oluşturulamadı: " + (e.message ?: "hata"))
            } finally { pass.fill('\u0000') }
        } else if (requestCode == IMPORT) {
            val bytes = try {
                contentResolver.openInputStream(uri)?.use { it.readBytes() }
                    ?: throw IllegalStateException("Dosya okunamadı")
            } catch (e: Exception) { toast("Dosya okunamadı"); return }
            askPassword("Yedek parolasını gir", false) { pass ->
                try { toast(restore(bytes, pass).toString() + " kamera geri yüklendi.") }
                catch (_: Exception) { toast("Yedek açılamadı: parola yanlış veya dosya bozuk.") }
                finally { pass.fill('\u0000') }
            }
        }
    }

    private fun askPassword(title: String, enforceLength: Boolean, done: (CharArray) -> Unit) {
        val input = EditText(this).apply {
            hint = if (enforceLength) "En az 8 karakter" else "Yedek parolası"
            inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
        }
        val dialog = AlertDialog.Builder(this, R.style.BulutDialog).setTitle(title).setView(input)
            .setNegativeButton("Vazgeç", null).setPositiveButton("Devam", null).create()
        dialog.setOnShowListener {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
                val value = input.text.toString()
                if (value.isEmpty() || (enforceLength && value.length < 8)) {
                    input.error = if (enforceLength) "En az 8 karakter gerekli" else "Parola gerekli"
                    return@setOnClickListener
                }
                dialog.dismiss(); done(value.toCharArray()); input.text.clear()
            }
        }
        dialog.show()
    }

    private fun makeBackup(pass: CharArray): ByteArray {
        val cameras = JSONArray()
        repository.all().forEach { p ->
            cameras.put(JSONObject()
                .put("id",p.id).put("name",p.name).put("brand",p.brand).put("host",p.host)
                .put("rtspPort",p.rtspPort).put("username",p.username).put("rtspPath",p.rtspPath)
                .put("channel",p.channel).put("useSubStream",p.useSubStream).put("isFavorite",p.isFavorite)
                .put("isP2p",p.isP2p).put("serialNumber",p.serialNumber).put("relay",p.relay)
                .put("p2pType",p.p2pType).put("p2pMode",p.p2pMode).put("p2pApp",p.p2pApp)
                .put("channelsJson",p.channelsJson).put("httpPort",p.httpPort)
                .put("deviceUserId",p.deviceUserId).put("deviceType",p.deviceType)
                .put("password",repository.readPassword(p.id)))
        }
        val plain = JSONObject().put("format","bulut-kamera-backup").put("version",1)
            .put("cameras",cameras).toString().toByteArray(Charsets.UTF_8)
        val salt = ByteArray(16).also { SecureRandom().nextBytes(it) }
        val iv = ByteArray(12).also { SecureRandom().nextBytes(it) }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, derive(pass,salt), GCMParameterSpec(128,iv))
        val encrypted = cipher.doFinal(plain); plain.fill(0)
        return JSONObject().put("format","bulut-kamera-encrypted-backup").put("version",1)
            .put("kdf","PBKDF2WithHmacSHA256").put("iterations",ITERATIONS)
            .put("salt",Base64.encodeToString(salt,Base64.NO_WRAP))
            .put("iv",Base64.encodeToString(iv,Base64.NO_WRAP))
            .put("data",Base64.encodeToString(encrypted,Base64.NO_WRAP))
            .toString(2).toByteArray(Charsets.UTF_8)
    }

    private fun restore(bytes: ByteArray, pass: CharArray): Int {
        val envelope = JSONObject(String(bytes,Charsets.UTF_8))
        require(envelope.getString("format") == "bulut-kamera-encrypted-backup")
        require(envelope.getInt("version") == 1 && envelope.getString("kdf") == "PBKDF2WithHmacSHA256")
        val rounds = envelope.getInt("iterations"); require(rounds in 100000..500000)
        val salt = Base64.decode(envelope.getString("salt"),Base64.NO_WRAP)
        val iv = Base64.decode(envelope.getString("iv"),Base64.NO_WRAP)
        require(salt.size == 16 && iv.size == 12)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE,derive(pass,salt,rounds),GCMParameterSpec(128,iv))
        val plain = cipher.doFinal(Base64.decode(envelope.getString("data"),Base64.NO_WRAP))
        val payload = JSONObject(String(plain,Charsets.UTF_8)); plain.fill(0)
        require(payload.getString("format") == "bulut-kamera-backup" && payload.getInt("version") == 1)
        val list = payload.getJSONArray("cameras"); var count = 0
        for (i in 0 until list.length()) {
            val x = list.getJSONObject(i)
            val p = CameraProfile(
                id=x.getString("id"), name=x.getString("name"), brand=x.optString("brand","Genel RTSP"),
                host=x.getString("host"), rtspPort=x.optInt("rtspPort",554), username=x.optString("username","admin"),
                rtspPath=x.optString("rtspPath",""), channel=x.optInt("channel",1),
                useSubStream=x.optBoolean("useSubStream",true), isFavorite=x.optBoolean("isFavorite",false),
                isP2p=x.optBoolean("isP2p",false), serialNumber=x.optString("serialNumber",""),
                relay=x.optBoolean("relay",false), p2pType=x.optInt("p2pType",1), p2pMode=x.optInt("p2pMode",0),
                p2pApp=x.optString("p2pApp",""), channelsJson=x.optString("channelsJson",""),
                httpPort=x.optInt("httpPort",80), deviceUserId=x.optString("deviceUserId",""),
                deviceType=x.optInt("deviceType",0))
            repository.upsert(p,x.optString("password","")); count++
        }
        return count
    }

    private fun derive(pass: CharArray, salt: ByteArray, rounds: Int = ITERATIONS): SecretKeySpec {
        val spec = PBEKeySpec(pass,salt,rounds,256)
        return try {
            SecretKeySpec(SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).encoded,"AES")
        } finally { spec.clearPassword() }
    }

    private fun toast(message: String) = Toast.makeText(this,message,Toast.LENGTH_LONG).show()

    companion object {
        private const val EXPORT = 7401
        private const val IMPORT = 7402
        private const val ITERATIONS = 210000
    }
}
'''
if activity.exists() and activity.read_text() != code:
    raise SystemExit("CameraBackupActivity exists with different contents")
activity.write_text(code)
print("Encrypted camera backup feature patch applied.")
