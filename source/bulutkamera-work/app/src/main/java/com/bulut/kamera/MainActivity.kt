package com.bulut.kamera

import android.app.PendingIntent
import android.Manifest
import android.content.pm.PackageManager
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import android.app.Dialog
import android.content.Intent
import android.os.Build
import android.provider.Settings
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import org.json.JSONObject

import java.net.Socket
import java.net.InetSocketAddress

import android.content.Context
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.InputType
import android.view.View
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.view.ViewGroup
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.PopupMenu
import android.widget.GridLayout
import android.widget.FrameLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.ArrayAdapter
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.rtsp.RtspMediaSource
import androidx.media3.ui.PlayerView

/**
 * Dahua/Imou uyumlu kameralardan RTSP ile canli goruntu oynatir.
 * RTSP adresi: rtsp://kullanici:sifre@HOST:PORT/cam/realmonitor?channel=N&subtype=S
 * subtype: 0 = ana akis, 1 = alt akis.
 *
 * Iki baglanti modu vardir:
 *  - Dogrudan: IP / alan adi uzerinden RTSP.
 *  - Bulut P2P: sadece seri numarasi ile (Dahua P2P / easy4ip). Arka planda
 *    127.0.0.1:1554 uzerinde bir tunel acilir ve RTSP bu tunelden oynatilir.
 */
class MainActivity : AppCompatActivity() {

    companion object {
        private const val MAX_SIMULTANEOUS_CAMERAS = 9
        private val CAMERA_BRANDS = listOf("Genel RTSP", "Dahua / Imou", "Hikvision / HiLook", "XMEye / iCSee", "V380 / Macrovideo", "Uniview", "Reolink", "Axis", "TP-Link Tapo", "Foscam", "Vivotek", "Hanwha / Wisenet", "Bosch", "Panasonic", "Milesight", "Tiandy", "TVT")
    }

    private lateinit var modeGroup: RadioGroup
    private lateinit var modeDirect: RadioButton
    private lateinit var modeP2p: RadioButton
    private lateinit var serialInput: EditText
    private lateinit var relayCheck: CheckBox
    private lateinit var hostInput: EditText
    private lateinit var portInput: EditText
    private lateinit var rtspPathInput: EditText
    private lateinit var channelInput: EditText
    private lateinit var userInput: EditText
    private lateinit var passInput: EditText
    private lateinit var subCheck: CheckBox
    private lateinit var updateBtn: Button
    private var pendingUpdateApk: File? = null
    private var updatePermissionRequestPending = false
    private lateinit var connectBtn: Button
    private lateinit var dvripTestBtn: Button
    private lateinit var discoverBtn: Button
    private lateinit var saveCameraBtn: Button
    private lateinit var multiViewBtn: Button
    private lateinit var multiCameraGrid: GridLayout
    private lateinit var cameraNameInput: EditText
    private lateinit var brandSpinner: Spinner
    private lateinit var channelSpinner: Spinner
    private lateinit var savedCamerasView: LinearLayout
    private lateinit var statusView: TextView
    private lateinit var playerView: PlayerView
    private lateinit var screenRecordingLauncher: androidx.activity.result.ActivityResultLauncher<Intent>

    private var player: ExoPlayer? = null
    private val multiPlayers = mutableListOf<Pair<PlayerView, ExoPlayer>>()
    private var discoveredDahuaChannels: List<DahuaChannelDiscovery.Channel> = emptyList()
    private var remoteUiSettings = RemoteUiSettings()
    private var p2pActive = false
    private var xmeyeConnection: XmeyeFunSdkConnection? = null
    private var deferredP2pStop: Runnable? = null
    private var p2pRelayRetried = false
    private var p2pTcpRelayRetried = false
    private var p2pLegacyTypeRetried = false
    private val handler = Handler(Looper.getMainLooper())
    private val prefs by lazy { getSharedPreferences("kamera", Context.MODE_PRIVATE) }
    private val qrScanLauncher = registerForActivityResult(ScanContract()) { result ->
        val contents = result.contents?.trim().orEmpty()
        if (contents.isNotBlank()) {
            handleQrCameraCode(contents)
        } else if (Build.VERSION.SDK_INT >= 23 && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                .setMessage("QR kodu taramak için kamera izni gerekli. İzin vererek tekrar deneyebilirsin.")
                .setPositiveButton("Tekrar dene") { _, _ -> startQrCameraScan() }
                .setNegativeButton("Vazgeç", null).show()
        }
    }


    private fun handleQrCameraCode(raw: String) {
        when (val parsed = QrCameraParser.parse(raw, this)) {
            is QrCamera.DahuaSerial -> showAddCameraP2pScreen(
                initialSerial = parsed.serial, initialName = parsed.serial,
                initialUser = "admin", autoConnect = true
            )
            is QrCamera.Rtsp -> addRtspCameraFromQr(parsed)
            is QrCamera.Xmeye -> {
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
            is QrCamera.Did -> {
                android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                    .setTitle("Genel P2P cihaz kimliği tanındı")
                    .setMessage("Okunan cihaz kimliği: ${parsed.did}\n\nQR kodu çözüldü. Üreticinin P2P sunucusu ve protokol bilgileri uygulamada bulunmadığından bağlantı başlatılamıyor. Kimliği kopyalayabilirsin.")
                    .setPositiveButton("DID'yi kopyala") { _, _ ->
                        val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                        clipboard.setPrimaryClip(android.content.ClipData.newPlainText("DID", parsed.did))
                        android.widget.Toast.makeText(this, "DID kopyalandı", android.widget.Toast.LENGTH_SHORT).show()
                    }
                    .setNegativeButton("Kapat", null).show()
            }
            is QrCamera.Wifi -> {
                android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                    .setTitle("Wi-Fi kurulum QR kodu")
                    .setMessage("Ağ adı: ${parsed.ssid}\nGüvenlik: ${parsed.security}\n\nBu bir kamera görüntü/cihaz kimliği QR kodu değil; kablosuz ağ kurulum bilgisidir.")
                    .setPositiveButton("Tamam", null).show()
            }
            is QrCamera.Unknown -> {
                val legacySerial = extractCameraSerialFromQr(raw)?.takeIf { it.matches(Regex("^[0-9A-Z]{15}$")) }
                if (legacySerial != null) {
                    showAddCameraP2pScreen(
                        initialSerial = legacySerial, initialName = legacySerial,
                        initialUser = "admin", autoConnect = true
                    )
                } else {
                    android.app.AlertDialog.Builder(this, R.style.BulutDialog)
                        .setTitle("QR içeriği tanınamadı")
                        .setMessage("Tarayıcının okuduğu içerik:\n\n$raw\n\nBu metin desteklenen UID biçimlerinden biri değil.\n\nFunSDK tanılama: ${XmeyeFunSdkQrDecoder.lastDiagnostic}")
                        .setPositiveButton("İçeriği kopyala") { _, _ ->
                            val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                            clipboard.setPrimaryClip(android.content.ClipData.newPlainText("QR içeriği", raw))
                            android.widget.Toast.makeText(this, "QR içeriği kopyalandı", android.widget.Toast.LENGTH_SHORT).show()
                        }
                        .setNegativeButton("Kapat", null).show()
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

    private fun startQrCameraScan() {
        val options = ScanOptions().apply {
            setDesiredBarcodeFormats(ScanOptions.QR_CODE)
            setPrompt("Kamera veya DVR üzerindeki QR kodu okut")
            setBeepEnabled(false)
            setOrientationLocked(false)
            setTorchEnabled(false)
            setCaptureActivity(BulutQrCaptureActivity::class.java)
        }
        qrScanLauncher.launch(options)
    }

    private fun extractCameraSerialFromQr(raw:String):String? {
        val text=raw.trim()
        val patterns=listOf(
            Regex("""(?i)(?:S/?N|SERIAL(?:_?NUMBER)?|DEVICE[_ -]?ID|DID)\s*[:=：" ]+([A-Z0-9-]{8,32})"""),
            Regex("""(?i)"(?:sn|serial|serialNumber|deviceId|did)"\s*:\s*"([A-Z0-9-]{8,32})""")
        )
        for(pattern in patterns) pattern.find(text)?.groupValues?.getOrNull(1)?.let { return it.uppercase() }
        runCatching {
            val uri=Uri.parse(text)
            for(key in listOf("sn","SN","serial","serialNumber","deviceId","did"))
                uri.getQueryParameter(key)?.takeIf { it.matches(Regex("[A-Za-z0-9-]{8,32}")) }?.let { return it.uppercase() }
        }
        val plain=text.replace(Regex("""\s+"""),"")
        return plain.takeIf { it.matches(Regex("[A-Za-z0-9-]{8,24}")) }?.uppercase()
    }

    private val cameraRepository by lazy { CameraRepository(this) }

    private lateinit var emptyHomeView: View
    private lateinit var detailOverlay: FrameLayout
    private lateinit var mainNavBar: LinearLayout
    private var updateStatusView: TextView? = null
    private lateinit var detailStateValue: TextView
    private var activeProfileId: String? = null
    private lateinit var detailViewer: FrameLayout
    private lateinit var detailBody: LinearLayout
    private var detailPreviousRequestedOrientation: Int? = null
    private var detailPreviousSystemUiVisibility: Int? = null
    private lateinit var detailHeader: LinearLayout
    private lateinit var detailControls: LinearLayout
    private lateinit var detailInfo: LinearLayout
    private lateinit var detailTitle: TextView
    private lateinit var detailSubtitle: TextView
    private lateinit var detailTypeValue: TextView
    private lateinit var detailExpandButton: TextView
    private lateinit var detailLiveIndicator: TextView
    private var detailCameraId: String = ""
    private val detailLiveHandler = android.os.Handler(android.os.Looper.getMainLooper())
    private val detailLivePoll = object : Runnable {
        override fun run() {
            if (!::detailLiveIndicator.isInitialized || !::detailOverlay.isInitialized || detailOverlay.visibility != View.VISIBLE) return
            val active = (player?.isPlaying == true) || multiPlayers.any { it.second.isPlaying }
            detailLiveIndicator.text = if (active) "● CANLI" else "● ÇEVRİMDIŞI"
            detailLiveIndicator.setTextColor(if (active) Color.rgb(105,255,160) else Color.rgb(255,105,105))
            detailLiveHandler.postDelayed(this, 600)
        }
    }
    private var detailFullscreen = false
    private var detailFullscreenControlsVisible = false




    private fun applyRemoteUiSettings() {
        if (!::updateBtn.isInitialized) return
        updateBtn.text = remoteUiSettings.updateButtonText
        connectBtn.text = remoteUiSettings.connectButtonText
        multiViewBtn.text = remoteUiSettings.multiViewButtonText
        savedCamerasView.visibility = if (remoteUiSettings.showSavedCameras) View.VISIBLE else View.GONE
        brandSpinner.visibility = if (remoteUiSettings.showBrandSelector) View.VISIBLE else View.GONE
        rtspPathInput.visibility = if (remoteUiSettings.showAdvancedFields) View.VISIBLE else View.GONE
        portInput.visibility = if (remoteUiSettings.showAdvancedFields) View.VISIBLE else View.GONE
        dvripTestBtn.visibility = if (remoteUiSettings.showAdvancedFields) View.VISIBLE else View.GONE
        title = remoteUiSettings.appTitle
    }

    private fun refreshRemoteUiSettings() {
        Thread {
            val latest = runCatching { RemoteUiConfig.refresh(this) }.getOrNull()
            if (latest != null) runOnUiThread {
                remoteUiSettings = latest
                applyRemoteUiSettings()
            }
        }.start()
    }

    private fun applyBulutButtonStyle(view: View) {
        val density = resources.displayMetrics.density
        if (view is Button && view !is android.widget.CompoundButton) {
            view.background = GradientDrawable().apply {
                shape = GradientDrawable.RECTANGLE
                cornerRadius = 13f * density
                setColor(Color.rgb(18, 101, 197))
                setStroke((1 * density).toInt().coerceAtLeast(1), Color.rgb(67, 165, 238))
            }
            view.setTextColor(Color.WHITE)
            view.isAllCaps = false
            view.minHeight = (48 * density).toInt()
            view.setPadding((18 * density).toInt(), view.paddingTop, (18 * density).toInt(), view.paddingBottom)
            view.stateListAnimator = null
            val lp = view.layoutParams
            if (lp is ViewGroup.MarginLayoutParams && lp.topMargin == 0) {
                lp.topMargin = (8 * density).toInt()
                view.layoutParams = lp
            }
        }
        if (view is android.view.ViewGroup) {
            for (i in 0 until view.childCount) applyBulutButtonStyle(view.getChildAt(i))
        }
    }

    private fun installBulutButtonStyling() {
        window.decorView.viewTreeObserver.addOnGlobalLayoutListener {
            applyBulutButtonStyle(window.decorView)
        }
    }

    private fun setUpdateStatus(message: String) {
        if (::statusView.isInitialized) statusView.text = message
        updateStatusView?.text = message
    }

    private fun checkForAppUpdate() {
        updateBtn.isEnabled = false
        setUpdateStatus("Güncelleme kontrol ediliyor...")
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
                        setUpdateStatus("Uygulama güncel. (Derleme $currentBuild)")
                    }
                    return@Thread
                }
                val assets = release.optJSONArray("assets") ?: throw IllegalStateException("Güncelleme dosyası bulunamadı")
                var downloadUrl: String? = null
                for (i in 0 until assets.length()) {
                    val asset = assets.getJSONObject(i)
                    val assetName = asset.optString("name")
                    if (assetName == "app-debug.apk" || assetName == "bulut-kamera.apk" ||
                        (assetName.startsWith("Bulut-Kamera-1.5-bk-") && assetName.endsWith(".apk"))) {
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
                        pendingUpdateApk = apkFile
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
                        }
                    } else {
                        installDownloadedUpdate(apkFile)
                    }
                }
            } catch (e: Exception) {
                runOnUiThread {
                    updateBtn.isEnabled = true
                    setUpdateStatus("Güncelleme kontrolü başarısız: ${e.message ?: e.javaClass.simpleName}")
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
                val callback = Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
                val flags = PendingIntent.FLAG_UPDATE_CURRENT or
                    (if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) PendingIntent.FLAG_MUTABLE else 0)
                val pending = PendingIntent.getActivity(this, 741, callback, flags)
                session.commit(pending.intentSender)
            }
            setUpdateStatus("Android güncelleme onayı açılıyor. Ekrandaki Güncelle düğmesine dokun.")
        } catch (e: Exception) {
            setUpdateStatus("Güncelleme kurulamadı: ${e.message ?: e.javaClass.simpleName}")
        }
    }

    private fun handlePackageInstallerResult(resultIntent: Intent?) {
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

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handlePackageInstallerResult(intent)
    }

    override fun onResume() {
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

    override fun onCreate(savedInstanceState: Bundle?) {
        installBulutButtonStyling()
        super.onCreate(savedInstanceState)
        screenRecordingLauncher = registerForActivityResult(
            androidx.activity.result.contract.ActivityResultContracts.StartActivityForResult()
        ) { result ->
            if (result.resultCode == RESULT_OK && result.data != null) {
                val serviceIntent = Intent(this, CameraScreenRecordingService::class.java).apply {
                    action = CameraScreenRecordingService.ACTION_START
                    putExtra(CameraScreenRecordingService.EXTRA_RESULT_CODE, result.resultCode)
                    putExtra(CameraScreenRecordingService.EXTRA_RESULT_DATA, result.data)
                }
                if (Build.VERSION.SDK_INT >= 26) startForegroundService(serviceIntent) else startService(serviceIntent)
                android.widget.Toast.makeText(this, "Ekran kaydı başlatılıyor. Bildirimden durdurabilirsin.", android.widget.Toast.LENGTH_LONG).show()
            } else android.widget.Toast.makeText(this, "Kayıt izni verilmedi.", android.widget.Toast.LENGTH_SHORT).show()
        }

        val pad = (16 * resources.displayMetrics.density).toInt()
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
        }

        modeDirect = RadioButton(this).apply {
            text = "Dogrudan (IP / alan adi)"
            id = View.generateViewId()
        }
        modeP2p = RadioButton(this).apply {
            text = "Bulut P2P (seri numarasi)"
            id = View.generateViewId()
        }
        modeGroup = RadioGroup(this).apply {
            orientation = RadioGroup.VERTICAL
            addView(modeDirect)
            addView(modeP2p)
            check(if (prefs.getString("mode", "p2p") == "direct") modeDirect.id else modeP2p.id)
        }
        serialInput = EditText(this).apply {
            hint = "Kamera seri numarasi (SN)"
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS
            setText(prefs.getString("serial", ""))
        }
        relayCheck = CheckBox(this).apply {
            text = "Role modu (dogrudan P2P olmazsa)"
            isChecked = prefs.getBoolean("relay", false)
        }
        hostInput = EditText(this).apply {
            hint = "Kamera IP / alan adi (orn. 192.168.1.64)"
            setText(prefs.getString("host", ""))
        }
        portInput = EditText(this).apply {
            hint = "RTSP port (varsayilan 554)"
            inputType = InputType.TYPE_CLASS_NUMBER
            setText(prefs.getString("port", "554"))
        }
        rtspPathInput = EditText(this).apply {
            hint = "RTSP yolu (Hikvision: /Streaming/Channels/101; V380: /live/ch00_0; boş = marka varsayılanı)"
            inputType = InputType.TYPE_CLASS_TEXT
            setText(prefs.getString("rtsp_path", ""))
        }
        brandSpinner = Spinner(this).apply {
            adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, CAMERA_BRANDS)
        }
        cameraNameInput = EditText(this).apply {
            hint = "Kamera adı"
        }
        channelSpinner = Spinner(this).apply {
            adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, listOf("Kanal 1"))
            onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
                override fun onNothingSelected(parent: android.widget.AdapterView<*>?) {}
                override fun onItemSelected(parent: android.widget.AdapterView<*>?, view: View?, position: Int, id: Long) {
                    if (::channelInput.isInitialized) channelInput.setText((position + 1).toString())
                }
            }
        }
        channelInput = EditText(this).apply {
            hint = "Otomatik kanal numarası"
            visibility = View.GONE
            inputType = InputType.TYPE_CLASS_NUMBER
            setText(prefs.getString("channel", "1"))
        }
        userInput = EditText(this).apply {
            hint = "Kullanici adi"
            setText(prefs.getString("user", "admin"))
        }
        passInput = EditText(this).apply {
            hint = "Sifre"
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            setText(CredentialStore.read(this@MainActivity))
        }
        subCheck = CheckBox(this).apply {
            text = "Alt akis (daha akici)"
            isChecked = prefs.getBoolean("sub", true)
        }
        discoverBtn = Button(this).apply { text = "ONVIF cihazlarını tara" }
        saveCameraBtn = Button(this).apply { text = "Kamerayı kaydet" }
        multiViewBtn = Button(this).apply { text = "Çoklu canlı görüntüle (en fazla 9)" }
        multiCameraGrid = GridLayout(this).apply {
            columnCount = 3
            visibility = View.GONE
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            )
        }
        savedCamerasView = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        updateBtn = Button(this).apply { text = "Güncellemeleri kontrol et"; setOnClickListener { checkForAppUpdate() } }
        connectBtn = Button(this).apply { text = "Baglan" }
        dvripTestBtn = Button(this).apply { text = "XMEye / iCSee DVRIP girisini test et" }
        statusView = TextView(this).apply { text = "Durum: Hazir" }
        playerView = PlayerView(this).apply {
            useController = false
            resizeMode = androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FILL
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                (240 * resources.displayMetrics.density).toInt()
            )
        }

        listOf(updateBtn, modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner, hostInput, portInput, rtspPathInput, channelInput,
            userInput, passInput, subCheck, discoverBtn, saveCameraBtn, savedCamerasView, multiViewBtn, multiCameraGrid, dvripTestBtn, connectBtn, statusView, playerView)
            .forEach { root.addView(it) }
        val cameraSectionHeader = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding((22 * resources.displayMetrics.density).toInt(), (18 * resources.displayMetrics.density).toInt(), 0, (8 * resources.displayMetrics.density).toInt())
            addView(TextView(this@MainActivity).apply {
                text = "MONİTÖR MERKEZİ"
                textSize = 12f
                letterSpacing = 0.12f
                setTextColor(Color.rgb(126, 181, 231))
                setTypeface(null, android.graphics.Typeface.BOLD)
            })
            addView(TextView(this@MainActivity).apply {
                text = "Kamera görüntüleri"
                textSize = 21f
                setTextColor(Color.rgb(241, 239, 224))
                setTypeface(null, android.graphics.Typeface.BOLD)
                setPadding(0, (4 * resources.displayMetrics.density).toInt(), 0, 0)
            })
        }
        root.addView(cameraSectionHeader, root.indexOfChild(savedCamerasView))

        modeGroup.setOnCheckedChangeListener { _, _ -> updateModeUi() }
        updateModeUi()

        val density = resources.displayMetrics.density
        window.statusBarColor = Color.rgb(5, 15, 29)
        window.navigationBarColor = Color.rgb(5, 15, 29)
        val screen = FrameLayout(this).apply {
            tag = "bulut-main-screen"
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(15, 22, 20), Color.rgb(20, 30, 26), Color.rgb(26, 39, 33)))
        }
        root.setPadding((22*density).toInt(), (18*density).toInt(), (22*density).toInt(), (110*density).toInt())
        root.setBackgroundColor(Color.TRANSPARENT)
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = android.view.Gravity.CENTER_VERTICAL
            val logo = FrameLayout(this@MainActivity).apply {
                background = GradientDrawable().apply {
                    setColor(Color.rgb(13, 48, 82)); cornerRadius=15f*density; setStroke((1*density).toInt(), Color.rgb(34, 91, 139))
                }
                addView(android.widget.ImageView(this@MainActivity).apply {
                    setImageResource(R.drawable.ic_cloud_camera_mark)
                    scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
                }, FrameLayout.LayoutParams((29*density).toInt(), (29*density).toInt(), android.view.Gravity.CENTER))
            }
            addView(logo, LinearLayout.LayoutParams((42*density).toInt(), (42*density).toInt()))
            val labels = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.VERTICAL; setPadding((12*density).toInt(),0,0,0) }
            labels.addView(TextView(this@MainActivity).apply { text="Bulut Kamera"; textSize=21f; setTextColor(Color.rgb(244,249,255)); setTypeface(null, android.graphics.Typeface.BOLD) })
            labels.addView(TextView(this@MainActivity).apply { text="AKILLI GÖZETİM MERKEZİ"; textSize=10f; letterSpacing=0.10f; setTextColor(Color.rgb(133,177,216)) })
            addView(labels)
        }
        (updateBtn.parent as? ViewGroup)?.removeView(updateBtn)
        updateBtn.text = "⋮"
        updateBtn.textSize = 22f
        updateBtn.minWidth = (42*density).toInt()
        updateBtn.setOnClickListener {
            PopupMenu(this@MainActivity, updateBtn).apply {
                menu.add("Güncellemeleri kontrol et")
                setOnMenuItemClickListener { checkForAppUpdate(); true }
                show()
            }
        }
        updateBtn.visibility = View.GONE
        root.setPadding(0, 0, 0, 0)
        screen.addView(header, FrameLayout.LayoutParams(-1, (54*density).toInt(), android.view.Gravity.TOP).apply {
            leftMargin=(22*density).toInt(); rightMargin=(22*density).toInt(); topMargin=(18*density).toInt()
        })
        val homeScroll = ScrollView(this).apply {
            setBackgroundColor(Color.TRANSPARENT)
            isVerticalScrollBarEnabled = false
            overScrollMode = View.OVER_SCROLL_NEVER
            addView(root)
        }
        screen.addView(homeScroll, FrameLayout.LayoutParams(-1,-1).apply {
            topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt(); rightMargin=(10*density).toInt()
        })
        val scrollThumb = View(this).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(Color.rgb(217,242,255), Color.rgb(88,185,245), Color.rgb(23,104,189))
            ).apply { cornerRadius=999f; setStroke((1*density).toInt().coerceAtLeast(1), Color.argb(100,255,255,255)) }
            elevation=5f*density
        }
        screen.addView(scrollThumb, FrameLayout.LayoutParams((6*density).toInt(), (54*density).toInt(), android.view.Gravity.TOP or android.view.Gravity.END).apply {
            rightMargin=(7*density).toInt(); topMargin=(82*density).toInt()
        })
        homeScroll.viewTreeObserver.addOnScrollChangedListener {
            val childHeight = homeScroll.getChildAt(0)?.height ?: 0
            val viewport = homeScroll.height
            val maxScroll = (childHeight - viewport).coerceAtLeast(0)
            if (maxScroll > 0 && viewport > 0) {
                val thumbHeight = (viewport.toFloat() / childHeight * viewport).toInt().coerceAtLeast((34*density).toInt())
                val track = (viewport - thumbHeight).coerceAtLeast(0)
                val y = (homeScroll.scrollY.toFloat() / maxScroll * track).toInt()
                val lp = scrollThumb.layoutParams as FrameLayout.LayoutParams
                lp.height = thumbHeight
                lp.topMargin = (78*density).toInt() + y
                scrollThumb.layoutParams = lp
                scrollThumb.visibility = View.VISIBLE
            } else scrollThumb.visibility = View.INVISIBLE
        }
        emptyHomeView = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = android.view.Gravity.CENTER
            isClickable = false
            val icon = android.widget.ImageView(this@MainActivity).apply {
                setImageResource(R.drawable.ic_cloud_camera_outline)
                scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
                alpha = 0.92f
            }
            addView(icon, LinearLayout.LayoutParams((78*density).toInt(), (62*density).toInt()).apply { bottomMargin=(18*density).toInt() })
            addView(TextView(this@MainActivity).apply { text="Henüz kamera eklenmedi"; textSize=18f; setTextColor(Color.WHITE); gravity=android.view.Gravity.CENTER; setTypeface(null, android.graphics.Typeface.BOLD) })
            addView(TextView(this@MainActivity).apply { text="Kameralarını eklemek için sağ alttaki + düğmesine dokun."; textSize=14f; setTextColor(Color.rgb(210,233,255)); gravity=android.view.Gravity.CENTER; setPadding((18*density).toInt(),(8*density).toInt(),(18*density).toInt(),0) })
        }
        screen.addView(emptyHomeView, FrameLayout.LayoutParams((270*density).toInt(),-2,android.view.Gravity.CENTER).apply { topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt() })
        val fab = TextView(this).apply {
            text = "+"; textSize = 46f; gravity = android.view.Gravity.CENTER
            setTextColor(Color.WHITE)
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(Color.rgb(191, 211, 120), Color.rgb(112, 140, 82))).apply { shape=GradientDrawable.OVAL; setStroke((1*density).toInt(), Color.rgb(220, 188, 119)) }
            elevation = 10f * density
            setOnClickListener { showBulutAddMenu(this) }
        }
        val size=(72*density).toInt()
        screen.addView(fab,FrameLayout.LayoutParams(size,size,android.view.Gravity.BOTTOM or android.view.Gravity.END).apply {
            val m=(22*density).toInt(); setMargins(m,m,(22*density).toInt(),(26*density).toInt())
        })
        // Bulut floating bottom navigation
        val settingsPanel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            setPadding((24*density).toInt(), (26*density).toInt(), (24*density).toInt(), (20*density).toInt())
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(15, 22, 20), Color.rgb(20, 30, 26), Color.rgb(26, 39, 33)))
                .apply { cornerRadius = 28f*density; setStroke((1*density).toInt(), Color.rgb(31,65,99)) }
        }
        settingsPanel.addView(TextView(this).apply {
            text = "Ayarlar"; textSize = 25f; setTextColor(Color.WHITE)
            setTypeface(null, android.graphics.Typeface.BOLD)
        })
        settingsPanel.addView(TextView(this).apply {
            text = "Bulut Kamera uygulama ayarları"; textSize = 13f
            setTextColor(Color.rgb(91,116,145)); setPadding(0,(7*density).toInt(),0,(24*density).toInt())
        })
        val updateSetting = TextView(this).apply {
            text = "↻   Güncellemeleri kontrol et"; textSize = 16f; setTextColor(Color.WHITE)
            setPadding((16*density).toInt(),(17*density).toInt(),(16*density).toInt(),(17*density).toInt())
            background = GradientDrawable().apply { setColor(Color.rgb(15,48,77)); cornerRadius=18f*density; setStroke((1*density).toInt(),Color.rgb(31,79,117)) }
            setOnClickListener { checkForAppUpdate() }
        }
        settingsPanel.addView(updateSetting)
        val backupSetting = TextView(this).apply {
            text = "⇄   Kamera yedeği oluştur / geri yükle"
            textSize = 16f
            setTextColor(Color.WHITE)
            setPadding((16*density).toInt(), (17*density).toInt(), (16*density).toInt(), (17*density).toInt())
            background = GradientDrawable().apply {
                setColor(Color.rgb(15,48,77)); cornerRadius=18f*density
                setStroke((1*density).toInt(), Color.rgb(31,79,117))
            }
            setOnClickListener { startActivity(Intent(this@MainActivity, CameraBackupActivity::class.java)) }
        }
        settingsPanel.addView(backupSetting)
        val updateStatus = TextView(this).apply {
            text = "Henüz güncelleme kontrolü yapılmadı"
            textSize = 13f
            setTextColor(Color.rgb(91,116,145))
            setPadding((4*density).toInt(), (10*density).toInt(), (4*density).toInt(), 0)
        }
        updateStatusView = updateStatus
        settingsPanel.addView(updateStatus)
        settingsPanel.addView(TextView(this).apply {
            text = packageManager.getPackageInfo(packageName, 0).versionName.orEmpty(); textSize = 13f; setTextColor(Color.rgb(91,116,145))
            setPadding((4*density).toInt(),(22*density).toInt(),0,0)
        })
        screen.addView(settingsPanel, FrameLayout.LayoutParams(-1,-1).apply {
            leftMargin=(18*density).toInt(); rightMargin=(18*density).toInt()
            topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt()
        })
        mainNavBar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL; gravity = android.view.Gravity.CENTER
            background = GradientDrawable().apply {
                setColor(Color.rgb(8, 20, 36)); cornerRadius=25f*density
                setStroke((1*density).toInt(),Color.rgb(31, 65, 99))
            }
            elevation=18f*density; setPadding((7*density).toInt(),(6*density).toInt(),(7*density).toInt(),(6*density).toInt())
        }
        fun navItem(iconText:String, label:String, selected:Boolean, action:()->Unit): LinearLayout {
            return LinearLayout(this).apply {
                tag = if (selected) "bulut-nav-active" else "bulut-nav"
                orientation=LinearLayout.VERTICAL; gravity=android.view.Gravity.CENTER
                setPadding((25*density).toInt(),(6*density).toInt(),(25*density).toInt(),(5*density).toInt())
                background=GradientDrawable().apply {
                    setColor(if(selected) Color.rgb(112, 140, 82) else Color.TRANSPARENT)
                    cornerRadius=20f*density
                }
                addView(TextView(this@MainActivity).apply {
                    text=iconText; textSize=21f; gravity=android.view.Gravity.CENTER
                    setTextColor(if(selected) Color.WHITE else Color.rgb(139, 166, 195))
                })
                addView(TextView(this@MainActivity).apply {
                    text=label; textSize=11f; gravity=android.view.Gravity.CENTER
                    setTextColor(if(selected) Color.WHITE else Color.rgb(139, 166, 195))
                    setTypeface(null,if(selected) android.graphics.Typeface.BOLD else android.graphics.Typeface.NORMAL)
                })
                isClickable=true; isFocusable=true; setOnClickListener { action() }
            }
        }
        lateinit var homeNav: LinearLayout
        lateinit var settingsNav: LinearLayout
        fun selectNav(home:Boolean) {
            // Navigation is global: leave the camera detail screen before switching tabs.
            if (::detailOverlay.isInitialized && detailOverlay.visibility == View.VISIBLE) {
                closeCameraDetail()
            }
            homeNav.background=GradientDrawable().apply { setColor(if(home) Color.rgb(112, 140, 82) else Color.TRANSPARENT); cornerRadius=20f*density }
            settingsNav.background=GradientDrawable().apply { setColor(if(!home) Color.rgb(112, 140, 82) else Color.TRANSPARENT); cornerRadius=20f*density }
            homeNav.tag = if (home) "bulut-nav-active" else "bulut-nav"
            settingsNav.tag = if (!home) "bulut-nav-active" else "bulut-nav"
            fun tintNav(item: LinearLayout, active: Boolean) {
                for (i in 0 until item.childCount) (item.getChildAt(i) as? TextView)?.setTextColor(
                    if (active) Color.WHITE else Color.rgb(91, 116, 145)
                )
            }
            tintNav(homeNav, home)
            tintNav(settingsNav, !home)
            homeScroll.visibility=if(home) View.VISIBLE else View.GONE
            emptyHomeView.visibility=if(home && cameraRepository.all().isEmpty()) View.VISIBLE else View.GONE
            scrollThumb.visibility=if(home) View.VISIBLE else View.GONE
            settingsPanel.visibility=if(home) View.GONE else View.VISIBLE
            fab.visibility=if(home) View.VISIBLE else View.GONE
        }
        homeNav=navItem("⌂","Ev",true) { selectNav(true) }
        settingsNav=navItem("⚙","Ayarlar",false) { selectNav(false) }
        mainNavBar.addView(homeNav,LinearLayout.LayoutParams(0,-1,1f))
        mainNavBar.addView(settingsNav,LinearLayout.LayoutParams(0,-1,1f))
        screen.addView(mainNavBar,FrameLayout.LayoutParams((252*density).toInt(),(66*density).toInt(),android.view.Gravity.BOTTOM or android.view.Gravity.CENTER_HORIZONTAL).apply {
            bottomMargin=(14*density).toInt()
        })
        // Keep the + action above the floating navigation bar.
        val fabParams = fab.layoutParams as FrameLayout.LayoutParams
        fabParams.bottomMargin=(100*density).toInt(); fab.layoutParams=fabParams

                buildCameraDetailOverlay(screen, root)
        listOf<View>(modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner,
            hostInput, portInput, rtspPathInput, channelSpinner, channelInput,
            userInput, passInput, subCheck, discoverBtn, saveCameraBtn,
            multiViewBtn, dvripTestBtn).forEach { view ->
            (view.parent as? ViewGroup)?.removeView(view)
        }
        listOf<View>(modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner,
            hostInput, portInput, rtspPathInput, channelSpinner, channelInput,
            userInput, passInput, subCheck, discoverBtn, saveCameraBtn, multiViewBtn,
            dvripTestBtn).forEach { it.visibility = View.GONE }
        fun syncFab() {
            val wanted = if (detailOverlay.visibility != View.VISIBLE && homeScroll.visibility == View.VISIBLE && screen.hasWindowFocus()) View.VISIBLE else View.GONE
            if (fab.visibility != wanted) fab.visibility = wanted
        }
        screen.viewTreeObserver.addOnGlobalLayoutListener { syncFab() }
        screen.viewTreeObserver.addOnWindowFocusChangeListener { syncFab() }
        scrollThumb.alpha = 0f
        homeScroll.isVerticalScrollBarEnabled = true
        homeScroll.isScrollbarFadingEnabled = true
        homeScroll.viewTreeObserver.addOnScrollChangedListener {
            scrollThumb.animate().alpha(1f).setDuration(120L).start()
            handler.removeCallbacksAndMessages("scroll-thumb-fade")
            handler.postAtTime({
                scrollThumb.animate().alpha(0f).setDuration(450L).start()
            }, "scroll-thumb-fade", android.os.SystemClock.uptimeMillis() + 900L)
        }
        setContentView(screen)
        handlePackageInstallerResult(intent)
        cameraRepository.all().forEach { getSharedPreferences("bulut_live",0).edit().putBoolean(it.id,false).apply() }
        renderSavedCameras()

        saveCameraBtn.setOnClickListener { saveCameraProfile() }
        multiViewBtn.setOnClickListener {
            if (multiPlayers.isNotEmpty()) stopPlayback()
            else startMultiCameraPlayback()
        }

        discoverBtn.setOnClickListener {
            statusView.text = "Durum: Yerel ağda ONVIF cihazları aranıyor..."
            discoverBtn.isEnabled = false
            val scanProgress = android.app.ProgressDialog(this@MainActivity, R.style.BulutDialog).apply {
                setTitle("Wi-Fi ağı taranıyor")
                setMessage("Aynı ağdaki ONVIF kameralar aranıyor...")
                isIndeterminate = true
                setCancelable(false)
                show()
            }
            OnvifDiscovery.discover(this) { devices, error ->
                scanProgress.dismiss()
                discoverBtn.isEnabled = true
                when {
                    devices.isNotEmpty() -> {
                        android.app.AlertDialog.Builder(this@MainActivity, R.style.BulutDialog)
                            .setTitle("${devices.size} kamera bulundu")
                            .setItems(devices.toTypedArray()) { _, index ->
                                showAddCameraIpScreen(devices[index])
                            }
                            .setNegativeButton("Kapat", null)
                            .show()
                    }
                    error != null -> android.app.AlertDialog.Builder(this@MainActivity, R.style.BulutDialog)
                        .setTitle("Wi-Fi taraması başarısız")
                        .setMessage(error)
                        .setPositiveButton("Tamam", null)
                        .show()
                    else -> android.app.AlertDialog.Builder(this@MainActivity, R.style.BulutDialog)
                        .setTitle("Kamera bulunamadı")
                        .setMessage("Aynı Wi-Fi ağına bağlı, ONVIF özelliği açık bir kamera bulunamadı. IP adresini elle ekleyebilirsin.")
                        .setPositiveButton("Tamam", null)
                        .show()
                }
            }
        }

        dvripTestBtn.setOnClickListener {
            val host = hostInput.text.toString().trim()
            val username = userInput.text.toString().trim()
            val password = passInput.text.toString()
            if (host.isBlank() || username.isBlank()) {
                statusView.text = "DVRIP testi için IP ve kullanıcı adı gerekli"
            } else {
                dvripTestBtn.isEnabled = false
                statusView.text = "DVRIP 34567 bağlantısı ve giriş deneniyor..."
                Thread {
                    val result = runCatching {
                        DvripClient().login(host, DvripClient.DEFAULT_PORT, username, password)
                    }
                    handler.post {
                        dvripTestBtn.isEnabled = true
                        result.onSuccess {
                            statusView.text = "DVRIP girişi başarılı. Cihaz: ${it.deviceType}, kanal: ${it.channelCount}. Canlı görüntü için RTSP yolunu ayrıca girin."
                        }.onFailure {
                            statusView.text = "DVRIP testi başarısız: ${it.message ?: it.javaClass.simpleName}"
                        }
                    }
                }.start()
            }
        }

        connectBtn.setOnClickListener {
            if (multiPlayers.isNotEmpty() || player != null || p2pActive || xmeyeConnection != null) stopPlayback()
            else startPlayback()
        }
    }

    private fun showBulutAddMenu(anchor: View) {
        val d = Dialog(this)
        val pad = (20 * resources.displayMetrics.density).toInt()
        val panel = LinearLayout(this).apply {
            orientation = 1
            setPadding(pad, pad, pad, pad)
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(239,246,253), Color.rgb(230,241,252), Color.rgb(220,235,250))
            ).apply { cornerRadius = 28f * resources.displayMetrics.density }
        }
        panel.addView(TextView(this).apply {
            text = "Kamera ekle"; textSize = 20f; setTextColor(Color.rgb(18, 54, 92))
            setPadding(4, 0, 4, pad / 2)
        })
        fun menuButton(label: String, detail: String, action: () -> Unit) {
            val item = LinearLayout(this).apply {
                orientation = 1; setPadding(pad, pad / 2, pad, pad / 2)
                background = GradientDrawable().apply {
                    setColor(Color.rgb(247,251,255)); cornerRadius = 18f * resources.displayMetrics.density
                    setStroke((resources.displayMetrics.density).toInt(), Color.rgb(190,215,240))
                }
                isClickable = true; isFocusable = true
                setOnClickListener { d.dismiss(); action() }
            }
            item.addView(TextView(this).apply { text=label; textSize=17f; setTextColor(Color.rgb(18, 54, 92)) })
            item.addView(TextView(this).apply { text=detail; textSize=12f; setTextColor(Color.rgb(91,116,145)) })
            val lp=LinearLayout.LayoutParams(-1,-2); lp.bottomMargin=pad/2; panel.addView(item,lp)
        }
        menuButton("Wi-Fi ağında kamera ara", "Aynı yerel ağa bağlı ONVIF kameraları bul") { discoverBtn.performClick() }
        menuButton("IP ile ekle", "Yerel ağ veya RTSP bağlantısı") { showAddCameraIpScreen() }
        menuButton("P2P ile ekle", "Seri numarasıyla uzaktan bağlantı") { showAddCameraP2pScreen() }
        menuButton("QR Kod ile Ekle", "Cihaz üzerindeki QR kodu tara") { startQrCameraScan() }
        menuButton("RTSP bağlantı testi", "IP kameranın RTSP yanıtını ve codec bilgisini ölç") { startActivity(android.content.Intent(this, RtspDiagnosticsActivity::class.java)) }
        menuButton("ONVIF PTZ kontrolü", "Destekleyen kameraları yön ve zoom ile yönet") { startActivity(android.content.Intent(this, OnvifPtzActivity::class.java)) }
        panel.addView(TextView(this).apply {
            text="Vazgeç"; textSize=14f; gravity=android.view.Gravity.CENTER
            setTextColor(Color.rgb(18, 54, 92)); setPadding(0,pad/3,0,0); setOnClickListener { d.dismiss() }
        })
        d.setContentView(panel)
        BulutVisualSystem.applyTo(this, panel)
        d.window?.setBackgroundDrawableResource(android.R.color.transparent)
        d.show()
        d.window?.setBackgroundDrawableResource(android.R.color.transparent)
        d.window?.setLayout((resources.displayMetrics.widthPixels * 0.86f).toInt(), -2)
        d.window?.setGravity(android.view.Gravity.BOTTOM or android.view.Gravity.CENTER_HORIZONTAL)
        d.window?.attributes = d.window?.attributes?.apply { y=(18*resources.displayMetrics.density).toInt() }
    }

    private fun showAddCameraScreen() {
        android.app.AlertDialog.Builder(this, R.style.BulutDialog)
            .setTitle("Kamera türünü seç")
            .setItems(arrayOf("IP ile ekle", "P2P ile ekle")) { _, which ->
                if (which == 0) showAddCameraIpScreen() else showAddCameraP2pScreen()
            }
            .setNegativeButton("İptal", null)
            .show()
    }

    private fun showAddCameraIpScreen(initialHost: String = "") {
        val d=Dialog(this); val pad=(22*resources.displayMetrics.density).toInt()
        val box=LinearLayout(this).apply { orientation=1; setPadding(pad,pad,pad,pad); background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
            intArrayOf(Color.rgb(239,246,253), Color.rgb(230,241,252), Color.rgb(220,235,250))
        ).apply { cornerRadius = 26f * resources.displayMetrics.density } }
        box.addView(TextView(this).apply { text="IP kamera ekle"; textSize=24f; setTextColor(Color.rgb(18, 54, 92)) })
        val name=EditText(this).apply { hint="Cihaz adı" }
        val brand=Spinner(this).apply {
            adapter=ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, CAMERA_BRANDS)
            setSelection(CAMERA_BRANDS.indexOf("Dahua / Imou").coerceAtLeast(0))
        }
        val host=EditText(this).apply { hint="IP adresi veya alan adı"; setText(initialHost); inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS }
        val port=EditText(this).apply { hint="RTSP portu"; setText("554"); inputType=InputType.TYPE_CLASS_NUMBER }
        val httpPortField=EditText(this).apply { hint="HTTP portu (ONVIF / kanal keşfi)"; setText("80"); inputType=InputType.TYPE_CLASS_NUMBER }
        val path=EditText(this).apply { hint="RTSP yolu (boş = marka varsayılanı)" }
        val channel=EditText(this).apply { hint="Kanal"; setText("1"); inputType=InputType.TYPE_CLASS_NUMBER }
        val user=EditText(this).apply { hint="Kullanıcı adı"; setText("admin") }
        val pass=EditText(this).apply { hint="Şifre"; inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }
        val sub=CheckBox(this).apply { text="Alt akışı kullan" }
        listOf(name,brand,host,port,httpPortField,path,channel,user,pass,sub).forEach { box.addView(it) }
        val info=TextView(this).apply { text="Kamera aynı ağdaysa yerel IP adresini girebilirsin."; setPadding(0,pad,0,pad) }
        box.addView(info)
        val save=Button(this).apply { text="Kaydet" }; applyBulutButtonStyle(save)
        box.addView(save, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin=(10 * resources.displayMetrics.density).toInt() })
        val cancel=Button(this).apply { text="Vazgeç"; setOnClickListener { d.dismiss() } }; applyBulutButtonStyle(cancel)
        box.addView(cancel, LinearLayout.LayoutParams(-1, -2).apply { topMargin=(2 * resources.displayMetrics.density).toInt() })
        BulutVisualSystem.applyTo(this, box)
        d.setContentView(ScrollView(this).apply { addView(box) }); d.window?.setBackgroundDrawableResource(android.R.color.transparent); d.show(); d.window?.setBackgroundDrawableResource(android.R.color.transparent); d.window?.setLayout(resources.displayMetrics.widthPixels - (32*resources.displayMetrics.density).toInt(), -2)
        save.setOnClickListener {
            val address=host.text.toString().trim()
            val p=port.text.toString().toIntOrNull()
            val httpPort=httpPortField.text.toString().toIntOrNull()
            val ch=channel.text.toString().toIntOrNull()
            val u=user.text.toString().trim(); val pw=pass.text.toString()
            val rtsp=path.text.toString().trim()
            if(address.isBlank() || p == null || p !in 1..65535 || httpPort == null || httpPort !in 1..65535 || ch == null || ch !in 1..256 || u.isBlank() || pw.isBlank()) {
                info.text="IP, geçerli RTSP/HTTP portu ve kanal, RTSP yolu, kullanıcı adı ve şifreyi kontrol et."; return@setOnClickListener
            }
            fun saveProfile(deviceName:String) {
                save.isEnabled=false; save.text="Kaydediliyor..."
                val profile=CameraProfile(
                    id=java.util.UUID.randomUUID().toString(), name=deviceName, brand=brand.selectedItem?.toString() ?: "Genel RTSP",
                    host=address, rtspPort=p!!, rtspPath=rtsp, channel=ch!!,
                    username=u, useSubStream=sub.isChecked, isP2p=false, httpPort=httpPort!!
                )
                runCatching { cameraRepository.upsert(profile,pw) }.onSuccess {
                    d.dismiss(); renderSavedCameras()
                    statusView.text="$deviceName IP profili kaydedildi. Bağlan düğmesiyle bağlantıyı test edebilirsin."
                }.onFailure {
                    save.isEnabled=true; save.text="Tekrar dene"; info.text="Kayıt hatası: ${it.message}"
                }
            }
            val entered=name.text.toString().trim()
            if(entered.isNotBlank()) saveProfile(entered) else {
                val nameInput=EditText(this).apply { hint="Kamera adı" }
                android.app.AlertDialog.Builder(this, R.style.BulutDialog).setTitle("Cihaz adı zorunlu")
                    .setView(nameInput).setNegativeButton("İptal",null)
                    .setPositiveButton("Devam") { _,_ ->
                        val n=nameInput.text.toString().trim()
                        if(n.isBlank()) info.text="Kamera adı boş bırakılamaz." else { name.setText(n); saveProfile(n) }
                    }.show()
            }
        }
    }

    private fun showAddCameraP2pScreen(
        initialSerial: String = "", initialName: String = "",
        initialUser: String = "admin", initialPassword: String = "",
        autoConnect: Boolean = false
    ) {
        val d=Dialog(this); val pad=(22*resources.displayMetrics.density).toInt()
        val box=LinearLayout(this).apply { orientation=1; setPadding(pad,pad,pad,pad); background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
            intArrayOf(Color.rgb(239,246,253), Color.rgb(230,241,252), Color.rgb(220,235,250))
        ).apply { cornerRadius = 26f * resources.displayMetrics.density } }
        box.addView(TextView(this).apply { text="Yeni kamera ekle"; textSize=24f; setTextColor(Color.rgb(18, 54, 92)) })
        val name=EditText(this).apply { hint="Cihaz adı"; if(initialSerial.isNotBlank()) setText(initialSerial) }
        val sn=EditText(this).apply { hint="Seri numarası (SN)"; inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS; if(initialSerial.isNotBlank()) { setText(initialSerial); isEnabled=false } }
        val user=EditText(this).apply { hint="Kullanıcı adı"; setText(initialUser.ifBlank { "admin" }) }
        val pass=EditText(this).apply { hint="Şifre"; setText(initialPassword); inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }
        val relay=CheckBox(this).apply { text="P2P relay kullan" }
        listOf(name,sn,user,pass,relay).forEach { box.addView(it) }
        val info=TextView(this).apply { text="Bağlantı ve giriş doğrulanmadan cihaz kaydedilmez."; setPadding(0,pad,0,pad) }
        box.addView(info)
        val add=Button(this).apply { text="Bağlan ve ekle" }; applyBulutButtonStyle(add)
        box.addView(add, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin=(10 * resources.displayMetrics.density).toInt() })
        val cancel=Button(this).apply { text="Vazgeç"; setOnClickListener { d.dismiss() } }; applyBulutButtonStyle(cancel)
        box.addView(cancel, LinearLayout.LayoutParams(-1, -2).apply { topMargin=(2 * resources.displayMetrics.density).toInt() })
        BulutVisualSystem.applyTo(this, box)
        d.setContentView(ScrollView(this).apply { addView(box) }); d.window?.setBackgroundDrawableResource(android.R.color.transparent); d.show(); d.window?.setBackgroundDrawableResource(android.R.color.transparent)
        d.window?.setLayout(resources.displayMetrics.widthPixels - (32*resources.displayMetrics.density).toInt(), -2)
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
        add.setOnClickListener {
            val serial=sn.text.toString().trim().uppercase(); val u=user.text.toString().trim(); val pw=pass.text.toString()
            if(serial.isBlank()||u.isBlank()||pw.isBlank()){ info.text="SN, kullanıcı adı ve şifre zorunlu."; return@setOnClickListener }
            fun connect(deviceName:String) {
                add.isEnabled=false; add.text="Bağlanılıyor..."; info.text="P2P bağlantısı ve cihaz girişi doğrulanıyor..."
                if(!P2pTunnel.available(this)){ add.isEnabled=true; add.text="Tekrar dene"; info.text="P2P motoru bu uygulamada bulunamadı."; return }
                var legacyTypeRetried=false
                var activeType=1
                var type1Error=""
                if(!P2pTunnel.start(this,serial,u,pw,relay.isChecked,false,1)){
                    val firstError=P2pTunnel.lastError()
                    type1Error=firstError
                    P2pTunnel.stop()
                    legacyTypeRetried=true
                    activeType=0
                    info.text="Type 1 başarısız: $firstError\nEski tip (Type 0) deneniyor..."
                    if(!P2pTunnel.start(this,serial,u,pw,relay.isChecked,false,0)){
                        add.isEnabled=true; add.text="Tekrar dene"; info.text="Type 1 ve Type 0 başarısız: ${P2pTunnel.lastError()}\nType 1 ayrıntısı: $type1Error"; return
                    }
                }
                var begin=System.currentTimeMillis()
                val poll=object:Runnable { override fun run() {
                    when(P2pTunnel.status()) {
                        P2pTunnel.STATUS_READY -> Thread {
                            val result=runCatching {
                                val channels=DahuaChannelDiscovery.fetch("127.0.0.1",18080,u,pw)
                                if(channels.isEmpty()) error("Kanal listesi alınamadı; giriş doğrulanamadı.")
                                channels
                            }
                            runOnUiThread {
                                val winningApp = P2pTunnel.detectedAppProfile()
                                P2pTunnel.stop()
                                if(result.isFailure){ add.isEnabled=true; add.text="Tekrar dene"; info.text="Doğrulama başarısız: ${result.exceptionOrNull()?.message}"; return@runOnUiThread }
                                val foundChannels = result.getOrNull().orEmpty()
                                val selectedMode = if (relay.isChecked) 1 else 0
                                val profile=CameraProfile(
                                    id=java.util.UUID.randomUUID().toString(),name=deviceName,brand="Dahua / Imou",
                                    host="P2P",username=u,isP2p=true,serialNumber=serial,relay=relay.isChecked,
                                    p2pType=activeType,p2pMode=selectedMode,p2pApp=winningApp,channelsJson=encodeChannels(foundChannels)
                                )
                                runCatching { cameraRepository.upsert(profile,pw) }.onSuccess {
                                    d.dismiss(); renderSavedCameras()
                                    statusView.text="${deviceName}: bağlantı doğrulandı, ${foundChannels.size} kanal bulundu ve güvenli kaydedildi."
                                }.onFailure { add.isEnabled=true; add.text="Tekrar dene"; info.text="Kayıt hatası: ${it.message}" }
                            }
                        }.start()
                        P2pTunnel.STATUS_ERROR -> {
                            val firstError=P2pTunnel.lastError()
                            if(activeType==1) type1Error=firstError
                            if(activeType==1 && !legacyTypeRetried){
                                legacyTypeRetried=true
                                P2pTunnel.stop()
                                activeType=0
                                info.text="Type 1 başarısız: $firstError\nEski tip (Type 0) deneniyor..."
                                if(P2pTunnel.start(this@MainActivity,serial,u,pw,relay.isChecked,false,0)){
                                    begin=System.currentTimeMillis()
                                    handler.postDelayed(this,300)
                                } else {
                                    add.isEnabled=true; add.text="Tekrar dene"
                                    info.text="Type 1 ve Type 0 başarısız: ${P2pTunnel.lastError()}\nType 1 ayrıntısı: $type1Error"
                                }
                            } else {
                                add.isEnabled=true; add.text="Tekrar dene"
                                val type1Detail=if(activeType==0 && type1Error.isNotBlank()) "\nType 1 ayrıntısı: $type1Error" else ""
                                info.text="P2P hatası (Type $activeType): $firstError$type1Detail"
                            }
                        }
                        else -> if(System.currentTimeMillis()-begin>30000L) {
                            P2pTunnel.stop(); add.isEnabled=true; add.text="Tekrar dene"; info.text="Bağlantı zaman aşımına uğradı."
                        } else handler.postDelayed(this,300)
                    }
                } }
                handler.postDelayed(poll,300)
            }
            val entered=name.text.toString().trim()
            if(entered.isNotBlank()) connect(entered) else {
                val nameInput=EditText(this).apply { hint="Kamera adı" }
                android.app.AlertDialog.Builder(this, R.style.BulutDialog).setTitle("Cihaz adı zorunlu")
                    .setView(nameInput)
                    .setNegativeButton("İptal",null).setPositiveButton("Devam") { _,_ ->
                        val n=nameInput.text.toString().trim()
                        if(n.isBlank()) info.text="Kamera adı boş bırakılamaz." else { name.setText(n); connect(n) }
                    }.show()
            }
        }
        if (autoConnect && initialPassword.isNotBlank()) add.performClick()
    }

    private fun saveCameraProfile() {
        if (isP2p()) {
            val sn=serialInput.text.toString().trim().uppercase(); val u=userInput.text.toString().trim(); val pw=passInput.text.toString()
            if(sn.isBlank()||u.isBlank()||pw.isBlank()){ statusView.text="P2P kaydı için SN, kullanıcı adı ve şifre gerekli."; return }
            val n=cameraNameInput.text.toString().trim().ifBlank { sn }
            val profile=CameraProfile(id=java.util.UUID.randomUUID().toString(),name=n,brand="Dahua / Imou",
                host="P2P",username=u,useSubStream=subCheck.isChecked,isP2p=true,serialNumber=sn,relay=relayCheck.isChecked)
            runCatching { cameraRepository.upsert(profile,pw) }.onSuccess {
                statusView.text="P2P kamera profili güvenli parola kaydıyla eklendi."; renderSavedCameras()
            }.onFailure { statusView.text="Kayıt başarısız: ${it.message}" }
            return
        }
        val host = hostInput.text.toString().trim()
        val username = userInput.text.toString().trim()
        val port = portInput.text.toString().trim().toIntOrNull() ?: 554
        val channel = channelInput.text.toString().trim().toIntOrNull() ?: 1
        if (host.isBlank()) {
            statusView.text = "Kamera IP adresini girin."
            return
        }
        val name = cameraNameInput.text.toString().trim().ifBlank { host }
        val profile = runCatching {
            CameraProfile(
                id = java.util.UUID.randomUUID().toString(),
                name = name,
                brand = brandSpinner.selectedItem?.toString() ?: "Genel RTSP",
                host = host,
                rtspPort = port,
                username = username,
                rtspPath = rtspPathInput.text.toString().trim(),
                channel = channel,
                useSubStream = subCheck.isChecked
            )
        }.getOrElse {
            statusView.text = "Kamera profili kaydedilemedi: ${it.message}"
            return
        }
        runCatching { cameraRepository.upsert(profile, passInput.text.toString()) }
            .onSuccess {
                statusView.text = "Kamera profili güvenli parola kaydıyla eklendi."
                renderSavedCameras()
            }
            .onFailure {
                statusView.text = "Kamera kaydedilemedi: ${it.message ?: it.javaClass.simpleName}"
            }
    }

    private fun renderSavedCameras() {
        if (!::savedCamerasView.isInitialized) return
        savedCamerasView.removeAllViews()
        val profiles = cameraRepository.all()
        if (::emptyHomeView.isInitialized) emptyHomeView.visibility = if (profiles.isEmpty()) View.VISIBLE else View.GONE
        val density = resources.displayMetrics.density
        fun dp(v: Int) = (v * density).toInt()
        savedCamerasView.orientation = LinearLayout.VERTICAL
        savedCamerasView.setPadding(dp(14), dp(8), dp(14), dp(18))
        profiles.chunked(2).forEach { pair ->
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = android.view.Gravity.TOP
            }
            pair.forEachIndexed { index, profile ->
                val card = buildCameraCard(profile)
                row.addView(card, LinearLayout.LayoutParams(0, dp(154), 1f).apply {
                    if (index == 0) rightMargin = dp(6) else leftMargin = dp(6)
                })
            }
            if (pair.size == 1) row.addView(View(this), LinearLayout.LayoutParams(0, dp(154), 1f))
            savedCamerasView.addView(row, LinearLayout.LayoutParams(-1, dp(154)).apply {
                bottomMargin = dp(10)
            })
        }
    }

    private fun buildCameraCard(profile: CameraProfile): View {
        val density = resources.displayMetrics.density
        fun dp(v: Int) = (v * density).toInt()
        val isConnected = getSharedPreferences("bulut_live", 0).getBoolean(profile.id, false)
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = android.view.Gravity.TOP
            setPadding(dp(12), dp(12), dp(12), dp(10))
            background = GradientDrawable().apply {
                setColor(Color.WHITE)
                cornerRadius = 18f * density
                setStroke(dp(1), Color.rgb(195, 218, 241))
            }
            elevation = 2f * density
            isClickable = true
            isFocusable = true
            setOnClickListener { openSavedCamera(profile) }
        }
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = android.view.Gravity.CENTER_VERTICAL
        }
        val iconTile = FrameLayout(this).apply {
            background = GradientDrawable().apply {
                setColor(Color.rgb(231, 243, 255))
                cornerRadius = 14f * density
                setStroke(dp(1), Color.rgb(195, 218, 241))
            }
            addView(TextView(this@MainActivity).apply {
                text = "◉"
                textSize = 25f
                gravity = android.view.Gravity.CENTER
                setTextColor(Color.rgb(22, 119, 223))
            }, FrameLayout.LayoutParams(-1, -1))
        }
        header.addView(iconTile, LinearLayout.LayoutParams(dp(46), dp(46)))
        header.addView(View(this), LinearLayout.LayoutParams(0, 1, 1f))
        val more = TextView(this).apply {
            text = "⋮"
            textSize = 24f
            gravity = android.view.Gravity.CENTER
            setTextColor(Color.rgb(91, 116, 145))
            contentDescription = "${profile.name} seçenekleri"
            setOnClickListener { anchor ->
                PopupMenu(this@MainActivity, anchor).apply {
                    menu.add(if (profile.isFavorite) "Favorilerden çıkar" else "Favorilere ekle")
                    menu.add("Sil")
                    setOnMenuItemClickListener { item ->
                        when (item.title.toString()) {
                            "Favorilere ekle", "Favorilerden çıkar" -> {
                                cameraRepository.setFavorite(profile.id, !profile.isFavorite)
                                renderSavedCameras()
                            }
                            "Sil" -> android.app.AlertDialog.Builder(this@MainActivity, R.style.BulutDialog)
                                .setTitle("Kamerayı sil")
                                .setMessage("${profile.name} kayıtlı kameralardan silinsin mi?")
                                .setNegativeButton("Vazgeç", null)
                                .setPositiveButton("Sil") { _, _ ->
                                    cameraRepository.delete(profile.id)
                                    renderSavedCameras()
                                }.show()
                        }
                        true
                    }
                    show()
                }
            }
        }
        header.addView(more, LinearLayout.LayoutParams(dp(30), dp(44)))
        card.addView(header, LinearLayout.LayoutParams(-1, dp(46)))
        card.addView(TextView(this).apply {
            text = profile.name
            textSize = 14f
            setTextColor(Color.rgb(18, 54, 92))
            setTypeface(null, android.graphics.Typeface.BOLD)
            maxLines = 1
            ellipsize = android.text.TextUtils.TruncateAt.END
            setPadding(0, dp(11), 0, 0)
        })
        val meta = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = android.view.Gravity.CENTER_VERTICAL
            setPadding(0, dp(8), 0, 0)
        }
        meta.addView(View(this).apply {
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(if (isConnected) Color.rgb(28, 177, 119) else Color.rgb(137, 155, 176))
            }
        }, LinearLayout.LayoutParams(dp(7), dp(7)))
        meta.addView(TextView(this).apply {
            text = if (isConnected) "Bağlı" else "Çevrimdışı"
            textSize = 10f
            setTextColor(if (isConnected) Color.rgb(20, 137, 92) else Color.rgb(103, 125, 150))
            setPadding(dp(5), 0, dp(5), 0)
            maxLines = 1
        })
        meta.addView(TextView(this).apply {
            text = if (profile.isP2p) "P2P" else "IP"
            textSize = 9f
            setTextColor(Color.rgb(22, 119, 223))
            setPadding(dp(6), dp(3), dp(6), dp(3))
            background = GradientDrawable().apply {
                setColor(Color.rgb(231, 243, 255))
                cornerRadius = 7f * density
            }
        })
        card.addView(meta)
        return card
    }

    private fun setLive(id: String, live: Boolean) {
        val prefs = getSharedPreferences("bulut_live", 0)
        if (prefs.getBoolean(id, false) == live) return
        prefs.edit().putBoolean(id, live).apply()
        if (::savedCamerasView.isInitialized) renderSavedCameras()
    }

    private fun markLive() {
        activeProfileId?.let { setLive(it, true) }
        if (::detailStateValue.isInitialized) detailStateValue.text = "Görüntü geliyor"
    }

    private fun openSavedCamera(profile: CameraProfile) {
        cameraNameInput.setText(profile.name)
        userInput.setText(profile.username)
        passInput.setText(cameraRepository.readPassword(profile.id))
        subCheck.isChecked=profile.useSubStream
        if(profile.isP2p) {
            modeGroup.check(modeP2p.id); serialInput.setText(profile.serialNumber); relayCheck.isChecked=profile.relay
        } else {
            modeGroup.check(modeDirect.id)
            brandSpinner.setSelection(CAMERA_BRANDS.indexOf(profile.brand).coerceAtLeast(0))
            hostInput.setText(profile.host); portInput.setText(profile.rtspPort.toString())
            rtspPathInput.setText(profile.rtspPath); channelInput.setText(profile.channel.toString())
        }
        detailCameraId = profile.id
        detailTitle.text=profile.name
        detailSubtitle.text=if(profile.isP2p) "P2P kamera" else "IP kamera"
        detailTypeValue.text=if(profile.isP2p) "P2P" else "IP"
        playerView.resizeMode = androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FILL
        detailOverlay.visibility=View.VISIBLE
        // The detail overlay is added after the home screen; keep the global
        // bottom navigation above it so its controls remain reachable.
        if (::mainNavBar.isInitialized) mainNavBar.bringToFront()
        detailLiveHandler.removeCallbacks(detailLivePoll)
        detailLiveHandler.post(detailLivePoll)
        activeProfileId=profile.id
        setLive(profile.id,false)
        detailStateValue.text="Bağlanıyor"
        setDetailFullscreen(false)
        startPlayback()
    }

    private fun buildCameraDetailOverlay(screen: FrameLayout, root: LinearLayout) {
        val density=resources.displayMetrics.density
        fun dp(v:Int)=(v*density).toInt()
        listOf<View>(playerView,multiCameraGrid,statusView,connectBtn).forEach { view ->
            (view.parent as? ViewGroup)?.removeView(view)
        }
        playerView.layoutParams=FrameLayout.LayoutParams(-1,-1)
        multiCameraGrid.layoutParams=FrameLayout.LayoutParams(-1,-1)
        detailOverlay=FrameLayout(this).apply {
            tag = "bulut-video-overlay"
            visibility=View.GONE
            background=GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(6,17,32),Color.rgb(8,25,45),Color.rgb(10,35,61)))
        }
        val body=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(dp(18),dp(12),dp(18),dp(12)) }
        detailBody=body
        detailHeader=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.CENTER_VERTICAL; setPadding(0,dp(3),0,dp(12)) }
        val back=TextView(this).apply {
            text="‹"; textSize=31f; gravity=android.view.Gravity.CENTER; setTextColor(Color.WHITE)
            background=GradientDrawable().apply { setColor(Color.argb(42,255,255,255)); cornerRadius=16f*density; setStroke(dp(1),Color.argb(100,255,255,255)) }
            setOnClickListener { if(detailFullscreen) setDetailFullscreen(false) else closeCameraDetail() }
        }
        detailHeader.addView(back,LinearLayout.LayoutParams(dp(44),dp(44)))
        val titles=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(dp(12),0,0,0) }
        detailTitle=TextView(this).apply { text="Kamera"; textSize=19f; setTextColor(Color.WHITE); setTypeface(null,android.graphics.Typeface.BOLD); maxLines=1 }
        detailSubtitle=TextView(this).apply { text="Kamera görüntüsü"; textSize=12f; setTextColor(Color.rgb(91,116,145)); setPadding(0,dp(3),0,0) }
        titles.addView(detailTitle); titles.addView(detailSubtitle)
        detailHeader.addView(titles,LinearLayout.LayoutParams(0,-2,1f))
        detailLiveIndicator=TextView(this).apply {
            text="● ÇEVRİMDIŞI"; textSize=9f; setTextColor(Color.rgb(255,105,105))
            setPadding(dp(8),dp(7),dp(8),dp(7))
            background=GradientDrawable().apply { setColor(Color.argb(35,255,255,255)); cornerRadius=14f*density; setStroke(dp(1),Color.rgb(190,215,240)) }
        }
        detailHeader.addView(detailLiveIndicator,LinearLayout.LayoutParams(-2,dp(38)).apply { rightMargin=dp(7) })
        val deleteCameraButton=android.widget.ImageView(this).apply {
            setImageResource(R.drawable.ic_bulut_trash)
            imageTintList=android.content.res.ColorStateList.valueOf(Color.WHITE)
            scaleType=android.widget.ImageView.ScaleType.CENTER
            contentDescription="Kamerayı sil"
            background=GradientDrawable().apply { setColor(Color.argb(48,220,55,65)); cornerRadius=14f*density; setStroke(dp(1),Color.argb(115,255,170,170)) }
            setOnClickListener {
                android.app.AlertDialog.Builder(this@MainActivity, R.style.BulutDialog)
                    .setTitle("Kamerayı sil")
                    .setMessage("${detailTitle.text} kayıtlı kameralardan silinsin mi?")
                    .setNegativeButton("Vazgeç",null)
                    .setPositiveButton("Sil") { _,_ ->
                        detailLiveHandler.removeCallbacks(detailLivePoll)
                        stopPlayback()
                        cameraRepository.delete(detailCameraId)
                        detailOverlay.visibility=View.GONE
                        renderSavedCameras()
                    }
                    .show()
            }
        }
        detailHeader.addView(deleteCameraButton,LinearLayout.LayoutParams(dp(42),dp(42)))
        detailViewer=object : FrameLayout(this) {
            override fun onMeasure(widthMeasureSpec:Int, heightMeasureSpec:Int) {
                val measuredWidth = View.MeasureSpec.getSize(widthMeasureSpec)
                if (!detailFullscreen && parent === detailBody && measuredWidth > 0) {
                    // Keep the normal playback window at a true 16:9 ratio.
                    // Fullscreen measurement is left to the screen-sized parent.
                    val targetHeight = (measuredWidth * 9f / 16f).toInt()
                    super.onMeasure(
                        widthMeasureSpec,
                        View.MeasureSpec.makeMeasureSpec(targetHeight, View.MeasureSpec.EXACTLY)
                    )
                } else {
                    super.onMeasure(widthMeasureSpec, heightMeasureSpec)
                }
            }
        }.apply {
            background=GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.rgb(13,43,70),Color.rgb(8,27,47),Color.rgb(3,13,25)))
            clipToOutline=true
        }
        detailViewer.addView(playerView,FrameLayout.LayoutParams(-1,-1))
        detailViewer.addView(multiCameraGrid,FrameLayout.LayoutParams(-1,-1))
        detailExpandButton=TextView(this).apply {
            text="⛶"; textSize=23f; gravity=android.view.Gravity.CENTER; setTextColor(Color.WHITE)
            background=GradientDrawable().apply { setColor(Color.rgb(18,62,98)); cornerRadius=14f*density; setStroke(dp(1),Color.argb(110,255,255,255)) }
            setOnClickListener { setDetailFullscreen(!detailFullscreen) }
        }
        detailViewer.addView(detailExpandButton,FrameLayout.LayoutParams(dp(44),dp(44),android.view.Gravity.TOP or android.view.Gravity.END).apply { topMargin=dp(10); rightMargin=dp(10) })
        detailViewer.setOnClickListener {
            if(!detailFullscreen) setDetailFullscreen(true)
            else setDetailFullscreen(true,!detailFullscreenControlsVisible)
        }
        playerView.setOnClickListener {
            if(!detailFullscreen) setDetailFullscreen(true)
            else setDetailFullscreen(true,!detailFullscreenControlsVisible)
        }
        multiCameraGrid.setOnClickListener {
            if(!detailFullscreen) setDetailFullscreen(true)
            else setDetailFullscreen(true,!detailFullscreenControlsVisible)
        }

        statusView.setTextColor(Color.rgb(226,243,255)); statusView.textSize=12f
        statusView.gravity=android.view.Gravity.CENTER; statusView.setPadding(dp(4),dp(5),dp(4),dp(5))
        detailControls=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.CENTER; setPadding(0,dp(8),0,dp(8)) }
        fun control(glyph:String,label:String,action:()->Unit) {
            val item=LinearLayout(this).apply {
                orientation=LinearLayout.VERTICAL; gravity=android.view.Gravity.CENTER
                background=GradientDrawable().apply { setColor(Color.rgb(15,48,77)); cornerRadius=20f*density; setStroke(dp(1),Color.rgb(190,215,240)) }
                isClickable=true; isFocusable=true; setOnClickListener { action() }
            }
            item.addView(TextView(this).apply { text=glyph; textSize=21f; setTextColor(Color.WHITE); gravity=android.view.Gravity.CENTER })
            item.addView(TextView(this).apply { text=label; textSize=10f; setTextColor(Color.WHITE); gravity=android.view.Gravity.CENTER; setPadding(0,dp(3),0,0) })
            detailControls.addView(item,LinearLayout.LayoutParams(0,dp(60),1f).apply { leftMargin=dp(4); rightMargin=dp(4) })
        }
        var muted=false
        control("◖))","Ses") {
            muted=!muted; player?.volume=if(muted) 0f else 1f
            multiPlayers.forEach { it.second.volume=if(muted) 0f else 1f }
            android.widget.Toast.makeText(this,if(muted) "Ses kapatıldı" else "Ses açıldı",android.widget.Toast.LENGTH_SHORT).show()
        }
        control("▣","Fotoğraf") { captureCameraSnapshot() }
        control("◉","Hareket") { toggleMotionDetection() }
        control("●","Kayıt") { toggleScreenRecording() }
        control("▤","Kayıtlar") { startActivity(Intent(this, RecordingLibraryActivity::class.java)) }
        control("HD","Kalite") {
            subCheck.isChecked=!subCheck.isChecked
            if(player!=null || multiPlayers.isNotEmpty() || p2pActive) { stopPlayback(); startPlayback() }
            android.widget.Toast.makeText(this,if(subCheck.isChecked) "Akıcı alt akış" else "Yüksek kaliteli ana akış",android.widget.Toast.LENGTH_SHORT).show()
        }

        detailInfo=LinearLayout(this).apply {
            orientation=LinearLayout.VERTICAL; setPadding(dp(15),dp(11),dp(15),dp(11))
            background=GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.rgb(13,31,52),Color.rgb(15,42,68),Color.rgb(17,48,76))).apply { cornerRadius=22f*density; setStroke(dp(1),Color.argb(85,255,255,255)) }
        }
        detailInfo.addView(TextView(this).apply { text="Bağlantı bilgileri"; textSize=14f; setTextColor(Color.WHITE); setTypeface(null,android.graphics.Typeface.BOLD); setPadding(0,0,0,dp(6)) })
        fun infoRow(label:String,value:String):TextView {
            val row=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.CENTER_VERTICAL }
            row.addView(TextView(this).apply { text=label; textSize=11f; setTextColor(Color.rgb(217,237,255)) },LinearLayout.LayoutParams(0,-2,1f))
            val valueView=TextView(this).apply { text=value; textSize=11f; setTextColor(Color.WHITE); gravity=android.view.Gravity.END }
            row.addView(valueView); detailInfo.addView(row); return valueView
        }
        detailStateValue=infoRow("Durum","Bağlanıyor")
        detailTypeValue=infoRow("Bağlantı türü","IP")
        infoRow("Görüntü","Canlı yayın alanı")

        body.addView(detailHeader)
        // Height is measured by detailViewer itself from its actual available width.
        // This avoids stale screen-metric dimensions after rotation or fullscreen exit.
        body.addView(detailViewer,LinearLayout.LayoutParams(-1,ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            bottomMargin=dp(18)
        })
        body.addView(statusView,LinearLayout.LayoutParams(-1,-2))
        body.addView(detailControls)
        body.addView(detailInfo,LinearLayout.LayoutParams(-1,-2).apply { topMargin=dp(6); bottomMargin=dp(8) })
        statusView.visibility=View.VISIBLE
        connectBtn.visibility=View.GONE
        detailOverlay.addView(body,FrameLayout.LayoutParams(-1,-1))
        screen.addView(detailOverlay,FrameLayout.LayoutParams(-1,-1))
    }


    private val SNAPSHOT_CREATE_REQUEST = 7531

    private fun captureCameraSnapshot() {
        if (android.os.Build.VERSION.SDK_INT < 26) {
            android.widget.Toast.makeText(this, "Ekran görüntüsü için Android 8 veya üzeri gerekli.", android.widget.Toast.LENGTH_LONG).show()
            return
        }
        if (!::detailViewer.isInitialized || detailViewer.width <= 0 || detailViewer.height <= 0) {
            android.widget.Toast.makeText(this, "Görüntü alanı hazır değil.", android.widget.Toast.LENGTH_SHORT).show()
            return
        }
        val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "image/jpeg"
            putExtra(Intent.EXTRA_TITLE, "Bulut-Kamera-" + System.currentTimeMillis() + ".jpg")
        }
        startActivityForResult(intent, SNAPSHOT_CREATE_REQUEST)
    }

    @Deprecated("Compatibility with current app setup")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != SNAPSHOT_CREATE_REQUEST || resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        val view = if (::detailViewer.isInitialized) detailViewer else return
        val location = IntArray(2)
        view.getLocationInWindow(location)
        val rect = android.graphics.Rect(location[0], location[1], location[0] + view.width, location[1] + view.height)
        val bitmap = android.graphics.Bitmap.createBitmap(view.width, view.height, android.graphics.Bitmap.Config.ARGB_8888)
        android.view.PixelCopy.request(window, rect, bitmap, { result ->
            if (result == android.view.PixelCopy.SUCCESS) {
                try {
                    contentResolver.openOutputStream(uri)?.use { stream ->
                        if (!bitmap.compress(android.graphics.Bitmap.CompressFormat.JPEG, 92, stream)) {
                            throw IllegalStateException("JPEG kodlanamadı")
                        }
                    } ?: throw IllegalStateException("Dosya açılamadı")
                    android.widget.Toast.makeText(this, "Kamera görüntüsü kaydedildi.", android.widget.Toast.LENGTH_LONG).show()
                } catch (e: Exception) {
                    android.widget.Toast.makeText(this, "Görüntü kaydedilemedi: " + (e.message ?: "hata"), android.widget.Toast.LENGTH_LONG).show()
                } finally { bitmap.recycle() }
            } else {
                bitmap.recycle()
                android.widget.Toast.makeText(this, "Görüntü alınamadı (PixelCopy: " + result + ").", android.widget.Toast.LENGTH_LONG).show()
            }
        }, Handler(Looper.getMainLooper()))
    }


    private fun toggleScreenRecording() {
        if (Build.VERSION.SDK_INT < 29) {
            android.widget.Toast.makeText(this, "Video kaydı için Android 10 veya üzeri gerekir.", android.widget.Toast.LENGTH_LONG).show()
            return
        }
        val prefs=getSharedPreferences("bulut_screen_recording", MODE_PRIVATE)
        if (prefs.getBoolean("recording",false)) {
            startService(Intent(this,CameraScreenRecordingService::class.java).setAction(CameraScreenRecordingService.ACTION_STOP))
            android.widget.Toast.makeText(this,"Kayıt durduruluyor.",android.widget.Toast.LENGTH_SHORT).show()
        } else {
            val manager=getSystemService(android.content.Context.MEDIA_PROJECTION_SERVICE) as android.media.projection.MediaProjectionManager
            screenRecordingLauncher.launch(manager.createScreenCaptureIntent())
        }
    }


    // Experimental preview-based motion detection. It samples the rendered view only;
    // it does not inspect or modify RTSP/P2P/XMEye transport data.
    private var motionDetectionEnabled = false
    private var motionCaptureInFlight = false
    private var motionPreviousSamples: IntArray? = null
    private var motionLastEventAt = 0L
    private val motionHandler = Handler(Looper.getMainLooper())
    private val motionSampleRunnable = object : Runnable {
        override fun run() {
            if (!motionDetectionEnabled) return
            if (!hasWindowFocus()) {
                motionHandler.postDelayed(this, 1200)
                return
            }
            captureMotionSample()
        }
    }

    private fun toggleMotionDetection() {
        if (motionDetectionEnabled) {
            motionDetectionEnabled = false
            motionHandler.removeCallbacks(motionSampleRunnable)
            motionPreviousSamples = null
            android.widget.Toast.makeText(this, "Hareket algılama kapatıldı.", android.widget.Toast.LENGTH_SHORT).show()
            return
        }
        if (android.os.Build.VERSION.SDK_INT < 26 || !::detailViewer.isInitialized ||
            detailViewer.width <= 0 || detailViewer.height <= 0) {
            android.widget.Toast.makeText(this, "Önce kamera görüntüsünü aç. Android 8+ gerekir.", android.widget.Toast.LENGTH_LONG).show()
            return
        }
        motionDetectionEnabled = true
        motionPreviousSamples = null
        motionLastEventAt = 0L
        android.widget.Toast.makeText(this, "Hareket algılama başladı. Durdurmak için tekrar dokun.", android.widget.Toast.LENGTH_LONG).show()
        captureMotionSample()
    }

    private fun captureMotionSample() {
        if (!motionDetectionEnabled || motionCaptureInFlight) return
        if (!::detailViewer.isInitialized || detailViewer.width <= 0 || detailViewer.height <= 0) {
            motionHandler.postDelayed(motionSampleRunnable, 1200)
            return
        }
        motionCaptureInFlight = true
        val view = detailViewer
        val location = IntArray(2)
        view.getLocationInWindow(location)
        val rect = android.graphics.Rect(location[0], location[1], location[0] + view.width, location[1] + view.height)
        val bitmap = try {
            android.graphics.Bitmap.createBitmap(view.width, view.height, android.graphics.Bitmap.Config.ARGB_8888)
        } catch (_: Exception) {
            motionCaptureInFlight = false
            motionHandler.postDelayed(motionSampleRunnable, 1800)
            return
        }
        android.view.PixelCopy.request(window, rect, bitmap, { result ->
            try {
                if (result == android.view.PixelCopy.SUCCESS && motionDetectionEnabled) {
                    val step = maxOf(1, minOf(bitmap.width, bitmap.height) / 55)
                    val samples = ArrayList<Int>()
                    var y = step / 2
                    while (y < bitmap.height) {
                        var x = step / 2
                        while (x < bitmap.width) {
                            samples.add(bitmap.getPixel(x, y))
                            x += step
                        }
                        y += step
                    }
                    val current = samples.toIntArray()
                    val previous = motionPreviousSamples
                    if (previous != null && previous.size == current.size && current.isNotEmpty()) {
                        var changed = 0
                        for (i in current.indices) {
                            val a = current[i]
                            val b = previous[i]
                            val delta = kotlin.math.abs(android.graphics.Color.red(a) - android.graphics.Color.red(b)) +
                                kotlin.math.abs(android.graphics.Color.green(a) - android.graphics.Color.green(b)) +
                                kotlin.math.abs(android.graphics.Color.blue(a) - android.graphics.Color.blue(b))
                            if (delta > 105) changed++
                        }
                        val ratio = changed.toFloat() / current.size.toFloat()
                        val now = System.currentTimeMillis()
                        if (ratio >= 0.12f && now - motionLastEventAt >= 12000L) {
                            motionLastEventAt = now
                            getSharedPreferences("bulut_motion_events", MODE_PRIVATE).edit()
                                .putLong("last_event_time", now).apply()
                            android.widget.Toast.makeText(this, "Kamera görüntüsünde hareket algılandı.", android.widget.Toast.LENGTH_LONG).show()
                        }
                    }
                    motionPreviousSamples = current
                }
            } finally {
                bitmap.recycle()
                motionCaptureInFlight = false
                if (motionDetectionEnabled) motionHandler.postDelayed(motionSampleRunnable, 1200)
            }
        }, motionHandler)
    }

    private fun setDetailFullscreen(enabled:Boolean, showControls:Boolean=false) {
        val entering = enabled && !detailFullscreen
        val exiting = !enabled && detailFullscreen

        if (entering) {
            detailPreviousRequestedOrientation = requestedOrientation
            detailPreviousSystemUiVisibility = window.decorView.systemUiVisibility
            requestedOrientation = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE
            window.decorView.systemUiVisibility = (
                View.SYSTEM_UI_FLAG_FULLSCREEN or
                View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or
                View.SYSTEM_UI_FLAG_LAYOUT_STABLE or
                View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or
                View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
            )
        } else if (exiting) {
            requestedOrientation = detailPreviousRequestedOrientation
                ?: android.content.pm.ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
            detailPreviousRequestedOrientation = null
            window.decorView.systemUiVisibility = detailPreviousSystemUiVisibility ?: View.SYSTEM_UI_FLAG_VISIBLE
            detailPreviousSystemUiVisibility = null
        }

        detailFullscreen=enabled
        detailFullscreenControlsVisible=enabled && showControls
        if (::mainNavBar.isInitialized) mainNavBar.visibility = if (enabled) View.GONE else View.VISIBLE
        if(!::detailHeader.isInitialized) return

        val density = resources.displayMetrics.density
        fun dp(value:Int) = (value * density).toInt()

        // In fullscreen, detach the viewer from the weighted details column and
        // attach it directly to the screen-sized overlay. This guarantees that
        // the video surface is measured against the full landscape display.
        if (enabled && detailViewer.parent === detailBody) {
            detailBody.removeView(detailViewer)
            detailOverlay.addView(detailViewer, FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            ))
        } else if (!enabled && detailViewer.parent === detailOverlay) {
            detailOverlay.removeView(detailViewer)
            detailBody.addView(detailViewer, 1, LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { bottomMargin = dp(18) })
        }

        if(!enabled) {
            detailHeader.visibility=View.VISIBLE
            detailControls.visibility=View.VISIBLE
            detailInfo.visibility=View.VISIBLE
            statusView.visibility=View.VISIBLE
            connectBtn.visibility=View.VISIBLE
            detailBody.setPadding(dp(18),dp(12),dp(18),dp(12))
            detailOverlay.setBackground(GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.rgb(11,62,145),Color.rgb(18,101,197),Color.rgb(67,165,238))))
            detailExpandButton.text="⛶"
        } else {
            val visible=if(showControls) View.VISIBLE else View.GONE
            detailHeader.visibility=visible
            detailControls.visibility=visible
            detailInfo.visibility=View.GONE
            statusView.visibility=visible
            connectBtn.visibility=View.GONE
            detailBody.setPadding(0,0,0,0)
            // Keep the recorder's existing rowCount/columnCount: four feeds remain four equal cells.
            detailOverlay.setBackgroundColor(Color.BLACK)
            detailExpandButton.text="×"
        }
        detailViewer.requestLayout()
        playerView.requestLayout()
        multiCameraGrid.requestLayout()
    }

    private fun closeCameraDetail() {
        detailLiveHandler.removeCallbacks(detailLivePoll)
        if(detailFullscreen) setDetailFullscreen(false)
        stopPlayback()
        activeProfileId?.let { setLive(it, false) }
        activeProfileId=null
        renderSavedCameras()
        detailOverlay.visibility=View.GONE
    }

    override fun onBackPressed() {
        if (closeChannelFullscreen()) return
        if(::detailOverlay.isInitialized && detailOverlay.visibility==View.VISIBLE) {
            if(detailFullscreen) setDetailFullscreen(false) else closeCameraDetail()
        } else super.onBackPressed()
    }

    /** Starts up to four independent RTSP sessions in a 2x2 grid. P2P profiles are not included yet. */
    private fun startMultiCameraPlayback() {
        val profiles = cameraRepository.all().take(MAX_SIMULTANEOUS_CAMERAS)
        if (profiles.isEmpty()) {
            statusView.text = "Çoklu görüntüleme için önce en az bir IP/RTSP kamera kaydedin."
            return
        }
        stopPlayback()
        multiCameraGrid.removeAllViews()
        multiCameraGrid.visibility = View.VISIBLE
        playerView.visibility = View.GONE
        multiViewBtn.text = "Çoklu görüntülemeyi durdur"
        connectBtn.text = "Durdur"

        profiles.forEachIndexed { index, profile ->
            val tile = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(4, 4, 4, 8)
            }
            val tileStatus = TextView(this).apply {
                text = "${profile.name}: Bağlanıyor…"
                textSize = 12f
                maxLines = 2
            }
            val tilePlayerView = PlayerView(this).apply {
                useController = true
                layoutParams = LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    (120 * resources.displayMetrics.density).toInt()
                )
            }
            tile.addView(tileStatus)
            tile.addView(tilePlayerView)
            val params = GridLayout.LayoutParams(
                GridLayout.spec(index / 3, 1f),
                GridLayout.spec(index % 3, 1f)
            ).apply {
                width = 0
                height = ViewGroup.LayoutParams.WRAP_CONTENT
                setMargins(3, 3, 3, 3)
            }
            multiCameraGrid.addView(tile, params)

            val password = cameraRepository.readPassword(profile.id)
            val exo = ExoPlayer.Builder(this).build()
            multiPlayers += tilePlayerView to exo
            tilePlayerView.player = exo
            exo.volume = if (index == 0) 1f else 0f // Avoid mixing several camera microphones.
            exo.addListener(object : Player.Listener {
                override fun onPlaybackStateChanged(state: Int) {
                    tileStatus.text = "${profile.name}: " + when (state) {
                        Player.STATE_BUFFERING -> "Tamponlanıyor…"
                        Player.STATE_READY -> "Canlı"
                        Player.STATE_ENDED -> "Yayın sona erdi"
                        else -> "Bağlanıyor…"
                    }
                }

                override fun onPlayerError(error: PlaybackException) {
                    tileStatus.text = "${profile.name}: Hata ${error.errorCodeName}"
                }
            })
            val source = RtspMediaSource.Factory()
                .setForceUseRtpTcp(true)
                .createMediaSource(MediaItem.fromUri(buildRtspUrl(
                    profile.host, profile.rtspPort, profile.username, password,
                    profile.channel, profile.useSubStream, profile.rtspPath, profile.brand
                )))
            exo.setMediaSource(source)
            exo.playWhenReady = true
            exo.prepare()
        }
        statusView.text = "${profiles.size} kamera için ayrı RTSP bağlantısı başlatıldı. Kamera/ağ kapasitesine bağlı olarak akış sayısı sınırlanabilir."
    }


    /** Opens every discovered recorder channel in a balanced grid without asking the user to select one. */
    /** Starts every discovered DVR channel automatically, with a centered loading indicator per tile. */
    private fun startDahuaChannelGrid(
        host: String, port: Int, user: String, pass: String,
        channels: List<DahuaChannelDiscovery.Channel>, sub: Boolean,
        pathOverride: String? = null, p2p: Boolean = false
    ) {
        val maxGridStreams = if (p2p) {
            P2pTunnel.activeRtspPortCount().coerceAtLeast(1)
        } else remoteUiSettings.maxChannels
        val streams = channels.ifEmpty { listOf(DahuaChannelDiscovery.Channel(1, "Kanal 1")) }
            .take(minOf(remoteUiSettings.maxChannels, maxGridStreams))
        releaseMultiPlayers()
        multiCameraGrid.removeAllViews()
        // Fixed DVR layouts: 2x2, 4x2, 4x4 and 8x4.
        val capacity = when {
            streams.size <= 4 -> 4
            streams.size <= 8 -> 8
            streams.size <= 16 -> 16
            else -> 32
        }
        val columns = when (capacity) {
            4 -> 2
            8 -> 4
            16 -> 4
            else -> 8
        }
        val rows = capacity / columns
        multiCameraGrid.setBackgroundColor(android.graphics.Color.BLACK)
        multiCameraGrid.columnCount = columns
        multiCameraGrid.rowCount = rows
        multiCameraGrid.visibility = View.VISIBLE
        playerView.visibility = View.GONE
        multiViewBtn.visibility = View.GONE
        connectBtn.text = "Durdur"

        streams.forEachIndexed { index, channel ->
            val tile = android.widget.FrameLayout(this).apply {
                setBackgroundColor(android.graphics.Color.BLACK)
            }
            val tilePlayerView = (if (p2p) {
                layoutInflater.inflate(R.layout.p2p_texture_player_view, null) as PlayerView
            } else {
                PlayerView(this)
            }).apply {
                useController = false
                resizeMode = androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FILL
                layoutParams = android.widget.FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT
                )
            }
            val loading = android.widget.ProgressBar(this).apply {
                isIndeterminate = true
                visibility = View.VISIBLE
            }
            val loadingSize = (42 * resources.displayMetrics.density).toInt()
            val loadingParams = android.widget.FrameLayout.LayoutParams(
                loadingSize, loadingSize, android.view.Gravity.CENTER
            )
            val errorOverlay = TextView(this).apply {
                text = "Bağlantı kurulamadı"
                textSize = 12f
                setTextColor(android.graphics.Color.WHITE)
                gravity = android.view.Gravity.CENTER
                visibility = View.GONE
            }
            tile.addView(tilePlayerView)
            tile.setOnClickListener { openChannelFullscreen(tile, tilePlayerView) }
            tilePlayerView.setOnClickListener { openChannelFullscreen(tile, tilePlayerView) }
            tile.addView(loading, loadingParams)
            tile.addView(errorOverlay, android.widget.FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT
            ))
            val params = GridLayout.LayoutParams(
                GridLayout.spec(index / columns, 1f),
                GridLayout.spec(index % columns, 1f)
            ).apply {
                width = 0
                height = 0
                setMargins(1, 1, 1, 1)
            }
            multiCameraGrid.addView(tile, params)

            val exo = ExoPlayer.Builder(this).build()
            multiPlayers += tilePlayerView to exo
            tilePlayerView.player = exo
            exo.volume = if (index == 0) 1f else 0f
            var alternateStreamTried = false
            var directUdpTried = false // Generic IP/RTSP only; P2P remains TCP.
            var firstStreamError = ""
            var channelRetryCount = 0
            val retryDelays = longArrayOf(1500L, 3000L, 5000L)
            tile.setOnClickListener {
                if (errorOverlay.visibility == View.VISIBLE) {
                    channelRetryCount = 0
                    loading.visibility = View.VISIBLE
                    errorOverlay.visibility = View.GONE
                    exo.prepare()
                }
            }
            var firstFrameRendered = false
            exo.addListener(object : Player.Listener {
                override fun onPlaybackStateChanged(state: Int) {
                    when (state) {
                        Player.STATE_BUFFERING, Player.STATE_IDLE -> {
                            loading.visibility = View.VISIBLE
                            errorOverlay.visibility = View.GONE
                        }
                        Player.STATE_READY -> {
                            loading.visibility = View.GONE
                            errorOverlay.visibility = View.GONE
                            if (p2p) statusView.text = "P2P RTSP hazır: kanal ${channel.number}, yerel port ${P2pTunnel.LOCAL_PORT + index}. Video boyutu bekleniyor."
                        }
                        Player.STATE_ENDED -> {
                            activeProfileId?.let { setLive(it, false) }
                            loading.visibility = View.GONE
                            errorOverlay.text = "Yayın sona erdi"
                            errorOverlay.visibility = View.VISIBLE
                        }
                    }
                }
                override fun onVideoSizeChanged(videoSize: androidx.media3.common.VideoSize) {
                    if (p2p) statusView.text = "P2P video bilgisi alındı: kanal ${channel.number}, ${videoSize.width}x${videoSize.height}."
                }
                override fun onRenderedFirstFrame() {
                    markLive()
                    if (p2p) {
                        firstFrameRendered = true
                        errorOverlay.visibility = View.GONE
                        loading.visibility = View.GONE
                    }
                }
                override fun onPlayerError(error: PlaybackException) {
                    // Some ordinary IP cameras reject interleaved RTP-over-TCP.
                    // Try UDP once for direct RTSP only; never change P2P transport.
                    if (!p2p && !directUdpTried) {
                        directUdpTried = true
                        loading.visibility = View.VISIBLE
                        errorOverlay.visibility = View.GONE
                        statusView.text = "Kanal ${channel.number}: TCP başarısız; UDP aktarımı deneniyor..."
                        val directUrl = buildRtspUrl(host, port, user, pass, channel.number, sub, pathOverride,
                            brandSpinner.selectedItem?.toString() ?: "Genel RTSP")
                        exo.setMediaSource(RtspMediaSource.Factory().setForceUseRtpTcp(false)
                            .createMediaSource(MediaItem.fromUri(directUrl)))
                        exo.prepare()
                        return
                    }
                    if (channelRetryCount < 3 && (!p2p || alternateStreamTried)) {
                        val delay = retryDelays[channelRetryCount]
                        channelRetryCount++
                        loading.visibility = View.VISIBLE
                        errorOverlay.visibility = View.GONE
                        statusView.text = "Kanal ${channel.number}: ${channelRetryCount}. yeniden deneme (${delay / 1000.0} sn)"
                        handler.postDelayed({
                            if (multiPlayers.any { it.second === exo }) {
                                val retryPort = if (p2p) P2pTunnel.LOCAL_PORT + index else port
                                val retrySub = if (p2p && alternateStreamTried) !sub else sub
                                val retryUrl = buildRtspUrl(host, retryPort, user, pass, channel.number, retrySub, pathOverride,
                                    brandSpinner.selectedItem?.toString() ?: "Dahua / Imou")
                                exo.setMediaSource(RtspMediaSource.Factory().setForceUseRtpTcp(!directUdpTried)
                                    .createMediaSource(MediaItem.fromUri(retryUrl)))
                                exo.prepare()
                            }
                        }, delay)
                        return
                    }
                    val detail = generateSequence(error as Throwable?) { it.cause }
                        .take(5)
                        .map { cause ->
                            cause.javaClass.simpleName + (cause.message?.takeIf { it.isNotBlank() }?.let { ": $it" } ?: "")
                        }
                        .distinct()
                        .joinToString(" <- ")
                        .ifBlank { error.errorCodeName }
                        .take(500)
                    if (p2p && !alternateStreamTried) {
                        firstStreamError = detail
                        // Dahua recorders often expose H.264 on the substream while
                        // the main stream may use a codec/profile unsupported by this player.
                        alternateStreamTried = true
                        loading.visibility = View.VISIBLE
                        errorOverlay.visibility = View.GONE
                        statusView.text = "Kanal ${channel.number}: ilk akış açılamadı; alternatif akış deneniyor..."
                        val fallbackPort = P2pTunnel.LOCAL_PORT + index
                        val fallbackUrl = buildRtspUrl(
                            host, fallbackPort, user, pass, channel.number, !sub, pathOverride,
                            brandSpinner.selectedItem?.toString() ?: "Dahua / Imou"
                        )
                        exo.setMediaSource(
                            RtspMediaSource.Factory().setForceUseRtpTcp(true)
                                .createMediaSource(MediaItem.fromUri(fallbackUrl))
                        )
                        exo.prepare()
                    } else {
                        activeProfileId?.let { setLive(it, false) }
                        loading.visibility = View.GONE
                        errorOverlay.text = "RTSP hata: ${error.errorCodeName}\n${detail}"
                        errorOverlay.visibility = View.VISIBLE
                        statusView.text = "Kanal ${channel.number} RTSP hatası: ${detail}" +
                            if (firstStreamError.isNotBlank()) "\nİlk akış: $firstStreamError" else ""
                    }
                }
            })

            val streamPort = if (p2p) P2pTunnel.LOCAL_PORT + index else port
            val url = buildRtspUrl(
                host, streamPort, user, pass, channel.number, sub, pathOverride,
                brandSpinner.selectedItem?.toString() ?: "Dahua / Imou"
            )
            exo.setMediaSource(
                RtspMediaSource.Factory().setForceUseRtpTcp(true)
                    .createMediaSource(MediaItem.fromUri(url))
            )
            exo.playWhenReady = true
            // Stagger RTSP handshakes so the recorder/P2P tunnel is not hit by
            // all channel setup requests at exactly the same moment.
            handler.postDelayed({
                if (multiPlayers.any { it.second === exo }) exo.prepare()
            }, index * 650L)

            if (p2p) {
                val diagnosticPort = streamPort
                handler.postDelayed({
                    if (multiPlayers.any { it.second === exo } &&
                        exo.playbackState != Player.STATE_READY &&
                        exo.playbackState != Player.STATE_ENDED) {
                        Thread {
                            val socketResult = runCatching {
                                Socket().use { socket ->
                                    socket.connect(InetSocketAddress("127.0.0.1", diagnosticPort), 1800)
                                    "TCP AÇIK"
                                }
                            }.fold({ it }, { "TCP KAPALI: ${it.javaClass.simpleName}: ${it.message ?: "bağlantı reddedildi"}" })
                            val engineLog = P2pTunnel.diagnostics().ifBlank { "Motor günlüğü boş." }
                            handler.post {
                                if (multiPlayers.any { it.second === exo } &&
                                    exo.playbackState != Player.STATE_READY) {
                                    loading.visibility = View.GONE
                                    errorOverlay.text = "Görüntü gelmedi\n127.0.0.1:$diagnosticPort\n$socketResult"
                                    errorOverlay.visibility = View.VISIBLE
                                    statusView.text = "P2P teşhis — kanal ${channel.number}\n" +
                                        "RTSP: ${if (sub) "alt" else "ana"} akış\n$socketResult\n" +
                                        engineLog.takeLast(900)
                                }
                            }
                        }.start()
                    }
                }, 22_000L + index * 650L)
                handler.postDelayed({
                    if (multiPlayers.any { it.second === exo } &&
                        exo.playbackState == Player.STATE_READY && !firstFrameRendered) {
                        loading.visibility = View.GONE
                        errorOverlay.text = "RTSP hazır ancak ilk video karesi görüntü alanına ulaşmadı.\nAkış boyutu: ${exo.videoSize.width}x${exo.videoSize.height}\nP2P görüntü yüzeyi kontrolü."
                        errorOverlay.visibility = View.VISIBLE
                    }
                }, 25_000L + index * 650L)
            }
        }
        // Add black placeholders so every view always has the full recorder layout.
        for (index in streams.size until capacity) {
            val emptyCell = android.view.View(this).apply {
                setBackgroundColor(android.graphics.Color.BLACK)
            }
            val params = GridLayout.LayoutParams(
                GridLayout.spec(index / columns, 1f),
                GridLayout.spec(index % columns, 1f)
            ).apply {
                width = 0
                height = 0
                setMargins(1, 1, 1, 1)
            }
            multiCameraGrid.addView(emptyCell, params)
        }
        statusView.text = "${streams.size} kanal bulundu. ${capacity} bölmeli görünüm hazır." +
            if (p2p) "\n\${P2pTunnel.portStatus()}" else ""
    }

    private var channelFullscreenLayer: android.widget.FrameLayout? = null
    private var channelFullscreenTile: android.widget.FrameLayout? = null
    private var channelFullscreenPlayer: PlayerView? = null
    private var channelFullscreenParams: ViewGroup.LayoutParams? = null
    private var channelFullscreenPrevOrientation =
        android.content.pm.ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED

    /** Shows one existing channel player full-screen; Back returns to the unchanged grid. */
    private fun openChannelFullscreen(
        tile: android.widget.FrameLayout,
        tilePlayer: PlayerView
    ) {
        if (channelFullscreenLayer != null) return
        val content = findViewById<ViewGroup>(android.R.id.content) ?: return
        val density = resources.displayMetrics.density

        val layer = android.widget.FrameLayout(this).apply {
            setBackgroundColor(android.graphics.Color.BLACK)
            isClickable = true
            isFocusable = true
        }
        channelFullscreenTile = tile
        channelFullscreenPlayer = tilePlayer
        channelFullscreenParams = tilePlayer.layoutParams

        // Reuse the running PlayerView/ExoPlayer instead of opening a second stream.
        tile.removeView(tilePlayer)
        tilePlayer.resizeMode =
            androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FILL
        layer.addView(tilePlayer, android.widget.FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.MATCH_PARENT
        ))

        val back = TextView(this).apply {
            text = "‹"
            textSize = 30f
            gravity = android.view.Gravity.CENTER
            setTextColor(android.graphics.Color.WHITE)
            background = android.graphics.drawable.GradientDrawable().apply {
                setColor(android.graphics.Color.argb(90, 0, 0, 0))
                cornerRadius = 16f * density
            }
            setOnClickListener { closeChannelFullscreen() }
        }
        val size = (44 * density).toInt()
        layer.addView(back, android.widget.FrameLayout.LayoutParams(
            size, size, android.view.Gravity.TOP or android.view.Gravity.START
        ).apply {
            val margin = (12 * density).toInt()
            leftMargin = margin
            topMargin = margin
        })

        channelFullscreenPrevOrientation = requestedOrientation
        content.addView(layer, android.widget.FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.MATCH_PARENT
        ))
        channelFullscreenLayer = layer

        requestedOrientation =
            android.content.pm.ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
        if (android.os.Build.VERSION.SDK_INT >= 28) {
            window.attributes = window.attributes.apply {
                layoutInDisplayCutoutMode =
                    android.view.WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
            }
        }
        androidx.core.view.WindowInsetsControllerCompat(window, window.decorView).apply {
            systemBarsBehavior =
                androidx.core.view.WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            hide(androidx.core.view.WindowInsetsCompat.Type.systemBars())
        }
    }

    /** Restores the same player to its original tile. Returns true if it consumed Back. */
    private fun closeChannelFullscreen(): Boolean {
        val layer = channelFullscreenLayer ?: return false
        val player = channelFullscreenPlayer
        val tile = channelFullscreenTile
        val params = channelFullscreenParams

        channelFullscreenLayer = null
        channelFullscreenTile = null
        channelFullscreenPlayer = null
        channelFullscreenParams = null

        layer.removeAllViews()
        (layer.parent as? ViewGroup)?.removeView(layer)
        if (player != null && tile != null) {
            player.resizeMode =
                androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FILL
            tile.addView(player, 0, params)
        }

        requestedOrientation = channelFullscreenPrevOrientation
        if (android.os.Build.VERSION.SDK_INT >= 28) {
            window.attributes = window.attributes.apply {
                layoutInDisplayCutoutMode =
                    android.view.WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_DEFAULT
            }
        }
        androidx.core.view.WindowInsetsControllerCompat(window, window.decorView)
            .show(androidx.core.view.WindowInsetsCompat.Type.systemBars())
        return true
    }

    private fun buildRtspUrl(
        host: String, port: Int, user: String, pass: String,
        channel: Int, sub: Boolean, pathOverride: String? = null, brand: String = "Genel RTSP"
    ): String {
        val path = pathOverride?.takeIf { it.isNotBlank() }?.let {
            if (it.startsWith("/")) it else "/$it"
        } ?: when (brand) {
            "Dahua / Imou" -> "/cam/realmonitor?channel=$channel&subtype=${if (sub) 1 else 0}"
            "Hikvision / HiLook" -> "/Streaming/Channels/${channel * 100 + if (sub) 2 else 1}"
            "XMEye / iCSee" -> "/user=${Uri.encode(user)}_password=${Uri.encode(pass)}_channel=${channel}_stream=${if (sub) 1 else 0}.sdp?real_stream"
            "V380 / Macrovideo" -> "/live/ch00_${if (sub) 1 else 0}"
            "Uniview" -> "/media/video$channel/stream${if (sub) 2 else 1}"
            "Reolink" -> "/h264Preview_${channel.toString().padStart(2, '0')}_${if (sub) "sub" else "main"}"
            "Axis" -> "/axis-media/media.amp?camera=$channel"
            "TP-Link Tapo" -> if (sub) "/stream2" else "/stream1"
            "Foscam" -> if (sub) "/videoSub" else "/videoMain"
            "Vivotek" -> "/live.sdp"
            "Hanwha / Wisenet", "Bosch", "Panasonic", "Milesight", "Tiandy", "TVT" -> "/"
            "Genel RTSP" -> "/cam/realmonitor?channel=$channel&subtype=${if (sub) 1 else 0}"
            else -> "/cam/realmonitor?channel=$channel&subtype=${if (sub) 1 else 0}"
        }
        return "rtsp://${Uri.encode(user)}:${Uri.encode(pass)}@$host:$port$path"
    }

    private fun releaseMultiPlayers() {
        closeChannelFullscreen()
        multiPlayers.forEach { (view, exo) ->
            view.player = null
            exo.release()
        }
        multiPlayers.clear()
        if (::multiCameraGrid.isInitialized) {
            multiCameraGrid.removeAllViews()
            multiCameraGrid.visibility = View.GONE
        }
        if (::playerView.isInitialized) playerView.visibility = View.VISIBLE
        if (::multiViewBtn.isInitialized) { multiViewBtn.text = "Çoklu canlı görüntüle (en fazla 9)"; multiViewBtn.visibility = View.VISIBLE }
    }

    private fun isP2p() = modeGroup.checkedRadioButtonId == modeP2p.id

    private fun updateModeUi() {
        val p2p = isP2p()
        serialInput.visibility = if (p2p) View.VISIBLE else View.GONE
        relayCheck.visibility = if (p2p) View.VISIBLE else View.GONE
        hostInput.visibility = if (p2p) View.GONE else View.VISIBLE
        portInput.visibility = if (p2p) View.GONE else View.VISIBLE
        rtspPathInput.visibility = if (p2p) View.GONE else View.VISIBLE
        dvripTestBtn.visibility = if (p2p) View.GONE else View.VISIBLE
    }

    private fun savedActiveProfile(): CameraProfile? =
        activeProfileId?.let { id -> cameraRepository.all().firstOrNull { it.id == id } }

    private fun decodeSavedChannels(json: String): List<DahuaChannelDiscovery.Channel> = runCatching {
        val array = org.json.JSONArray(json)
        (0 until array.length()).mapNotNull { i ->
            val item = array.optJSONObject(i) ?: return@mapNotNull null
            val n = item.optInt("number", 0)
            if (n < 1) null else DahuaChannelDiscovery.Channel(n, item.optString("name", "Kanal $n"))
        }
    }.getOrDefault(emptyList())

    private fun encodeChannels(channels: List<DahuaChannelDiscovery.Channel>): String =
        org.json.JSONArray().apply { channels.forEach { put(org.json.JSONObject().put("number", it.number).put("name", it.name)) } }.toString()

    // P2P_SPEED_RELIABILITY_V2
    private fun startPlayback() {
        deferredP2pStop?.let(handler::removeCallbacks)
        deferredP2pStop = null
        val p2p = isP2p()
        val serial = serialInput.text.toString().trim().uppercase()
        val host = hostInput.text.toString().trim()
        val port = portInput.text.toString().trim().toIntOrNull() ?: 554
        val rtspPath = rtspPathInput.text.toString().trim()
        val channel = channelInput.text.toString().trim().toIntOrNull() ?: 1
        val user = userInput.text.toString().trim()
        val pass = passInput.text.toString()
        val sub = subCheck.isChecked
        val relay = relayCheck.isChecked

        if (user.isEmpty() || (p2p && pass.isEmpty()) || (p2p && serial.isEmpty()) || (!p2p && host.isEmpty())) {
            statusView.text = if (p2p) "Durum: Seri no, kullanici adi ve sifre gerekli"
            else "Durum: IP, kullanici adi ve sifre gerekli"
            return
        }

        prefs.edit()
            .putString("mode", if (p2p) "p2p" else "direct")
            .putString("serial", serial).putBoolean("relay", relay)
            .putString("host", host).putString("port", port.toString())
            .putString("rtsp_path", rtspPath)
            .putString("channel", channel.toString()).putString("user", user)
            .putBoolean("sub", sub).apply()
        CredentialStore.save(this, pass)

        connectBtn.text = "Durdur"

        val savedProfile = savedActiveProfile()
        val cachedChannels = savedProfile?.let { decodeSavedChannels(it.channelsJson) }.orEmpty()
        if (cachedChannels.isNotEmpty()) discoveredDahuaChannels = cachedChannels
        if (!p2p) {
            if (cachedChannels.isNotEmpty()) {
                startDahuaChannelGrid(host, port, user, pass, cachedChannels, sub, rtspPath, p2p = false)
                Thread { runCatching { DahuaChannelDiscovery.fetch(host, savedProfile?.httpPort ?: 80, user, pass) }
                    .getOrNull()?.takeIf { it.isNotEmpty() }?.let { fresh ->
                        cameraRepository.upsert(savedProfile?.copy(channelsJson = encodeChannels(fresh)) ?: return@Thread)
                    } }.start()
            } else discoverDahuaChannels(host, savedProfile?.httpPort ?: 80, user, pass) {
                startDahuaChannelGrid(host, port, user, pass, discoveredDahuaChannels, sub, rtspPath, p2p = false)
            }
            return
        }

        if (savedProfile?.brand.equals("XMEye", true)) {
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
        val cachedP2p = savedProfile?.takeIf { it.isP2p }
        val savedType = cachedP2p?.p2pType ?: 1
        val savedMode = cachedP2p?.p2pMode ?: if (relay) 1 else 0
        val savedApp = cachedP2p?.p2pApp?.takeIf { it.isNotBlank() }
        val count = cachedChannels.size.coerceIn(1, 9).takeIf { cachedChannels.isNotEmpty() } ?: 9
        // Re-entering a saved camera must not reuse RTSP forwarders from the
        // previous detail session. startTunnel -> P2pTunnel.start() stops the
        // previous process and opens a fresh set of local RTSP listeners.
        startTunnel(serial, user, pass, savedMode == 1, savedMode == 2, savedType, rtspPortCount = count, app = savedApp, reconnect = true) {
            if (cachedChannels.isNotEmpty()) {
                startDahuaChannelGrid("127.0.0.1", P2pTunnel.LOCAL_PORT, user, pass, cachedChannels, sub, p2p = true)
            } else discoverDahuaChannels("127.0.0.1", 18080, user, pass) {
                startDahuaChannelGrid("127.0.0.1", P2pTunnel.LOCAL_PORT, user, pass, discoveredDahuaChannels, sub, p2p = true)
            }
        }
    }

    private fun discoverDahuaChannels(host: String, httpPort: Int, username: String, password: String, done: () -> Unit) {
        statusView.text = "Cihaz kanalları otomatik okunuyor..."
        Thread {
            val discovery = runCatching { DahuaChannelDiscovery.fetch(host, httpPort, username, password) }
            val channels = discovery.getOrDefault(emptyList())
            discoveredDahuaChannels = channels
            if (channels.isNotEmpty()) activeProfileId?.let { id ->
                cameraRepository.all().firstOrNull { it.id == id }?.let { profile ->
                    cameraRepository.upsert(profile.copy(channelsJson = encodeChannels(channels)))
                }
            }
            handler.post {
                if (channels.isNotEmpty()) {
                    val labels = channels.map { "Kanal ${it.number} - ${it.name}" }
                    channelSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item, labels)
                    channelSpinner.setSelection(0)
                    channelInput.setText(channels.first().number.toString())
                    statusView.text = "Otomatik bulundu: ${channels.size} kanal — ${channels.joinToString { it.name }}"
                } else {
                    channelSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item, listOf("Kanal 1 (kayıt cihazı listesi alınamadı)"))
                    channelInput.setText("1")
                    statusView.text = "Kanal listesi okunamadı: ${discovery.exceptionOrNull()?.message ?: "yanıt boş veya kanal adı bulunamadı"}. 1. kanal deneniyor."
                }
                done()
            }
        }.start()
    }

    /** Tuneli acar, hazir olunca onReady'yi cagirir. Dogrudan P2P olmazsa bir kez role ile dener. */
    private fun startTunnel(serial: String, username: String, password: String, relay: Boolean, tcpRelay: Boolean, deviceType: Int, portRetry: Int = 0, rtspPortCount: Int = 9, app: String? = null, reconnect: Boolean = false, onReady: () -> Unit) {
        p2pActive = true
        statusView.text = when {
            deviceType == 0 -> "Durum: Eski tip Dahua P2P baglaniyor..."
            tcpRelay -> "Durum: P2P TCP relay baglaniyor..."
            relay -> "Durum: P2P UDP relay baglaniyor..."
            else -> "Durum: P2P dogrudan baglaniyor..."
        }
        if (!P2pTunnel.start(this@MainActivity, serial, username, password, relay, tcpRelay, deviceType, rtspPortCount, app, reconnect)) {
            p2pActive = false
            statusView.text = "Hata: P2P tuneli baslatilamadi"
            connectBtn.text = "Baglan"
            return
        }

        val startedAt = System.currentTimeMillis()
        val poll = object : Runnable {
            override fun run() {
                if (!p2pActive) return
                when (P2pTunnel.status()) {
                    P2pTunnel.STATUS_READY -> {
                        activeProfileId?.let { id -> cameraRepository.all().firstOrNull { it.id == id }?.let { profile ->
                            val winner = P2pTunnel.detectedAppProfile()
                            cameraRepository.upsert(profile.copy(
                                p2pType = deviceType,
                                p2pMode = if (tcpRelay) 2 else if (relay) 1 else 0,
                                p2pApp = winner.ifBlank { profile.p2pApp }
                            ))
                        } }
                        onReady()
                        watchTunnel()
                    }
                    P2pTunnel.STATUS_ERROR -> {
                        val err = P2pTunnel.lastError()
                        if (err.contains("gerekli portlar eksik", ignoreCase = true) && portRetry < 2) {
                            startTunnel(serial, username, password, relay, tcpRelay, deviceType, portRetry + 1, rtspPortCount, app, reconnect, onReady)
                            return
                        }
                        // HTTP 403 is an authorization failure at the Easy4ip service/device.
                        // Switching to relay cannot repair missing channel authorization.
                        val authorizationDenied = err.contains("HTTP 403", ignoreCase = true) ||
                            err.contains("yetkilendirme", ignoreCase = true)
                        val legacyTypeNeeded = deviceType == 1 && !p2pLegacyTypeRetried &&
                            (err.contains("randsalt", ignoreCase = true) ||
                             err.contains("Info field", ignoreCase = true) ||
                             err.contains("device info probe", ignoreCase = true) ||
                             err.contains("404", ignoreCase = true) ||
                             err.contains("Not Found", ignoreCase = true))
                        if (legacyTypeNeeded) {
                            // Older Dahua DVR/XVR/NVR firmware may use the legacy Type-0
                            // channel handshake. A channel-endpoint 404 is a protocol
                            // negotiation failure candidate, not proof the recorder is absent.
                            p2pLegacyTypeRetried = true
                            startTunnel(serial, username, password, false, false, 0, rtspPortCount = rtspPortCount, app = app, reconnect = reconnect, onReady = onReady)
                        } else if (!authorizationDenied && !relay && !tcpRelay && !p2pRelayRetried) {
                            p2pRelayRetried = true
                            startTunnel(serial, username, password, true, false, deviceType, rtspPortCount = rtspPortCount, app = app, reconnect = reconnect, onReady = onReady)
                        } else if (!authorizationDenied && relay && !tcpRelay && !p2pTcpRelayRetried) {
                            p2pTcpRelayRetried = true
                            startTunnel(serial, username, password, false, true, deviceType, rtspPortCount = rtspPortCount, app = app, reconnect = reconnect, onReady = onReady)
                        } else {
                            failP2p("P2P baglantisi kurulamadi: $err")
                        }
                    }
                    else -> {
                        if (System.currentTimeMillis() - startedAt > 30_000) {
                            failP2p("P2P zaman asimi. Seri numarasini ve kameranin internete bagli oldugunu kontrol edin.")
                        } else {
                            handler.postDelayed(this, 300)
                        }
                    }
                }
            }
        }
        handler.postDelayed(poll, 300)
    }

    /** Yayin sirasinda tunelin dusup dusmedigini izler. */
    private fun watchTunnel() {
        val watch = object : Runnable {
            override fun run() {
                if (!p2pActive) return
                if (P2pTunnel.status() == P2pTunnel.STATUS_ERROR) {
                    failP2p("P2P tuneli koptu: ${P2pTunnel.lastError()}")
                } else {
                    handler.postDelayed(this, 1000)
                }
            }
        }
        handler.postDelayed(watch, 1000)
    }

    private fun failP2p(message: String) {
        stopPlayback(keepStatus = true)
        statusView.text = "Hata: $message"
    }

    private fun playRtsp(
        host: String, port: Int, user: String, pass: String,
        channel: Int, sub: Boolean, pathOverride: String? = null
    ) {
        // An explicit path supports common Hikvision/HiLook and vendor-specific RTSP layouts.
        // Empty path retains the original Dahua/Imou URL template.
        val url = buildRtspUrl(host, port, user, pass, channel, sub, pathOverride, brandSpinner.selectedItem?.toString() ?: "Genel RTSP")

        val exo = ExoPlayer.Builder(this).build()
        exo.addListener(object : Player.Listener {
            override fun onPlaybackStateChanged(state: Int) {
                statusView.text = when (state) {
                    Player.STATE_BUFFERING -> "Durum: Tamponlaniyor..."
                    Player.STATE_READY -> "Durum: Canli yayin"
                    Player.STATE_ENDED -> "Durum: Yayin bitti"
                    else -> statusView.text
                }
            }

            override fun onPlayerError(error: PlaybackException) {
                val causeText = generateSequence(error as Throwable?) { it.cause }
                    .take(5)
                    .map { it.javaClass.simpleName + (it.message?.takeIf { message -> message.isNotBlank() }?.let { message -> ": $message" } ?: "") }
                    .distinct()
                    .joinToString(" <- ")
                statusView.text = "RTSP hata: ${error.errorCodeName}\n${causeText.ifBlank { error.errorCodeName }}"
                stopPlayback(keepStatus = true)
            }
        })

        val source = RtspMediaSource.Factory()
            .setForceUseRtpTcp(true)
            .createMediaSource(MediaItem.fromUri(url))

        playerView.player = exo
        exo.setMediaSource(source)
        exo.playWhenReady = true
        exo.prepare()
        player = exo

        statusView.text = "Durum: Baglaniyor..."
        connectBtn.text = "Durdur"
    }

    private fun stopPlayback(keepStatus: Boolean = false) {
        val activeXmeye = xmeyeConnection
        if (activeXmeye != null) {
            activeXmeye.stop()
            (activeXmeye.parent as? ViewGroup)?.removeView(activeXmeye)
            xmeyeConnection = null
            playerView.visibility = View.VISIBLE
        }
        handler.removeCallbacksAndMessages(null)
        p2pActive = false
        playerView.player = null
        player?.release()
        player = null
        releaseMultiPlayers()
        connectBtn.text = "Baglan"
        if (P2pTunnel.status() == P2pTunnel.STATUS_READY) {
            deferredP2pStop?.let(handler::removeCallbacks)
            deferredP2pStop = Runnable { P2pTunnel.stop(); deferredP2pStop = null }
            handler.postDelayed(deferredP2pStop!!, 5 * 60 * 1000L)
        } else P2pTunnel.stop()
        if (!keepStatus) statusView.text = "Durum: Baglanti kapali"
    }

    override fun onStop() {
        super.onStop()
        stopPlayback()
        if (P2pTunnel.status() == P2pTunnel.STATUS_READY) {
            deferredP2pStop?.let(handler::removeCallbacks)
            deferredP2pStop = Runnable { P2pTunnel.stop(); deferredP2pStop = null }
            handler.postDelayed(deferredP2pStop!!, 2 * 60 * 1000L)
        }
    }

    override fun onDestroy() {
        deferredP2pStop?.let(handler::removeCallbacks)
        P2pTunnel.stop()
        super.onDestroy()
    }

    override fun onContentChanged() {
        super.onContentChanged()
        BulutVisualSystem.apply(this)
    }
}

// P2P_FINISH_AND_BOTTOM_NAV_V1

// CAMERA_VIEWER_ASPECT_RATIO_FIX_V1

// CHANNEL_TILE_FULLSCREEN_V1

// CAMERA_PLAYER_FILL_MODE_V1

// P2P_RTSP_REENTRY_RECOVERY_V1

// CAMERA_DETAIL_NAVIGATION_ACCESS_V1

// OTA_PERMISSION_FLOW_FIX_V3

// SETTINGS_VERSION_LABEL_ONLY_V1

// GENERIC_RTSP_UDP_FALLBACK_V1
