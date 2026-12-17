#!/usr/bin/env python3
from pathlib import Path

ROOT = Path("source/bulutkamera-work")
MAIN = ROOT / "app/src/main/java/com/bulut/kamera/MainActivity.kt"
s = MAIN.read_text(encoding="utf-8")
MARKER = "OTA_PERMISSION_FLOW_FIX_V1"
if MARKER in s:
    raise SystemExit("OTA permission flow fix already applied")

def rep(old, new, count=1):
    global s
    if old not in s:
        raise SystemExit("OTA permission patch anchor missing: " + old[:180])
    s = s.replace(old, new, count)

# Add the state needed to resume the downloaded APK install after returning from Settings.
rep("    private lateinit var updateBtn: Button",
    """    private lateinit var updateBtn: Button
    private var pendingUpdateApk: File? = null
    private var updatePermissionRequestPending = false""")

# Settings can be missing/broken on some OEM builds; provide the app-details fallback.
rep('''                        statusView.text = "Güncelleme için bir defa uygulama yükleme izni vermen gerekiyor."
                        startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName")))''',
'''                        pendingUpdateApk = apkFile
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
                        }''')

# The original code never resumed the install after the user granted the special access.
on_resume = '''    override fun onResume() {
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
                setUpdateStatus("Yükleme izni verilmedi. Güncellemek için Bulut Kamera'nın uygulama yükleme iznini etkinleştir.")
            }
        }
    }

'''
if "override fun onResume()" in s:
    raise SystemExit("Unexpected existing onResume; inspect before applying OTA permission patch")
rep("    override fun onCreate(savedInstanceState: Bundle?) {", on_resume + "    override fun onCreate(savedInstanceState: Bundle?) {")

# PackageInstaller sends STATUS_PENDING_USER_ACTION through the mutable PendingIntent.
# Forward its confirmation Intent to Android instead of silently leaving the user stuck.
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
                resultIntent.getParcelableExtra(Intent.EXTRA_INTENT) as? Intent
            }
            if (confirmationIntent != null) {
                confirmationIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                startActivity(confirmationIntent)
                setUpdateStatus("Android kurulum onayı açıldı. Güncelle düğmesine dokun.")
            } else {
                setUpdateStatus("Android kurulum onayı alınamadı. Güncellemeyi yeniden başlat.")
            }
        } else if (status == android.content.pm.PackageInstaller.STATUS_SUCCESS) {
            setUpdateStatus("Güncelleme başarıyla yüklendi.")
        } else if (status != Int.MIN_VALUE) {
            val message = resultIntent.getStringExtra(android.content.pm.PackageInstaller.EXTRA_STATUS_MESSAGE)
            setUpdateStatus("Android güncellemeyi yükleyemedi: ${message ?: "Bilinmeyen kurulum hatası"}")
        }
    }

'''
rep("    override fun onCreate(savedInstanceState: Bundle?) {", handler + "    override fun onCreate(savedInstanceState: Bundle?) {")
rep("        super.onCreate(savedInstanceState)",
    "        super.onCreate(savedInstanceState)\n        handlePackageInstallerResult(intent)", 1)

# Handle installer results when Android reuses an existing MainActivity instance.
rep("    override fun onResume() {",
'''    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handlePackageInstallerResult(intent)
    }

    override fun onResume() {''')

s += "\n// " + MARKER + "\n"
MAIN.write_text(s, encoding="utf-8")
print("Fixed unknown-app permission fallback, resume-after-grant, and PackageInstaller confirmation handoff.")
