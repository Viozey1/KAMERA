from pathlib import Path

root = Path("source/bulutkamera-work")
main = root / "app/src/main/java/com/bulut/kamera/MainActivity.kt"
manifest = root / "app/src/main/AndroidManifest.xml"

s = main.read_text(encoding="utf-8")
imports = [
    "import android.app.PendingIntent",
    "import android.content.Intent",
    "import android.os.Build",
    "import android.provider.Settings",
    "import android.net.Uri",
    "import java.io.File",
    "import java.io.FileInputStream",
    "import java.io.FileOutputStream",
    "import java.net.HttpURLConnection",
    "import java.net.URL",
    "import org.json.JSONObject",
]
package_line = s.splitlines()[0]
missing_imports = [imp for imp in imports if imp not in s]
if missing_imports:
    s = s.replace(package_line, package_line + "\n\n" + "\n".join(missing_imports), 1)

if "private lateinit var updateBtn: Button" not in s:
    s = s.replace("    private lateinit var connectBtn: Button", "    private lateinit var updateBtn: Button\n    private lateinit var connectBtn: Button", 1)

if 'updateBtn = Button(this).apply { text = "Güncellemeleri kontrol et"; setOnClickListener { checkForAppUpdate() } }' not in s:
    s = s.replace(
        '        connectBtn = Button(this).apply { text = "Baglan" }',
        '        updateBtn = Button(this).apply { text = "Güncellemeleri kontrol et"; setOnClickListener { checkForAppUpdate() } }\n        connectBtn = Button(this).apply { text = "Baglan" }',
        1
    )

s = s.replace(
    'listOf(modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner, hostInput, portInput, rtspPathInput, channelInput,',
    'listOf(updateBtn, modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner, hostInput, portInput, rtspPathInput, channelInput,',
    1
)

methods = r"""
    private fun checkForAppUpdate() {
        updateBtn.isEnabled = false
        statusView.text = "Güncelleme kontrol ediliyor..."
        Thread {
            try {
                val connection = (URL("https://api.github.com/repos/Viozey1/KAMERA/releases/latest").openConnection() as HttpURLConnection).apply {
                    connectTimeout = 10000
                    readTimeout = 15000
                    setRequestProperty("Accept", "application/vnd.github+json")
                    setRequestProperty("User-Agent", "BulutKamera-Android")
                }
                val release = try {
                    JSONObject(connection.inputStream.bufferedReader().use { it.readText() })
                } finally { connection.disconnect() }
                val tag = release.optString("tag_name")
                val latestBuild = tag.substringAfterLast("-").toIntOrNull() ?: 0
                val currentBuild = packageManager.getPackageInfo(packageName, 0).versionCode
                if (latestBuild <= currentBuild) {
                    runOnUiThread {
                        updateBtn.isEnabled = true
                        statusView.text = "Uygulama güncel. (Derleme $currentBuild)"
                    }
                    return@Thread
                }
                val assets = release.optJSONArray("assets") ?: throw IllegalStateException("Güncelleme dosyası bulunamadı")
                var downloadUrl: String? = null
                for (i in 0 until assets.length()) {
                    val asset = assets.getJSONObject(i)
                    val assetName = asset.optString("name")
                    if (assetName == "app-debug.apk" || assetName == "bulut-kamera.apk" ||
                        (assetName.startsWith("Bulut-Kamera-1.5.BK-") && assetName.endsWith(".apk"))) {
                        downloadUrl = asset.optString("browser_download_url")
                        break
                    }
                }
                val apkUrl = downloadUrl ?: throw IllegalStateException("Yeni APK yayınında dosya bulunamadı")
                val apkFile = File(cacheDir, "bulut-kamera-update.apk")
                (URL(apkUrl).openConnection() as HttpURLConnection).run {
                    connectTimeout = 15000
                    readTimeout = 60000
                    inputStream.use { input -> FileOutputStream(apkFile).use { output -> input.copyTo(output) } }
                    disconnect()
                }
                runOnUiThread {
                    updateBtn.isEnabled = true
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !packageManager.canRequestPackageInstalls()) {
                        statusView.text = "Güncelleme için bir defa uygulama yükleme izni vermen gerekiyor."
                        startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName")))
                    } else {
                        installDownloadedUpdate(apkFile)
                    }
                }
            } catch (e: Exception) {
                runOnUiThread {
                    updateBtn.isEnabled = true
                    statusView.text = "Güncelleme kontrolü başarısız: ${e.message ?: e.javaClass.simpleName}"
                }
            }
        }.start()
    }

    private fun installDownloadedUpdate(apkFile: File) {
        try {
            val installer = packageManager.packageInstaller
            val params = android.content.pm.PackageInstaller.SessionParams(
                android.content.pm.PackageInstaller.SessionParams.MODE_FULL_INSTALL
            )
            val sessionId = installer.createSession(params)
            installer.openSession(sessionId).use { session ->
                FileInputStream(apkFile).use { input ->
                    session.openWrite("base.apk", 0, apkFile.length()).use { output ->
                        input.copyTo(output)
                        session.fsync(output)
                    }
                }
                val callback = Intent(this, MainActivity::class.java)
                val flags = PendingIntent.FLAG_UPDATE_CURRENT or
                    (if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) PendingIntent.FLAG_MUTABLE else 0)
                val pending = PendingIntent.getActivity(this, 741, callback, flags)
                session.commit(pending.intentSender)
            }
            statusView.text = "Android güncelleme onayı açılıyor. Ekrandaki Güncelle düğmesine dokun."
        } catch (e: Exception) {
            statusView.text = "Güncelleme kurulamadı: ${e.message ?: e.javaClass.simpleName}"
        }
    }

"""
if "private fun checkForAppUpdate()" not in s:
    anchor = "    override fun onCreate(savedInstanceState: Bundle?) {"
    if anchor not in s:
        raise SystemExit("MainActivity onCreate insertion point not found")
    s = s.replace(anchor, methods + anchor, 1)

main.write_text(s, encoding="utf-8")

m = manifest.read_text(encoding="utf-8")
if "android.permission.REQUEST_INSTALL_PACKAGES" not in m:
    m = m.replace('    <uses-permission android:name="android.permission.INTERNET" />',
                  '    <uses-permission android:name="android.permission.INTERNET" />\n    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />', 1)
manifest.write_text(m, encoding="utf-8")
print("Added in-app GitHub Release update checker and Android package installer flow.")
