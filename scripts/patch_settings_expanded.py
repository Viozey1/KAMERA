from pathlib import Path

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = p.read_text(encoding="utf-8")

# Use the locked Bulut Kamera artwork in the in-app opening splash, not the Android placeholder foreground.
s = s.replace("R.drawable.ic_launcher_foreground", "R.drawable.ic_launcher")

# Android system splash must use the same full launcher icon as the app.
splash = Path("source/bulutkamera-work/app/src/main/res/values-v31/bulut_splash.xml")
if splash.exists():
    x = splash.read_text(encoding="utf-8")
    x = x.replace("@drawable/ic_launcher_foreground", "@drawable/bulut_splash_logo")
    x = x.replace("@drawable/ic_launcher", "@drawable/bulut_splash_logo")
    splash.write_text(x, encoding="utf-8")

# Imports used by the real Settings actions and JSON backup/restore.
for anchor, addition in [
    ("import org.json.JSONObject", "import org.json.JSONObject\nimport org.json.JSONArray"),
    ("import androidx.appcompat.app.AppCompatActivity", "import androidx.appcompat.app.AppCompatActivity\nimport androidx.appcompat.app.AppCompatDelegate\nimport androidx.core.os.LocaleListCompat")
]:
    if addition.splitlines()[-1] not in s:
        if anchor not in s:
            raise SystemExit("Settings import anchor missing: " + anchor)
        s = s.replace(anchor, addition, 1)

# Request codes and settings helper methods.
if "BULUT_SETTINGS_BACKUP_V1" not in s:
    anchor = "    private fun setUpdateStatus(message: String) {"
    methods = r'''
    private val SETTINGS_EXPORT_REQUEST = 7411
    private val SETTINGS_IMPORT_REQUEST = 7412

    private fun settingsAction(parent: LinearLayout, title: String, subtitle: String, action: () -> Unit) {
        val density = resources.displayMetrics.density
        val item = Button(this).apply {
            isAllCaps = false
            gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
            textAlignment = View.TEXT_ALIGNMENT_VIEW_START
            setPadding((16*density).toInt(), (14*density).toInt(), (16*density).toInt(), (14*density).toInt())
            text = android.text.SpannableString("$title\n$subtitle").apply {
                setSpan(android.text.style.StyleSpan(android.graphics.Typeface.BOLD), 0, title.length,
                    android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                setSpan(android.text.style.RelativeSizeSpan(0.75f), title.length + 1, length,
                    android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                setSpan(android.text.style.ForegroundColorSpan(Color.rgb(215,237,255)), title.length + 1, length,
                    android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            }
            setOnClickListener { action() }
        }
        BulutTheme.styleButton(item)
        val lp = LinearLayout.LayoutParams(-1,-2)
        lp.bottomMargin = (9*density).toInt()
        parent.addView(item, lp)
    }

    private fun openAppearanceSettings() {
        val options = arrayOf("Sistem varsayılanı", "Açık", "Koyu")
        val current = getSharedPreferences("bulut_settings",0).getString("appearance","system")
        val checked = when(current) { "light" -> 1; "dark" -> 2; else -> 0 }
        android.app.AlertDialog.Builder(this, R.style.BulutDialog)
            .setTitle("Görünüm modu")
            .setSingleChoiceItems(options, checked) { dialog, which ->
                val mode = when(which) { 1 -> "light"; 2 -> "dark"; else -> "system" }
                getSharedPreferences("bulut_settings",0).edit().putString("appearance",mode).apply()
                AppCompatDelegate.setDefaultNightMode(when(which) {
                    1 -> AppCompatDelegate.MODE_NIGHT_NO
                    2 -> AppCompatDelegate.MODE_NIGHT_YES
                    else -> AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM
                })
                dialog.dismiss()
            }.setNegativeButton("Vazgeç",null).show()
    }

    private fun openLanguageSettings() {
        val tags = arrayOf("tr", "en", "")
        val labels = arrayOf("Türkçe", "English", "Sistem dili")
        val current = getSharedPreferences("bulut_settings",0).getString("language","tr")
        val checked = when(current) { "en" -> 1; "" -> 2; else -> 0 }
        android.app.AlertDialog.Builder(this, R.style.BulutDialog)
            .setTitle("Dil")
            .setSingleChoiceItems(labels, checked) { dialog, which ->
                getSharedPreferences("bulut_settings",0).edit().putString("language",tags[which]).apply()
                AppCompatDelegate.setApplicationLocales(LocaleListCompat.forLanguageTags(tags[which]))
                dialog.dismiss()
            }.setNegativeButton("Vazgeç",null).show()
    }

    private fun openDeviceManagement() {
        val cameras = cameraRepository.all()
        val p2p = cameras.count { it.isP2p }
        val rtsp = cameras.size - p2p
        android.app.AlertDialog.Builder(this, R.style.BulutDialog)
            .setTitle("Cihaz yönetimi")
            .setMessage("Kayıtlı cihaz: ${cameras.size}\nP2P cihazı: $p2p\nIP/RTSP cihazı: $rtsp\n\nCihaz bağlantı profilleri bu telefonda saklanır. Kamera parolaları Android Keystore ile şifrelenir.")
            .setPositiveButton("Tamam",null).show()
    }

    private fun openCameraManagement() {
        val cameras = cameraRepository.all()
        if (cameras.isEmpty()) {
            android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                .setTitle("Kamera yönetimi").setMessage("Henüz kayıtlı kamera yok.")
                .setPositiveButton("Tamam",null).show()
            return
        }
        val labels = cameras.map { "${it.name}  •  ${if (it.isP2p) "P2P" else "IP/RTSP"}" }.toTypedArray()
        android.app.AlertDialog.Builder(this, R.style.BulutDialog)
            .setTitle("Kamera yönetimi")
            .setItems(labels) { _, which ->
                val selected = cameras[which]
                android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                    .setTitle(selected.name)
                    .setMessage("Marka: ${selected.brand}\nAdres: ${if (selected.isP2p) selected.serialNumber else selected.host}\nBağlantı: ${if (selected.isP2p) "P2P" else "IP/RTSP"}\nKanal: ${selected.channel}")
                    .setPositiveButton("Tamam",null).show()
            }.setNegativeButton("Kapat",null).show()
    }

    private fun startSettingsExport() {
        val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "application/json"
            putExtra(Intent.EXTRA_TITLE, "bulut-kamera-yedek.json")
        }
        startActivityForResult(intent, SETTINGS_EXPORT_REQUEST)
    }

    private fun startSettingsImport() {
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "application/json"
        }
        startActivityForResult(intent, SETTINGS_IMPORT_REQUEST)
    }

    private fun buildCameraBackup(): String {
        val array = JSONArray()
        cameraRepository.all().forEach { c ->
            array.put(JSONObject()
                .put("id",c.id).put("name",c.name).put("brand",c.brand)
                .put("host",c.host).put("rtspPort",c.rtspPort).put("username",c.username)
                .put("rtspPath",c.rtspPath).put("channel",c.channel)
                .put("useSubStream",c.useSubStream).put("isFavorite",c.isFavorite)
                .put("isP2p",c.isP2p).put("serialNumber",c.serialNumber)
                .put("relay",c.relay).put("p2pType",c.p2pType).put("p2pMode",c.p2pMode)
                .put("p2pApp",c.p2pApp).put("channelsJson",c.channelsJson).put("httpPort",c.httpPort))
        }
        return JSONObject().put("format","bulut-kamera-backup").put("version",1)
            .put("cameras",array).toString(2)
    }

    private fun restoreCameraBackup(raw: String): Int {
        val root = JSONObject(raw)
        require(root.optString("format") == "bulut-kamera-backup") { "Yedek dosyası Bulut Kamera formatında değil." }
        val array = root.optJSONArray("cameras") ?: throw IllegalArgumentException("Yedek dosyasında kamera listesi yok.")
        var restored = 0
        for (i in 0 until array.length()) {
            val o = array.optJSONObject(i) ?: continue
            runCatching {
                val profile = CameraProfile(
                    id=o.getString("id"), name=o.getString("name"), brand=o.optString("brand","Genel RTSP"),
                    host=o.getString("host"), rtspPort=o.optInt("rtspPort",554),
                    username=o.optString("username","admin"), rtspPath=o.optString("rtspPath",""),
                    channel=o.optInt("channel",1), useSubStream=o.optBoolean("useSubStream",true),
                    isFavorite=o.optBoolean("isFavorite",false), isP2p=o.optBoolean("isP2p",false),
                    serialNumber=o.optString("serialNumber",""), relay=o.optBoolean("relay",false),
                    p2pType=o.optInt("p2pType",1), p2pMode=o.optInt("p2pMode",0),
                    p2pApp=o.optString("p2pApp",""), channelsJson=o.optString("channelsJson",""),
                    httpPort=o.optInt("httpPort",80)
                )
                cameraRepository.upsert(profile)
                restored++
            }
        }
        renderSavedCameras()
        return restored
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        when(requestCode) {
            SETTINGS_EXPORT_REQUEST -> runCatching {
                contentResolver.openOutputStream(uri)?.bufferedWriter(Charsets.UTF_8)?.use { it.write(buildCameraBackup()) }
                    ?: throw IllegalStateException("Yedek dosyası yazılamadı.")
            }.onSuccess {
                android.widget.Toast.makeText(this,"Kamera yedeği kaydedildi. Parolalar güvenlik nedeniyle yedeğe eklenmedi.",android.widget.Toast.LENGTH_LONG).show()
            }.onFailure {
                android.widget.Toast.makeText(this,"Yedekleme başarısız: ${it.message}",android.widget.Toast.LENGTH_LONG).show()
            }
            SETTINGS_IMPORT_REQUEST -> runCatching {
                val raw = contentResolver.openInputStream(uri)?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }
                    ?: throw IllegalStateException("Yedek dosyası okunamadı.")
                restoreCameraBackup(raw)
            }.onSuccess { count ->
                android.widget.Toast.makeText(this,"$count kamera profili geri yüklendi. Parolaları yeniden girmen gerekiyor.",android.widget.Toast.LENGTH_LONG).show()
            }.onFailure {
                android.widget.Toast.makeText(this,"Geri yükleme başarısız: ${it.message}",android.widget.Toast.LENGTH_LONG).show()
            }
        }
    }

    private fun openHelpFeedback() {
        val intent = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_SUBJECT, "Bulut Kamera - Yardım ve geri bildirim")
            putExtra(Intent.EXTRA_TEXT, "Bulut Kamera hakkında yardım/geri bildirim:\nUygulama sürümü: ${packageManager.getPackageInfo(packageName,0).versionName.orEmpty()}\nAndroid: ${Build.VERSION.RELEASE}")
        }
        startActivity(Intent.createChooser(intent,"Geri bildirim gönder"))
    }

    private fun openDiagnostics() {
        val cameras = cameraRepository.all()
        val details = "Bulut Kamera tanı bilgileri\nSürüm: ${packageManager.getPackageInfo(packageName,0).versionName.orEmpty()}\nAndroid: ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})\nCihaz: ${Build.MANUFACTURER} ${Build.MODEL}\nKayıtlı kamera: ${cameras.size}\nP2P: ${cameras.count { it.isP2p }}\nIP/RTSP: ${cameras.count { !it.isP2p }}\n"
        android.app.AlertDialog.Builder(this, R.style.BulutDialog)
            .setTitle("Tanı kayıtları")
            .setMessage(details)
            .setNeutralButton("Paylaş") { _, _ ->
                startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).apply {
                    type="text/plain"; putExtra(Intent.EXTRA_TEXT,details)
                },"Tanı bilgilerini paylaş"))
            }.setPositiveButton("Kapat",null).show()
    }

    private fun openLegalAbout() {
        val version = packageManager.getPackageInfo(packageName,0).versionName.orEmpty()
        android.app.AlertDialog.Builder(this, R.style.BulutDialog)
            .setTitle("Yasal bilgiler ve Hakkında")
            .setMessage("Bulut Kamera\nSürüm: $version\n\nUygulama, uyumlu IP kameralar için RTSP ve desteklenen cihazlar için P2P bağlantılarını kullanır. Kamera ve ağ özellikleri cihaz üreticisine/modeline göre değişebilir.\n\nGizlilik: Kamera bağlantı bilgileri cihazda saklanır; kamera parolaları Android Keystore tabanlı şifreleme ile korunur. Yedek dosyalarına parolalar dahil edilmez.")
            .setPositiveButton("Tamam",null).show()
    }
    '''
    if anchor not in s:
        raise SystemExit("Settings methods insertion anchor missing")
    s = s.replace(anchor, methods + "\n" + anchor, 1)

# Expand the settings panel with the requested functional entries.
anchor = '''        settingsPanel.addView(updateStatus)
        settingsPanel.addView(TextView(this).apply {
            text = packageManager.getPackageInfo(packageName, 0).versionName.orEmpty(); textSize = 13f; setTextColor(Color.rgb(215,237,255))'''
replacement = '''        settingsPanel.addView(updateStatus)
        settingsAction(settingsPanel, "Görünüm modu", "Sistem, açık veya koyu tema", ::openAppearanceSettings)
        settingsAction(settingsPanel, "Dil", "Türkçe, English veya sistem dili", ::openLanguageSettings)
        settingsAction(settingsPanel, "Cihaz yönetimi", "Kayıtlı cihazları ve bağlantı türlerini görüntüle", ::openDeviceManagement)
        settingsAction(settingsPanel, "Kamera yönetimi", "Kayıtlı kameraları ve bağlantı bilgilerini görüntüle", ::openCameraManagement)
        settingsAction(settingsPanel, "JSON yedekleme / geri yükleme", "Kamera profillerini dışa aktar veya içe aktar", {
            android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                .setTitle("Kamera yedeği")
                .setItems(arrayOf("JSON yedeği oluştur", "JSON yedeğini geri yükle")) { _, which ->
                    if (which == 0) startSettingsExport() else startSettingsImport()
                }.setNegativeButton("Vazgeç",null).show()
        })
        settingsAction(settingsPanel, "Yardım / geri bildirim", "Destek isteğini veya önerini paylaş", ::openHelpFeedback)
        settingsAction(settingsPanel, "Tanı kayıtları", "Uygulama ve cihaz tanı bilgilerini görüntüle/paylaş", ::openDiagnostics)
        settingsAction(settingsPanel, "Yasal bilgiler / Hakkında", "Uygulama, gizlilik ve sürüm bilgileri", ::openLegalAbout)
        settingsPanel.addView(TextView(this).apply {
            text = packageManager.getPackageInfo(packageName, 0).versionName.orEmpty(); textSize = 13f; setTextColor(Color.rgb(215,237,255))'''
if anchor not in s:
    raise SystemExit("Settings panel insertion anchor missing")
s = s.replace(anchor, replacement, 1)

# The expanded panel scrolls instead of clipping the lower settings entries.
old = '''        screen.addView(settingsPanel, FrameLayout.LayoutParams(-1,-1).apply {
            leftMargin=(18*density).toInt(); rightMargin=(18*density).toInt()
            topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt()
        })'''
new = '''        // The settings container is a shared BulutTheme panel; each action inside is a shared button.
        BulutTheme.stylePanel(this, settingsPanel)
        val settingsScroll = ScrollView(this).apply {
            visibility = View.GONE
            isFillViewport = false
            clipToPadding = false
            setPadding(0,0,0,(12*density).toInt())
            addView(settingsPanel)
        }
        screen.addView(settingsScroll, FrameLayout.LayoutParams(-1,-1).apply {
            leftMargin=(18*density).toInt(); rightMargin=(18*density).toInt()
            topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt()
        })'''
if old not in s:
    raise SystemExit("Settings panel ScrollView anchor missing")
s = s.replace(old,new,1)

# The full-screen settings ScrollView must not intercept home-screen card taps.
# Keep its visibility synchronized with the existing Home/Settings navigation.
nav_old = "            settingsPanel.visibility=if(home) View.GONE else View.VISIBLE"
nav_new = """            settingsScroll.visibility=if(home) View.GONE else View.VISIBLE
            settingsPanel.visibility=if(home) View.GONE else View.VISIBLE"""
if nav_old not in s:
    raise SystemExit("Settings navigation visibility anchor missing; no repository file updated.")
s = s.replace(nav_old, nav_new, 1)

s += "\n// BULUT_SETTINGS_BACKUP_V1\n"
p.write_text(s, encoding="utf-8")
print("Added functional Settings sections, JSON camera-profile backup/restore, and unified Android 12+ splash icon.")
