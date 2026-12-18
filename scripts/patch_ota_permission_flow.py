#!/usr/bin/env python3
from pathlib import Path

main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = main.read_text(encoding="utf-8")
MARKER = "OTA_PERMISSION_FLOW_FIX_V3"
if MARKER in s:
    raise SystemExit("OTA permission flow fix already applied")

field = "    private lateinit var updateBtn: Button"
if field not in s:
    raise SystemExit("OTA update button field anchor missing")
if "private var pendingUpdateApk: File?" not in s:
    s = s.replace(field, field + """
    private var pendingUpdateApk: File? = null
    private var updatePermissionRequestPending = false""", 1)

old = '''                        setUpdateStatus("Güncelleme için bir defa uygulama yükleme izni vermen gerekiyor.")
                        startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName")))'''
new = '''                        pendingUpdateApk = apkFile
                        updatePermissionRequestPending = true
                        setUpdateStatus("Bulut Kamera için uygulama yükleme izni açılıyor...")
                        try {
                            startActivity(Intent(
                                Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                                Uri.parse("package:$packageName")
                            ))
                        } catch (firstError: android.content.ActivityNotFoundException) {
                            try {
                                setUpdateStatus("Özel izin ekranı açılamadı. Uygulama bilgileri açılıyor; buradan bilinmeyen uygulama yükleme iznini etkinleştir.")
                                startActivity(Intent(
                                    Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                                    Uri.parse("package:$packageName")
                                ))
                            } catch (secondError: Exception) {
                                updatePermissionRequestPending = false
                                setUpdateStatus("Android izin ayarları açılamadı: ${secondError.message ?: secondError.javaClass.simpleName}")
                            }
                        }'''
if old not in s:
    raise SystemExit("OTA permission branch anchor missing (expected setUpdateStatus form)")
s = s.replace(old, new, 1)

if "private fun handlePackageInstallerResult(" not in s:
    handler = '''    private fun handlePackageInstallerResult(resultIntent: Intent?) {
        if (resultIntent == null) return
        val status = resultIntent.getIntExtra(
            android.content.pm.PackageInstaller.EXTRA_STATUS,
            Int.MIN_VALUE
        )
        if (status == android.content.pm.PackageInstaller.STATUS_PENDING_USER_ACTION) {
            val confirmationIntent: Intent? = if (Build.VERSION.SDK_INT >= 33) {
                resultIntent.getParcelableExtra(Intent.EXTRA_INTENT, Intent::class.java)
            } else {
                @Suppress("DEPRECATION")
                (resultIntent.getParcelableExtra(Intent.EXTRA_INTENT) as? Intent)
            }
            if (confirmationIntent != null) {
                confirmationIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                startActivity(confirmationIntent)
                setUpdateStatus("Android kurulum onayı açıldı. Güncelle düğmesine dokun.")
            } else {
                setUpdateStatus("Android kurulum onayı alınamadı. Güncellemeyi yeniden başlat.")
            }
        } else if (status == android.content.pm.PackageInstaller.STATUS_SUCCESS) {
            setUpdateStatus("Güncelleme başarıyla yüklendi. Bulut Kamera yeniden başlatılıyor...")
            window.decorView.post {
                val relaunch = Intent(this, MainActivity::class.java).apply {
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
                }
                startActivity(relaunch)
                finish()
            }
        } else if (status != Int.MIN_VALUE) {
            val message = resultIntent.getStringExtra(android.content.pm.PackageInstaller.EXTRA_STATUS_MESSAGE)
            setUpdateStatus("Android güncellemeyi yükleyemedi: ${message ?: "Bilinmeyen kurulum hatası"}")
        }
    }

'''
    anchor = "    override fun onCreate(savedInstanceState: Bundle?) {"
    if anchor not in s: raise SystemExit("MainActivity onCreate anchor missing")
    s = s.replace(anchor, handler + anchor, 1)

if "override fun onResume()" not in s:
    resume = '''    override fun onResume() {
        super.onResume()
        if (updatePermissionRequestPending) {
            updatePermissionRequestPending = false
            val apk = pendingUpdateApk
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O || packageManager.canRequestPackageInstalls()) {
                if (apk != null && apk.isFile) {
                    pendingUpdateApk = null
                    setUpdateStatus("Yükleme izni verildi. Güncelleme kurulumu başlatılıyor...")
                    installDownloadedUpdate(apk)
                } else {
                    setUpdateStatus("İndirilen güncelleme dosyası bulunamadı. Yeniden güncelleme kontrolü yap.")
                }
            } else {
                setUpdateStatus("Yükleme izni verilmedi. Bulut Kamera'nın uygulama yükleme iznini etkinleştir.")
            }
        }
    }

'''
    anchor = "    override fun onCreate(savedInstanceState: Bundle?) {"
    s = s.replace(anchor, resume + anchor, 1)

if "override fun onNewIntent(intent: Intent)" not in s:
    new_intent = '''    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handlePackageInstallerResult(intent)
    }

'''
    anchor = "    override fun onResume() {"
    s = s.replace(anchor, new_intent + anchor, 1)

callback_old = "val callback = Intent(this, MainActivity::class.java)"
callback_new = "val callback = Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)"
if callback_old in s:
    s = s.replace(callback_old, callback_new, 1)

content_anchor = "        setContentView(screen)"
if "handlePackageInstallerResult(intent)" not in s[s.index(content_anchor):s.index(content_anchor)+300]:
    s = s.replace(content_anchor, content_anchor + "\n        handlePackageInstallerResult(intent)", 1)

s += "\n// " + MARKER + "\n"
main.write_text(s, encoding="utf-8")
print("Fixed app-specific install permission fallback, resume-after-grant, and PackageInstaller confirmation handling.")
