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

import android.content.Context
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.InputType
import android.view.View
import android.graphics.Color
// bulut:video-begin (video bolgelerinin ham cizimi icin)
import android.graphics.drawable.GradientDrawable
// bulut:video-end
import android.view.ViewGroup
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.ImageView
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
    private val updateNotificationPermission = registerForActivityResult(
        androidx.activity.result.contract.ActivityResultContracts.RequestPermission()
    ) {
        setUpdateBusy(false)
        val apk = File(cacheDir, "bulut-kamera-update.apk")
        if (apk.isFile) installDownloadedUpdate(apk)
        else setUpdateStatus("İndirilen güncelleme dosyası bulunamadı. Yeniden güncelleme kontrolü yap.")
    }
    private lateinit var connectBtn: Button
    private lateinit var dvripTestBtn: Button
    private lateinit var discoverBtn: Button
    private lateinit var saveCameraBtn: Button
    private lateinit var multiViewBtn: Button
    private lateinit var multiCameraGrid: GridLayout
    private lateinit var cameraNameInput: EditText
    private lateinit var brandSpinner: Spinner
    private lateinit var channelSpinner: Spinner
    private var cameraSearchQuery = ""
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
    private var xmeyeResumeId: String? = null
    private var pendingXmeyeSnapshot: android.graphics.Bitmap? = null
    private var xmeyeSnapshotPending = false
    private var deferredP2pStop: Runnable? = null
    private var p2pRelayRetried = false
    private var p2pTcpRelayRetried = false
    private var p2pLegacyTypeRetried = false
    private var dahuaRouteGeneration = 0L
    private var confirmedRouteGeneration = -1L
    private var pendingDahuaRoute: DahuaRoute? = null
    private var cachedRouteFallback: (() -> Unit)? = null
    private var routeAuthorizationDenied = false
    private val failedDahuaPorts = mutableSetOf<Int>()
    private val handler = Handler(Looper.getMainLooper())
    private val prefs by lazy { getSharedPreferences("kamera", Context.MODE_PRIVATE) }
    private var playbackMuted = true
    private var tunnelReconnectAttempts = 0
    private fun defaultSubStream(saved: Boolean): Boolean =
        when (prefs.getString("setting_quality", "profile")) {
            "hd" -> false
            "sd" -> true
            else -> saved
        }
    private fun autoReconnect() = prefs.getBoolean("setting_reconnect", true)
    private fun preferredColumns(automatic: Int): Int =
        prefs.getString("setting_columns", "auto")?.toIntOrNull()?.takeIf { it == 2 || it == 4 } ?: automatic
    private fun applyKeepScreenOn() {
        val liveDetail = ::detailOverlay.isInitialized && detailOverlay.visibility == View.VISIBLE
        if (liveDetail && prefs.getBoolean("setting_keep_screen", true)) {
            window.addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        } else {
            window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        }
    }
    private val qrScanLauncher = registerForActivityResult(ScanContract()) { result ->
        val contents = result.contents?.trim().orEmpty()
        if (contents.isNotBlank()) {
            handleQrCameraCode(contents)
        } else if (Build.VERSION.SDK_INT >= 23 && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            BulutUi.dialog(this)
                .setMessage("QR kodu taramak için kamera izni gerekli. İzin vererek tekrar deneyebilirsin.")
                .setPositiveButton("Tekrar dene") { _, _ -> startQrCameraScan() }
                .setNegativeButton("Vazgeç", null).show()
        }
    }


    private var xmeyeQrGeneration = 0

    private fun handleQrCameraCode(raw: String) {
        val generation = ++xmeyeQrGeneration
        val context = applicationContext
        Thread {
            val parsed = runCatching { QrCameraParser.parse(raw, context) }.getOrElse { QrCamera.Unknown(raw) }
            runOnUiThread {
                if (generation == xmeyeQrGeneration && !isFinishing && !isDestroyed) handleParsedQr(raw, parsed)
            }
        }.start()
    }

    private fun handleParsedQr(raw: String, parsed: QrCamera) {
        when (parsed) {
            is QrCamera.DahuaSerial -> {
                if (parsed.isLocal && !parsed.host.isNullOrBlank()) {
                    showAddCameraIpScreen(parsed.host)
                } else {
                    showAddCameraP2pScreen(
                        initialSerial = parsed.serial, initialName = parsed.serial,
                        initialUser = parsed.username.ifBlank { "admin" },
                        initialPassword = parsed.password, autoConnect = true,
                        initialAppProfile = when (parsed.appProfileHint) {
                            DahuaQrPayloadDecoder.AppProfileHint.DMSS -> "dmss"
                            DahuaQrPayloadDecoder.AppProfileHint.SMARTPSS -> "smartpss"
                            DahuaQrPayloadDecoder.AppProfileHint.UNKNOWN -> null
                        }
                    )
                }
            }
            is QrCamera.DahuaPayload -> {
                val payload = parsed.payload
                if (payload.kind == DahuaQrPayloadDecoder.Kind.LOCAL_DEVICE && !payload.host.isNullOrBlank()) {
                    showAddCameraIpScreen(payload.host)
                    return
                }
                val title = when (payload.kind) {
                    DahuaQrPayloadDecoder.Kind.DEVICE_ID -> "Dahua cihaz kimliği QR kodu"
                    DahuaQrPayloadDecoder.Kind.DEVICE_SHARE -> "Dahua cihaz paylaşım QR kodu"
                    DahuaQrPayloadDecoder.Kind.TEMP_PASSWORD -> "Dahua geçici parola QR kodu"
                    DahuaQrPayloadDecoder.Kind.LOCAL_DEVICE -> "Dahua yerel cihaz QR kodu"
                    DahuaQrPayloadDecoder.Kind.CLOUD_DEVICE -> "Dahua bulut cihaz QR kodu"
                    else -> "Dahua QR kodu"
                }
                BulutUi.dialog(this)
                    .setTitle(title)
                    .setMessage(buildString {
                        append("QR türü tanındı. ")
                        if (!payload.serial.isNullOrBlank()) append("Seri numarası bulundu: ${payload.serial}. ")
                        if (!payload.deviceId.isNullOrBlank()) append("Cihaz kimliği bulundu: ${payload.deviceId}. ")
                        if (!payload.deviceType.isNullOrBlank()) append("Cihaz türü: ${payload.deviceType}. ")
                        if (payload.kind == DahuaQrPayloadDecoder.Kind.DEVICE_SHARE) {
                            append("Paylaşım verisi bulundu ancak DMSS'e özel şifreli paylaşım içeriği bu APK'den güvenilir biçimde çözülemiyor. ")
                        } else if (payload.kind == DahuaQrPayloadDecoder.Kind.TEMP_PASSWORD) {
                            append("Geçici parola alanı algılandı; bunun cihaz yönetici parolası olduğu doğrulanmadığından otomatik girişte kullanılmadı. ")
                        }
                        if (payload.serial.isNullOrBlank()) {
                            append("Bu QR kodunda kullanılabilir seri numarası bulunamadı. Cihazı seri numarası ve giriş bilgileriyle elle ekleyebilirsin.")
                        } else {
                            append("Seri numarası ve cihaz kullanıcı adı/şifresiyle ekleyebilirsin.")
                        }
                    })
                    .setPositiveButton(if (payload.serial.isNullOrBlank()) "Elle ekle" else "Seri numarasıyla ekle") { _, _ ->
                        if (!payload.serial.isNullOrBlank()) {
                            showAddCameraP2pScreen(
                                initialSerial = payload.serial,
                                initialName = payload.serial,
                                initialUser = payload.username?.ifBlank { "admin" } ?: "admin",
                                initialPassword = payload.password.orEmpty(),
                                autoConnect = true,
                                initialAppProfile = when (payload.appProfileHint) {
                                    DahuaQrPayloadDecoder.AppProfileHint.DMSS -> "dmss"
                                    DahuaQrPayloadDecoder.AppProfileHint.SMARTPSS -> "smartpss"
                                    DahuaQrPayloadDecoder.AppProfileHint.UNKNOWN -> null
                                }
                            )
                        } else {
                            showAddCameraP2pScreen()
                        }
                    }
                    .setNegativeButton("Kapat", null).show()
            }
            is QrCamera.Rtsp -> addRtspCameraFromQr(parsed)
            is QrCamera.Xmeye -> showAddXmeyeScreen(parsed)
            is QrCamera.XmeyeShareError -> BulutUi.dialog(this)
                .setTitle("XMEye paylaşımı okunamadı")
                .setMessage("Geçerli bir paylaşım kodu ile tekrar dene veya cihazın kendi UID ve giriş bilgileriyle ekle.")
                .setPositiveButton("UID ile ekle") { _, _ -> showAddXmeyeScreen() }
                .setNegativeButton("Kapat", null).show()
            is QrCamera.Did -> {
                val vendor = parsed.vendor
                if (vendor == "Dahua") {
                    showAddCameraP2pScreen(initialSerial = parsed.did, initialName = parsed.name ?: parsed.did,
                        initialUser = "admin", autoConnect = false, initialAppProfile = "dmss")
                } else if (vendor == "XMEye") {
                    showAddXmeyeScreen(initialUid = parsed.did)
                } else if (vendor == "V380") {
                    showAddV380Screen(parsed.did)
                } else {
                    val dialog = BulutUi.dialog(this)
                        .setTitle(if (vendor == null) "P2P cihaz kimliği tanındı" else "$vendor cihaz kimliği tanındı")
                        .setMessage("Okunan cihaz kimliği: ${parsed.did}\n\n" +
                            if (vendor == null) "Üretici kesin belirlenemedi. XMEye/iCSee cihazıysa UID ile elle ekleyebilirsin."
                            else "Bu üreticinin bağlantı motoru uygulamada bulunmadığından kimliği yalnızca kopyalayabilirsin.")
                        .setPositiveButton("UID kopyala") { _, _ ->
                            val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                            clipboard.setPrimaryClip(android.content.ClipData.newPlainText("UID", parsed.did))
                        }
                        .setNegativeButton("Kapat", null)
                    if (vendor == null) dialog.setNeutralButton("XMEye ile ekle") { _, _ ->
                        showAddXmeyeScreen(initialUid = parsed.did)
                    }
                    dialog.show()
                }
            }
            is QrCamera.HikvisionSerial -> {
                val message = buildString {
                    append("Seri numarası: ${parsed.serial}")
                    if (!parsed.verificationCode.isNullOrBlank()) append("\\nDoğrulama kodu: ${parsed.verificationCode}")
                    append("\\n\\nBu kimlik otomatik bağlantı için yeterli değil; cihazın yerel IP/SDK bilgileri veya üreticinin yetkili bağlantı akışı gerekir.")
                }
                BulutUi.dialog(this).setTitle("${parsed.manufacturer} cihaz QR kodu")
                    .setMessage(message)
                    .setPositiveButton("Seri numarasını kopyala") { _, _ ->
                        val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                        clipboard.setPrimaryClip(android.content.ClipData.newPlainText("Seri numarası", parsed.serial))
                    }
                    .setNegativeButton("Kapat", null).show()
            }
            is QrCamera.ShareCode -> BulutUi.dialog(this)
                .setTitle("${parsed.provider} paylaşım kodu")
                .setMessage("Paylaşım kodu tanındı. Bu kodun şifreli paylaşım protokolü uygulamada doğrulanmadığı için otomatik bağlantı kurulmadı. Kodu kopyalayıp üreticinin uygulamasında kullanabilirsin.\\n\\nKod: ${parsed.code}")
                .setPositiveButton("Kodu kopyala") { _, _ ->
                    val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                    clipboard.setPrimaryClip(android.content.ClipData.newPlainText("Paylaşım kodu", parsed.code))
                }
                .setNegativeButton("Kapat", null).show()
            is QrCamera.HikvisionLocal -> BulutUi.dialog(this)
                .setTitle("Hikvision yerel cihazları")
                .setItems(parsed.devices.map { "${it.name} — ${it.host} (SDK portu ${it.sdkPort})" }.toTypedArray()) { _, index ->
                    val device = parsed.devices[index]
                    showAddCameraIpScreen(device.host, "Hikvision / HiLook", device.name)
                }
                .setNegativeButton("Kapat", null).show()
            is QrCamera.ProtectedUid -> BulutUi.dialog(this)
                .setTitle("${parsed.vendor} korumalı QR kodu")
                .setMessage("QR biçimi tanındı ancak korumalı içerikten doğrulanmış UID elde edilemedi. Üreticinin yetkili paylaşım veya cihaz etiketi QR kodunu kullan.")
                .setPositiveButton("Kapat", null).show()
            QrCamera.AmbiguousUid -> BulutUi.dialog(this)
                .setTitle("Birden fazla cihaz kimliği")
                .setMessage("QR içindeki kimlikler tek bir cihaz olarak doğrulanamadı. Her cihazı kendi etiketi veya UID bilgisiyle ayrı ekle.")
                .setPositiveButton("Kapat", null).show()
            is QrCamera.Wifi -> {
                BulutUi.dialog(this)
                    .setTitle("Wi-Fi kurulum QR kodu")
                    .setMessage("Ağ adı: ${parsed.ssid}\nGüvenlik: ${parsed.security}\n\nBu bir kamera görüntü/cihaz kimliği QR kodu değil; kablosuz ağ kurulum bilgisidir.")
                    .setPositiveButton("Tamam", null).show()
            }
            is QrCamera.Unknown -> {
                BulutUi.dialog(this)
                    .setTitle("QR içeriği tanınamadı")
                    .setMessage("Bu QR kodunda desteklenen ve doğrulanabilen bir cihaz kimliği bulunamadı. Tanınmayan içerik yerel SDK'ye gönderilmedi.")
                    .setPositiveButton("İçeriği kopyala") { _, _ ->
                        val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                        clipboard.setPrimaryClip(android.content.ClipData.newPlainText("QR içeriği", raw))
                    }
                    .setNegativeButton("Kapat", null).show()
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
            val password = BulutUi.input(this, "Kamera şifresi").apply {
                inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
            }
            BulutUi.dialog(this)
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

    private val cameraRepository by lazy { CameraRepository(this) }

    private lateinit var emptyHomeView: View
    private lateinit var detailOverlay: FrameLayout
    private lateinit var mainNavBar: LinearLayout
    private var cameraTab = 0
    private lateinit var favoritesCards: LinearLayout
    private lateinit var emptyFavoritesView: View
    private var updateStatusView: TextView? = null
    private lateinit var detailStateValue: TextView
    private lateinit var detailQualityGlyph: TextView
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
    private lateinit var detailXmeyePtzValue: TextView
    private lateinit var detailXmeyeRouteValue: TextView
    private lateinit var detailXmeyeDiagnostics: View
    private lateinit var detailXmeyePtzButton: View
    private lateinit var detailExpandButton: TextView
    private lateinit var detailLiveIndicator: TextView
    private var detailCameraId: String = ""
    private val detailLiveHandler = android.os.Handler(android.os.Looper.getMainLooper())
    private val detailLivePoll = object : Runnable {
        override fun run() {
            if (!::detailLiveIndicator.isInitialized || !::detailOverlay.isInitialized || detailOverlay.visibility != View.VISIBLE) return
            val active = xmeyeConnection?.isStreamStarted == true || (player?.isPlaying == true) || multiPlayers.any { it.second.isPlaying }
            detailLiveIndicator.text = if (active) "● CANLI" else if (xmeyeConnection?.isConnecting == true) "● BAĞLANIYOR" else "● ÇEVRİMDIŞI"
            BulutUi.setLiveColor(detailLiveIndicator, active)
            if (active) captureLastCameraPreview()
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

    private fun setUpdateStatus(message: String) {
        if (::statusView.isInitialized) statusView.text = message
        updateStatusView?.text = message
    }

    private var updateInProgress = false
    private var settingsUpdateButton: View? = null

    private fun setUpdateBusy(busy: Boolean) {
        updateInProgress = busy
        updateBtn.isEnabled = !busy
        settingsUpdateButton?.isEnabled = !busy
    }

    private fun checkForAppUpdate() {
        if (updateInProgress || updatePermissionRequestPending) return
        setUpdateBusy(true)
        setUpdateStatus("Güncelleme kontrol ediliyor...")
        Thread {
            try {
                var fetched: JSONObject? = null
                var lastError: Exception? = null
                for (attempt in 0..1) {
                    try {
                        val connection = (URL("https://api.github.com/repos/Viozey1/KAMERA/releases/latest").openConnection() as HttpURLConnection).apply {
                            connectTimeout = 5000
                            readTimeout = 7000
                            useCaches = false
                            setRequestProperty("Accept", "application/vnd.github+json")
                            setRequestProperty("User-Agent", "BulutKamera-Android")
                        }
                        try {
                            val code = connection.responseCode
                            if (code != 200) throw java.io.IOException("GitHub HTTP $code")
                            fetched = JSONObject(connection.inputStream.bufferedReader().use { it.readText() })
                            break
                        } finally { connection.disconnect() }
                    } catch (e: Exception) {
                        lastError = e
                        if (attempt == 0) {
                            runOnUiThread { setUpdateStatus("Bağlantı yeniden deneniyor...") }
                            Thread.sleep(500)
                        }
                    }
                }
                val release = fetched ?: throw lastError ?: java.io.IOException("GitHub yanıt vermedi")
                val tag = release.optString("tag_name")
                val latestBuild = tag.substringAfterLast("-").toIntOrNull() ?: throw IllegalStateException("Geçersiz sürüm bilgisi")
                val currentBuild = packageManager.getPackageInfo(packageName, 0).versionCode
                if (latestBuild <= currentBuild) {
                    runOnUiThread {
                        setUpdateBusy(false)
                        setUpdateStatus("Uygulama güncel. (Derleme $currentBuild)")
                    }
                    return@Thread
                }
                val assets = release.optJSONArray("assets") ?: throw IllegalStateException("Güncelleme dosyası bulunamadı")
                var fullAsset: JSONObject? = null
                var deltaAsset: JSONObject? = null
                val deltaName = "Bulut-Kamera-delta-$currentBuild-to-$latestBuild.bkdelta"
                for (i in 0 until assets.length()) {
                    val asset = assets.getJSONObject(i)
                    val name = asset.optString("name")
                    if (name == deltaName) deltaAsset = asset
                    if (name == "Bulut-Kamera-1.5-bk-$latestBuild.apk" ||
                        (fullAsset == null && (name == "app-debug.apk" || name == "bulut-kamera.apk"))) {
                        fullAsset = asset
                    }
                }
                val full = fullAsset ?: throw IllegalStateException("Yeni APK yayınında dosya bulunamadı")
                val apkFile = File(cacheDir, "bulut-kamera-update.apk")
                val partial = File(cacheDir, "bulut-kamera-update.part")
                val deltaFile = File(cacheDir, "bulut-kamera-update.bkdelta")
                apkFile.delete()
                partial.delete()
                deltaFile.delete()
                try {
                    var reconstructed = false
                    val delta = deltaAsset
                    val fullSize = full.optLong("size")
                    if (delta != null && delta.optLong("size") in 1L until fullSize &&
                        applicationInfo.splitSourceDirs.isNullOrEmpty()) {
                        try {
                            runOnUiThread { setUpdateStatus("Delta güncelleme indiriliyor...") }
                            downloadUpdateAsset(delta, deltaFile, "Delta güncelleme")
                            runOnUiThread { setUpdateStatus("Yeni APK oluşturuluyor ve doğrulanıyor...") }
                            DeltaApk.apply(File(applicationInfo.sourceDir), deltaFile, partial, fullSize)
                            verifyUpdateAsset(full, partial)
                            reconstructed = true
                        } catch (e: Exception) {
                            android.util.Log.w("DeltaUpdate", "Delta unavailable; downloading full APK", e)
                            partial.delete()
                            runOnUiThread { setUpdateStatus("Delta uygulanamadı; tam APK indiriliyor...") }
                        }
                    }
                    if (!reconstructed) {
                        runOnUiThread { setUpdateStatus("Yeni sürüm $latestBuild bulundu. Tam APK indiriliyor...") }
                        downloadUpdateAsset(full, partial, "Güncelleme")
                    }
                    if (!partial.renameTo(apkFile)) throw java.io.IOException("APK kaydedilemedi")
                } finally {
                    partial.delete()
                    deltaFile.delete()
                }
                runOnUiThread {
                    setUpdateBusy(false)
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
                        prepareUpdateInstallation(apkFile)
                    }
                }
            } catch (e: Exception) {
                runOnUiThread {
                    setUpdateBusy(false)
                    setUpdateStatus("Güncelleme kontrolü başarısız: ${e.message ?: e.javaClass.simpleName}")
                }
            }
        }.start()
    }

    private fun verifyUpdateAsset(asset: JSONObject, file: File) {
        val size = asset.optLong("size")
        if (file.length() <= 0 || (size > 0 && file.length() != size))
            throw java.io.IOException("Güncelleme boyutu eşleşmiyor")
        val digest = asset.optString("digest")
        if (digest.startsWith("sha256:") &&
            !DeltaApk.sha256(file).equals(digest.substringAfter(":"), ignoreCase = true))
            throw java.io.IOException("Güncelleme SHA-256 doğrulaması başarısız")
    }

    private fun downloadUpdateAsset(asset: JSONObject, output: File, label: String) {
        val url = URL(asset.optString("browser_download_url"))
        if (url.protocol != "https" || url.host != "github.com" ||
            !url.path.startsWith("/Viozey1/KAMERA/releases/download/"))
            throw java.io.IOException("Geçersiz güncelleme adresi")
        val expected = asset.optLong("size")
        val limit = 512L * 1024 * 1024
        if (expected <= 0 || expected > limit) throw java.io.IOException("Geçersiz dosya boyutu")
        val connection = url.openConnection() as HttpURLConnection
        try {
            connection.connectTimeout = 8000
            connection.readTimeout = 20000
            if (connection.responseCode != 200 || connection.url.protocol != "https")
                throw java.io.IOException("Güncelleme HTTP ${connection.responseCode}")
            var received = 0L
            var lastProgress = 0L
            connection.inputStream.use { input ->
                FileOutputStream(output).use { out ->
                    val buffer = ByteArray(65536)
                    while (true) {
                        val count = input.read(buffer)
                        if (count < 0) break
                        received += count
                        if (received > expected) throw java.io.IOException("Güncelleme dosyası fazla büyük")
                        out.write(buffer, 0, count)
                        val now = android.os.SystemClock.elapsedRealtime()
                        if (now - lastProgress >= 300L) {
                            lastProgress = now
                            runOnUiThread { setUpdateStatus("$label indiriliyor: %${received * 100 / expected}") }
                        }
                    }
                }
            }
            verifyUpdateAsset(asset, output)
        } finally { connection.disconnect() }
    }

    private fun prepareUpdateInstallation(apkFile: File) {
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED &&
            !prefs.getBoolean("update_restart_notification_asked", false)
        ) {
            // Optional fallback if Android blocks automatic reopening after replacement.
            prefs.edit().putBoolean("update_restart_notification_asked", true).apply()
            setUpdateBusy(true)
            setUpdateStatus("Güncelleme sonrası açma bildirimi için izin isteniyor. İzin vermesen de kurulum devam eder.")
            updateNotificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
            return
        }
        installDownloadedUpdate(apkFile)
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
            // A package replacement already starts a fresh process. Do not start a
            // second Activity and remove the splash/task if this callback reached us.
            setUpdateStatus("Güncelleme başarıyla yüklendi.")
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
        val resumeXmeye = xmeyeResumeId
        xmeyeResumeId = null
        if (resumeXmeye != null && resumeXmeye == activeProfileId && xmeyeConnection == null &&
            ::detailOverlay.isInitialized && detailOverlay.visibility == View.VISIBLE) startPlayback()
        applyKeepScreenOn()
        UpdateRestartReceiver.markOpened(this)
        if (updatePermissionRequestPending) {
            updatePermissionRequestPending = false
            val apk = pendingUpdateApk
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O || packageManager.canRequestPackageInstalls()) {
                if (apk != null && apk.isFile) {
                    pendingUpdateApk = null
                    setUpdateStatus("Yükleme izni verildi. Güncelleme kurulumu başlatılıyor...")
                    prepareUpdateInstallation(apk)
                } else {
                    setUpdateStatus("İndirilen güncelleme dosyası bulunamadı. Yeniden güncelleme kontrolü yap.")
                }
            } else {
                setUpdateStatus("Yükleme izni verilmedi. Bulut Kamera'nın uygulama yükleme iznini etkinleştir.")
            }
        }
    }

    override fun dispatchTouchEvent(event: android.view.MotionEvent): Boolean {
        if (event.actionMasked == android.view.MotionEvent.ACTION_DOWN) {
            val field = currentFocus as? EditText
            if (field != null) {
                val bounds = android.graphics.Rect()
                field.getGlobalVisibleRect(bounds)
                if (!bounds.contains(event.rawX.toInt(), event.rawY.toInt())) {
                    val content = findViewById<View>(android.R.id.content)
                    content.isFocusableInTouchMode = true
                    content.requestFocus()
                    field.clearFocus()
                    val keyboard = getSystemService(Context.INPUT_METHOD_SERVICE) as android.view.inputmethod.InputMethodManager
                    keyboard.hideSoftInputFromWindow(field.windowToken, 0)
                }
            }
        }
        return super.dispatchTouchEvent(event)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        val splashDeadline = android.os.SystemClock.uptimeMillis() + 1500L
        super.onCreate(savedInstanceState)
        if (android.os.Build.VERSION.SDK_INT >= 31) {
            (getSystemService(android.content.Context.UI_MODE_SERVICE) as android.app.UiModeManager)
                .setApplicationNightMode(android.app.UiModeManager.MODE_NIGHT_NO)
        }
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
            BulutUi.pad(this, 16f, 16f, 16f, 16f)
        }

        modeDirect = BulutUi.radio(this, "Dogrudan (IP / alan adi)").apply {
            id = View.generateViewId()
        }
        modeP2p = BulutUi.radio(this, "Bulut P2P (seri numarasi)").apply {
            id = View.generateViewId()
        }
        modeGroup = RadioGroup(this).apply {
            orientation = RadioGroup.VERTICAL
            addView(modeDirect)
            addView(modeP2p)
            check(if (prefs.getString("mode", "p2p") == "direct") modeDirect.id else modeP2p.id)
        }
        serialInput = BulutUi.input(this, "Kamera seri numarasi (SN)").apply {
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS
            setText(prefs.getString("serial", ""))
        }
        relayCheck = BulutUi.check(this, "Role modu (dogrudan P2P olmazsa)").apply {
            isChecked = prefs.getBoolean("relay", false)
        }
        hostInput = BulutUi.input(this, "Kamera IP / alan adi (orn. 192.168.1.64)").apply {
            setText(prefs.getString("host", ""))
        }
        portInput = BulutUi.input(this, "RTSP port (varsayilan 554)").apply {
            inputType = InputType.TYPE_CLASS_NUMBER
            setText(prefs.getString("port", "554"))
        }
        rtspPathInput = BulutUi.input(this, "RTSP yolu (Hikvision: /Streaming/Channels/101; V380: /live/ch00_0; boş = marka varsayılanı)").apply {
            inputType = InputType.TYPE_CLASS_TEXT
            setText(prefs.getString("rtsp_path", ""))
        }
        brandSpinner = Spinner(BulutUi.spinnerContext(this)).apply {
            adapter = ArrayAdapter(BulutUi.spinnerContext(this@MainActivity), android.R.layout.simple_spinner_dropdown_item, CAMERA_BRANDS)
        }
        cameraNameInput = BulutUi.input(this, "Kamera adı").apply {
        }
        channelSpinner = Spinner(BulutUi.spinnerContext(this)).apply {
            adapter = ArrayAdapter(BulutUi.spinnerContext(this@MainActivity), android.R.layout.simple_spinner_dropdown_item, listOf("Kanal 1"))
            onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
                override fun onNothingSelected(parent: android.widget.AdapterView<*>?) {}
                override fun onItemSelected(parent: android.widget.AdapterView<*>?, view: View?, position: Int, id: Long) {
                    if (::channelInput.isInitialized) channelInput.setText((position + 1).toString())
                }
            }
        }
        channelInput = BulutUi.input(this, "Otomatik kanal numarası").apply {
            visibility = View.GONE
            inputType = InputType.TYPE_CLASS_NUMBER
            setText(prefs.getString("channel", "1"))
        }
        userInput = BulutUi.input(this, "Kullanici adi").apply {
            setText(prefs.getString("user", "admin"))
        }
        passInput = BulutUi.input(this, "Sifre").apply {
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            setText(CredentialStore.read(this@MainActivity))
        }
        subCheck = BulutUi.check(this, "Alt akis (daha akici)").apply {
            isChecked = prefs.getBoolean("sub", true)
        }
        discoverBtn = BulutUi.button(this, "ONVIF cihazlarını tara")
        saveCameraBtn = BulutUi.button(this, "Kamerayı kaydet")
        multiViewBtn = BulutUi.button(this, "Çoklu canlı görüntüle (en fazla 9)")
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
        updateBtn = BulutUi.button(this, "Güncellemeleri kontrol et", onClick = { checkForAppUpdate() })
        connectBtn = BulutUi.button(this, "Baglan")
        dvripTestBtn = BulutUi.button(this, "XMEye / iCSee DVRIP girisini test et")
        statusView = BulutUi.label(this, "Durum: Hazir")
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
            BulutUi.pad(this, 22f, 18f, 0f, 8f)
            addView(BulutUi.label(this@MainActivity, "MONİTÖR MERKEZİ", size = 15f, color = BulutTokens.accentText, bold = true, letterSpacing = 0.12f))
        }
        root.addView(cameraSectionHeader, root.indexOfChild(savedCamerasView))
        val cameraSearch = BulutUi.cameraSearch(this) { query ->
            cameraSearchQuery = query
            renderSavedCameras()
        }
        root.addView(cameraSearch, root.indexOfChild(savedCamerasView), LinearLayout.LayoutParams(-1, -2).apply {
            marginStart = BulutUi.dpi(this@MainActivity, 14f)
            marginEnd = BulutUi.dpi(this@MainActivity, 14f)
            topMargin = BulutUi.dpi(this@MainActivity, 4f)
            bottomMargin = BulutUi.dpi(this@MainActivity, 4f)
        })

        modeGroup.setOnCheckedChangeListener { _, _ -> updateModeUi() }
        updateModeUi()

        val density = resources.displayMetrics.density
        BulutUi.systemBars(window)
        window.statusBarColor = BulutTokens.surface
        window.navigationBarColor = BulutTokens.surfaceAlt
        androidx.core.view.WindowInsetsControllerCompat(window, window.decorView).apply {
            isAppearanceLightStatusBars = true
            isAppearanceLightNavigationBars = true
        }
        val screen = BulutUi.mainScreen(this)
        BulutUi.pad(root, 22f, 18f, 22f, 110f)
        BulutUi.clearBackground(root)
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = android.view.Gravity.CENTER_VERTICAL
            addView(BulutUi.logo(this@MainActivity), LinearLayout.LayoutParams((64*density).toInt(), (44*density).toInt()))
            val labels = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.VERTICAL; BulutUi.pad(this, 12f, 0f, 0f, 0f) }
            labels.addView(BulutUi.label(this@MainActivity, "Bulut Kamera", size = 21f, bold = true))
            labels.addView(BulutUi.label(this@MainActivity, "AKILLI GÖZETİM MERKEZİ", size = 10f, color = BulutTokens.accentSoft, letterSpacing = 0.10f))
            addView(labels)
        }
        (updateBtn.parent as? ViewGroup)?.removeView(updateBtn)
        updateBtn.text = "⋮"
        updateBtn.minWidth = (42*density).toInt()
        updateBtn.setOnClickListener {
            PopupMenu(this@MainActivity, updateBtn).apply {
                menu.add("Güncellemeleri kontrol et")
                setOnMenuItemClickListener { checkForAppUpdate(); true }
                show()
            }
        }
        updateBtn.visibility = View.GONE
        BulutUi.pad(root, 0f, 0f, 0f, 0f)
        screen.addView(header, FrameLayout.LayoutParams(-1, (54*density).toInt(), android.view.Gravity.TOP).apply {
            leftMargin=(22*density).toInt(); rightMargin=(22*density).toInt(); topMargin=(18*density).toInt()
        })
        val homeScroll = ScrollView(this).apply {
            BulutUi.clearBackground(this)
            isVerticalScrollBarEnabled = false
            overScrollMode = View.OVER_SCROLL_NEVER
            addView(root)
        }
        screen.addView(homeScroll, FrameLayout.LayoutParams(-1,-1).apply {
            topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt(); rightMargin=(10*density).toInt()
        })
        val scrollThumb = BulutUi.scrollThumb(this).apply { elevation=5f*density }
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
            addView(BulutUi.logo(this@MainActivity), LinearLayout.LayoutParams((100*density).toInt(), (64*density).toInt()).apply { bottomMargin=(16*density).toInt() })
            addView(BulutUi.label(this@MainActivity, "Henüz kamera eklenmedi", size = 18f, bold = true, gravity = android.view.Gravity.CENTER))
            addView(BulutUi.label(this@MainActivity, "Kameralarını eklemek için sağ alttaki + düğmesine dokun.", size = 14f, padL = 18f, padT = 8f, padR = 18f, gravity = android.view.Gravity.CENTER))
        }
        screen.addView(emptyHomeView, FrameLayout.LayoutParams((270*density).toInt(),-2,android.view.Gravity.CENTER).apply { topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt() })
        val favoritesScreen = FrameLayout(this).apply { visibility = View.GONE }
        favoritesCards = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val favoritesScroll = ScrollView(this).apply {
            isVerticalScrollBarEnabled = false
            addView(LinearLayout(this@MainActivity).apply {
                orientation = LinearLayout.VERTICAL
                addView(BulutUi.label(this@MainActivity, "Favoriler", size = 20f, bold = true,
                    padL = 14f, padT = 20f, padB = 8f))
                addView(favoritesCards, LinearLayout.LayoutParams(-1, -2))
            })
        }
        favoritesScreen.addView(favoritesScroll, FrameLayout.LayoutParams(-1, -1))
        emptyFavoritesView = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = android.view.Gravity.CENTER
            addView(BulutUi.logo(this@MainActivity), LinearLayout.LayoutParams((100*density).toInt(), (64*density).toInt()).apply { bottomMargin=(16*density).toInt() })
            addView(BulutUi.label(this@MainActivity, "Henüz favori kamera yok", size = 18f, bold = true, gravity = android.view.Gravity.CENTER))
        }
        favoritesScreen.addView(emptyFavoritesView, FrameLayout.LayoutParams((270*density).toInt(), -2, android.view.Gravity.CENTER))
        screen.addView(favoritesScreen, FrameLayout.LayoutParams(-1, -1).apply {
            topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt()
        })
        val fab = BulutUi.fab(this, size = 46f).apply { elevation = 10f * density }
        fab.setOnClickListener { showBulutAddMenu(fab) }
        val size=(72*density).toInt()
        screen.addView(fab,FrameLayout.LayoutParams(size,size,android.view.Gravity.BOTTOM or android.view.Gravity.END).apply {
            val m=(22*density).toInt(); setMargins(m,m,(22*density).toInt(),(26*density).toInt())
        })
        // Bulut floating bottom navigation
        val settingsPanel = ScrollView(this).apply {
            visibility = View.GONE
            isFillViewport = true
            addView(buildSettingsContent(), FrameLayout.LayoutParams(-1, -2))
        }
        screen.addView(settingsPanel, FrameLayout.LayoutParams(-1,-1).apply {
            leftMargin=(18*density).toInt(); rightMargin=(18*density).toInt()
            topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt()
        })
        mainNavBar = BulutUi.navBar(this)
        fun navItem(iconText:String, label:String, selected:Boolean, action:()->Unit): LinearLayout =
            BulutUi.navItem(this, iconText, label, selected, action)
        lateinit var homeNav: LinearLayout
        lateinit var favoritesNav: LinearLayout
        lateinit var settingsNav: LinearLayout
        fun selectNav(tab: Int) {
            if (::detailOverlay.isInitialized && detailOverlay.visibility == View.VISIBLE) {
                closeCameraDetail()
            }
            cameraTab = tab
            BulutUi.setNavSelected(homeNav, tab == 0)
            BulutUi.setNavSelected(favoritesNav, tab == 1)
            BulutUi.setNavSelected(settingsNav, tab == 2)
            homeScroll.visibility = if (tab == 0) View.VISIBLE else View.GONE
            favoritesScreen.visibility = if (tab == 1) View.VISIBLE else View.GONE
            scrollThumb.visibility = if (tab == 0) View.VISIBLE else View.GONE
            settingsPanel.visibility = if (tab == 2) View.VISIBLE else View.GONE
            fab.visibility = if (tab == 0) View.VISIBLE else View.GONE
            renderSavedCameras()
            homeScroll.scrollTo(0, 0)
        }
        homeNav=navItem("⌂","Ev",true) { selectNav(0) }
        favoritesNav=navItem("★","Favoriler",false) { selectNav(1) }
        settingsNav=navItem("⚙","Ayarlar",false) { selectNav(2) }
        mainNavBar.addView(homeNav,LinearLayout.LayoutParams(0,-1,1f))
        mainNavBar.addView(favoritesNav,LinearLayout.LayoutParams(0,-1,1f))
        mainNavBar.addView(settingsNav,LinearLayout.LayoutParams(0,-1,1f))
        screen.addView(mainNavBar,FrameLayout.LayoutParams((300*density).toInt(),(66*density).toInt(),android.view.Gravity.BOTTOM or android.view.Gravity.CENTER_HORIZONTAL).apply {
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
        if (savedInstanceState == null || intent.action == UpdateRestartReceiver.ACTION_REOPEN) {
            // Keep the existing launch splash visible until the first frame is allowed.
            screen.viewTreeObserver.addOnPreDrawListener(object : android.view.ViewTreeObserver.OnPreDrawListener {
                override fun onPreDraw(): Boolean {
                    if (android.os.SystemClock.uptimeMillis() < splashDeadline) return false
                    screen.viewTreeObserver.removeOnPreDrawListener(this)
                    return true
                }
            })
        }
        handlePackageInstallerResult(intent)
        cameraRepository.all().forEach { getSharedPreferences("bulut_live",0).edit().putBoolean(it.id,false).apply() }
        renderSavedCameras()

        saveCameraBtn.setOnClickListener { saveCameraProfile() }
        multiViewBtn.setOnClickListener {
            if (multiPlayers.isNotEmpty()) stopPlayback()
            else showMultiPlaybackChoice()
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
                        BulutUi.dialog(this@MainActivity)
                            .setTitle("${devices.size} kamera bulundu")
                            .setItems(devices.toTypedArray()) { _, index ->
                                showAddCameraIpScreen(devices[index])
                            }
                            .setNegativeButton("Kapat", null)
                            .show()
                    }
                    error != null -> BulutUi.dialog(this@MainActivity)
                        .setTitle("Wi-Fi taraması başarısız")
                        .setMessage(error)
                        .setPositiveButton("Tamam", null)
                        .show()
                    else -> BulutUi.dialog(this@MainActivity)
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
        val panel = BulutUi.card(this, padH = 20f, padV = 20f, radius = 28f)
        panel.addView(BulutUi.label(this, "Kamera ekle", size = 20f, padL = 1.5f, padR = 1.5f, padB = 10f))
        fun menuButton(label: String, detail: String, action: () -> Unit) {
            val item = BulutUi.card(this, clickable = true, padH = 20f, padV = 10f).apply {
                isFocusable = true
                setOnClickListener { d.dismiss(); action() }
            }
            item.addView(BulutUi.label(this, label, size = 17f))
            item.addView(BulutUi.label(this, detail, size = 12f, color = BulutTokens.textDim))
            val lp=LinearLayout.LayoutParams(-1,-2); lp.bottomMargin=pad/2; panel.addView(item,lp)
        }
        menuButton("Wi-Fi ağında kamera ara", "Aynı yerel ağa bağlı ONVIF kameraları bul") { discoverBtn.performClick() }
        menuButton("IP ile ekle", "Yerel ağ veya RTSP bağlantısı") { showAddCameraIpScreen() }
        menuButton("P2P ile ekle", "Seri numarasıyla uzaktan bağlantı") { showAddCameraP2pScreen() }
        menuButton("XMEye / iCSee ile ekle", "UID ile uzaktan bağlantı") { showAddXmeyeScreen() }
        menuButton("QR Kod ile Ekle", "Cihaz üzerindeki QR kodu tara") { startQrCameraScan() }
        menuButton("RTSP bağlantı testi", "IP kameranın RTSP yanıtını ve codec bilgisini ölç") { startActivity(android.content.Intent(this, RtspDiagnosticsActivity::class.java)) }
        menuButton("ONVIF PTZ kontrolü", "Destekleyen kameraları yön ve zoom ile yönet") { startActivity(android.content.Intent(this, OnvifPtzActivity::class.java)) }
        panel.addView(BulutUi.label(this, "Vazgeç", size = 14f, padT = 6.5f, gravity = android.view.Gravity.CENTER).apply { setOnClickListener { d.dismiss() } })
        d.setContentView(panel)
        d.window?.setBackgroundDrawableResource(android.R.color.transparent)
        d.show()
        d.window?.setBackgroundDrawableResource(android.R.color.transparent)
        d.window?.setLayout((resources.displayMetrics.widthPixels * 0.86f).toInt(), -2)
        d.window?.setGravity(android.view.Gravity.BOTTOM or android.view.Gravity.CENTER_HORIZONTAL)
        d.window?.attributes = d.window?.attributes?.apply { y=(18*resources.displayMetrics.density).toInt() }
    }

    private fun showAddXmeyeScreen(parsed: QrCamera.Xmeye? = null, initialUid: String = "") {
        val fields = android.widget.LinearLayout(this).apply {
            orientation = android.widget.LinearLayout.VERTICAL
            BulutUi.padPx(this, 24, 8, 24, 8)
        }
        fun field(label: String, value: String, secret: Boolean = false): android.widget.EditText {
            val edit = BulutUi.input(this, label).apply {
                setText(value)
                isSingleLine = true
                if (secret) inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
            }
            fields.addView(edit)
            return edit
        }
        val name = field("Kamera adı", "")
        val deviceId = field("Kayıt cihazı UID / seri numarası", parsed?.deviceId ?: initialUid)
        val username = field("Kamera kullanıcı adı", parsed?.username ?: "admin")
        val password = field("Kamera şifresi", parsed?.password.orEmpty(), true)
        val dialog = BulutUi.dialog(this)
            .setTitle(if (parsed == null) "XMEye / iCSee ekle" else "XMEye QR kodu çözüldü")
            .setMessage(if (parsed == null)
                "Cihazın kendi UID ve kullanıcı bilgilerini gir. Uygulama hesabı gerekmez. Şifre yalnızca cihazda gerçekten boşsa boş bırakılabilir."
                else "Cihaz bilgileri çözüldü; paylaşım süresi doğrulanmadı. Yalnızca erişim iznin olan cihazı ekle.")
            .setView(fields)
            .setPositiveButton("Ekle", null)
            .setNegativeButton("Kapat", null)
            .create()
        dialog.setOnShowListener {
            dialog.getButton(android.app.AlertDialog.BUTTON_POSITIVE).setOnClickListener {
                val uid = deviceId.text.toString().trim()
                val login = username.text.toString().trim()
                val secret = password.text.toString()
                if (uid.length !in 5..64 || uid.any { !it.isLetterOrDigit() && it !in "-_." } || login.isBlank()) {
                    android.widget.Toast.makeText(this, "Geçerli UID ve kamera kullanıcı adı gerekli.", android.widget.Toast.LENGTH_LONG).show()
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
                        name = name.text.toString().trim().ifBlank { uid },
                        brand = "XMEye",
                        host = "XMEye-P2P",
                        username = login,
                        isP2p = true,
                        serialNumber = uid,
                        deviceUserId = parsed?.userId.orEmpty(),
                        deviceType = parsed?.deviceType ?: 0
                    )
                }.getOrElse {
                    android.widget.Toast.makeText(this, "Cihaz profili oluşturulamadı: ${it.message}", android.widget.Toast.LENGTH_LONG).show()
                    return@setOnClickListener
                }
                runCatching { cameraRepository.upsert(profile, secret) }
                    .onSuccess {
                        dialog.dismiss()
                        renderSavedCameras()
                        statusView.text = "XMEye cihazı kaydedildi. Canlı görüntüyü açarak bağlantıyı kontrol edin."
                        android.widget.Toast.makeText(this, "XMEye cihazı eklendi.", android.widget.Toast.LENGTH_SHORT).show()
                    }
                    .onFailure {
                        android.widget.Toast.makeText(this, "Kayıt başarısız: ${it.message}", android.widget.Toast.LENGTH_LONG).show()
                    }
            }
        }
        dialog.show()
    }

    private fun showAddV380Screen(initialUid: String = "") {
        val fields = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            BulutUi.padPx(this, 24, 8, 24, 8)
        }
        fun field(label: String, initial: String = "", secret: Boolean = false): EditText {
            return BulutUi.input(this, label).apply {
                setText(initial)
                isSingleLine = true
                if (secret) inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
                fields.addView(this)
            }
        }
        val name = field("Kamera adı")
        val uid = field("V380 UID", initialUid)
        val host = field("Yerel IP (bulut için boş bırak)")
        val port = field("V380 portu", "8800")
        val username = field("Kamera kullanıcı adı", "admin")
        val password = field("Kamera şifresi", secret = true)
        val dialog = BulutUi.dialog(this).setTitle("V380 kamera ekle")
            .setMessage("UID ile bulut veya yerel ağ bağlantısı. Yalnızca erişim yetkin olan cihazın giriş bilgilerini kullan.")
            .setView(fields).setPositiveButton("Kaydet", null).setNegativeButton("İptal", null).create()
        dialog.setOnShowListener {
            dialog.getButton(android.app.AlertDialog.BUTTON_POSITIVE).setOnClickListener {
                val config = runCatching {
                    V380Stream.Config(uid.text.toString().trim(), host.text.toString().trim().ifBlank { V380Stream.CLOUD_HOST },
                        port.text.toString().toInt(), username.text.toString().trim(), password.text.toString())
                }.getOrElse {
                    android.widget.Toast.makeText(this, "UID, adres, port ve cihaz giriş bilgilerini kontrol et.", android.widget.Toast.LENGTH_LONG).show()
                    return@setOnClickListener
                }
                if (cameraRepository.all().any { it.brand == "V380" && it.isP2p && it.serialNumber.toLongOrNull() == config.uid.toLongOrNull() }) {
                    android.widget.Toast.makeText(this, "Bu V380 kamera zaten kayıtlı.", android.widget.Toast.LENGTH_SHORT).show()
                    return@setOnClickListener
                }
                val profile = CameraProfile(id = java.util.UUID.randomUUID().toString(),
                    name = name.text.toString().trim().ifBlank { config.uid }, brand = "V380",
                    host = config.host, rtspPort = config.port, username = config.username, isP2p = true,
                    serialNumber = config.uid)
                runCatching { cameraRepository.upsert(profile, config.password) }.onSuccess {
                    dialog.dismiss()
                    renderSavedCameras()
                    statusView.text = "V380 kamera kaydedildi."
                }.onFailure {
                    android.widget.Toast.makeText(this, "Kamera kaydedilemedi.", android.widget.Toast.LENGTH_SHORT).show()
                }
            }
        }
        dialog.show()
    }

    private fun showAddCameraScreen() {
        BulutUi.dialog(this)
            .setTitle("Kamera türünü seç")
            .setItems(arrayOf("IP ile ekle", "P2P ile ekle", "XMEye / iCSee ile ekle", "V380 ile ekle")) { _, which ->
                when (which) {
                    0 -> showAddCameraIpScreen()
                    1 -> showAddCameraP2pScreen()
                    2 -> showAddXmeyeScreen()
                    3 -> showAddV380Screen()
                }
            }
            .setNegativeButton("İptal", null)
            .show()
    }

    private fun showAddCameraIpScreen(initialHost: String = "", initialBrand: String = "Dahua / Imou", initialName: String = "") {
        val d=Dialog(this); val pad=(22*resources.displayMetrics.density).toInt()
        val box=BulutUi.card(this, padH = 22f, padV = 22f, radius = 26f)
        box.addView(BulutUi.label(this, "IP kamera ekle", size = 24f))
        val name=BulutUi.input(this, "Cihaz adı").apply { setText(initialName) }
        val brand=Spinner(BulutUi.spinnerContext(this)).apply {
            adapter=ArrayAdapter(BulutUi.spinnerContext(this@MainActivity), android.R.layout.simple_spinner_dropdown_item, CAMERA_BRANDS)
            setSelection(CAMERA_BRANDS.indexOf(initialBrand).coerceAtLeast(0))
        }
        val host=BulutUi.input(this, "IP adresi veya alan adı").apply { setText(initialHost); inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS }
        val port=BulutUi.input(this, "RTSP portu").apply { setText("554"); inputType=InputType.TYPE_CLASS_NUMBER }
        val httpPortField=BulutUi.input(this, "HTTP portu (ONVIF / kanal keşfi)").apply { setText("80"); inputType=InputType.TYPE_CLASS_NUMBER }
        val path=BulutUi.input(this, "RTSP yolu (boş = marka varsayılanı)").apply { }
        val channel=BulutUi.input(this, "Kanal").apply { setText("1"); inputType=InputType.TYPE_CLASS_NUMBER }
        val user=BulutUi.input(this, "Kullanıcı adı").apply { setText("admin") }
        val pass=BulutUi.input(this, "Şifre").apply { inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }
        val sub=BulutUi.check(this, "Alt akışı kullan")
        listOf(name,brand,host,port,httpPortField,path,channel,user,pass,sub).forEach { box.addView(it) }
        val info=BulutUi.label(this, "Kamera aynı ağdaysa yerel IP adresini girebilirsin.", padT = 22f, padB = 22f)
        box.addView(info)
        val save=BulutUi.button(this, "Kaydet", autoTopMargin = false)
        box.addView(save, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin=(10 * resources.displayMetrics.density).toInt() })
        val cancel=BulutUi.button(this, "Vazgeç", autoTopMargin = false, onClick = { d.dismiss() })
        box.addView(cancel, LinearLayout.LayoutParams(-1, -2).apply { topMargin=(2 * resources.displayMetrics.density).toInt() })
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
                val nameInput=BulutUi.input(this, "Kamera adı").apply { }
                BulutUi.dialog(this).setTitle("Cihaz adı zorunlu")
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
        autoConnect: Boolean = false,
        initialAppProfile: String? = null
    ) {
        val d=Dialog(this); val pad=(22*resources.displayMetrics.density).toInt()
        var addingP2p = false
        d.setOnDismissListener {
            if (addingP2p) {
                addingP2p = false
                DahuaTunnelManager.stop()
            }
        }
        val box=BulutUi.card(this, padH = 22f, padV = 22f, radius = 26f)
        box.addView(BulutUi.label(this, "Yeni kamera ekle", size = 24f))
        val name=BulutUi.input(this, "Cihaz adı").apply { if(initialSerial.isNotBlank()) setText(initialSerial) }
        val sn=BulutUi.input(this, "Seri numarası (SN)").apply { inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS; if(initialSerial.isNotBlank()) { setText(initialSerial); isEnabled=false } }
        val user=BulutUi.input(this, "Kullanıcı adı").apply { setText(initialUser.ifBlank { "admin" }) }
        val pass=BulutUi.input(this, "Şifre").apply { setText(initialPassword); inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }
        val relay=BulutUi.check(this, "P2P relay kullan")
        listOf(name,sn,user,pass,relay).forEach { box.addView(it) }
        val info=BulutUi.label(this, "Bağlantı ve giriş doğrulanmadan cihaz kaydedilmez.", padT = 22f, padB = 22f)
        box.addView(info)
        val add=BulutUi.button(this, "Bağlan ve ekle", autoTopMargin = false)
        box.addView(add, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin=(10 * resources.displayMetrics.density).toInt() })
        val cancel=BulutUi.button(this, "Vazgeç", autoTopMargin = false, onClick = { d.dismiss() })
        box.addView(cancel, LinearLayout.LayoutParams(-1, -2).apply { topMargin=(2 * resources.displayMetrics.density).toInt() })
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
                if(!DahuaTunnelManager.available(this)){ add.isEnabled=true; add.text="Tekrar dene"; info.text="P2P motoru bu uygulamada bulunamadı."; return }
                var legacyTypeRetried=false
                var activeType=1
                var type1Error=""

                // A delayed stop from the previous camera must not close this new tunnel.
                deferredP2pStop?.let(handler::removeCallbacks)
                deferredP2pStop = null
                // QR app hints describe the scanner/source, not a guaranteed device handshake dialect.
                // Let dh-fwd negotiate all Dahua profiles instead of pinning --app to one.
                if(!DahuaTunnelManager.start(this,serial,u,pw,relay.isChecked,false,1)){
                    val firstError=dahuaP2pFailureDetails()
                    DahuaTunnelManager.stop()
                    add.isEnabled=true; add.text="Tekrar dene"; info.text="P2P motoru başlatılamadı: $firstError"; return
                }
                addingP2p = true
                var begin=android.os.SystemClock.elapsedRealtime()
                val poll=object:Runnable { override fun run() {
                    if (!addingP2p || !d.isShowing) return
                    when(DahuaTunnelManager.status()) {
                        DahuaTunnelManager.STATUS_READY -> Thread {
                            val result=runCatching {
                                val channels=DahuaChannelDiscovery.fetch("127.0.0.1",18080,u,pw, stopOnAuthorizationDenied = true)
                                if(channels.isEmpty()) error("Kanal listesi alınamadı; giriş doğrulanamadı.")
                                channels
                            }
                            runOnUiThread {
                                if (!addingP2p || !d.isShowing) return@runOnUiThread
                                val discoveryError = result.exceptionOrNull()
                                if (discoveryError != null) {
                                    // Preserve motor diagnostics before closing the dead loopback tunnel.
                                    val failure = dahuaP2pFailureDetails()
                                    val discoveryMessage = discoveryError.message.orEmpty()
                                    val denied = dahuaP2pAuthorizationDenied("$discoveryMessage\n$failure")
                                    val finalDetails = dahuaP2pFailureDetails()
                                    addingP2p = false
                                    DahuaTunnelManager.stop()
                                    add.isEnabled=true; add.text="Tekrar dene"
                                    info.text=if (denied || dahuaP2pAuthorizationDenied(finalDetails))
                                        dahuaP2pAuthorizationMessage("$discoveryMessage\n$finalDetails")
                                    else "Doğrulama başarısız: $discoveryMessage\n$finalDetails"
                                    return@runOnUiThread
                                }
                                val winningApp = DahuaTunnelManager.detectedAppProfile()
                                addingP2p = false
                                DahuaTunnelManager.stop()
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
                        DahuaTunnelManager.STATUS_ERROR -> {
                            val firstError=dahuaP2pFailureDetails()
                            if(activeType==1) type1Error=firstError
                            if(dahuaP2pAuthorizationDenied(firstError)){
                                addingP2p = false
                                DahuaTunnelManager.stop()
                                add.isEnabled=true; add.text="Tekrar dene"
                                info.text=dahuaP2pAuthorizationMessage(firstError)
                            } else if(activeType==1 && !legacyTypeRetried && dahuaP2pLegacyCompatible(firstError)){
                                legacyTypeRetried=true
                                DahuaTunnelManager.stop()
                                activeType=0
                                info.text="Type 1 başarısız: $firstError\nEski tip (Type 0) deneniyor..."
                                if(DahuaTunnelManager.start(this@MainActivity,serial,u,pw,relay.isChecked,false,0)){
                                    begin=android.os.SystemClock.elapsedRealtime()
                                    handler.postDelayed(this,300)
                                } else {
                                    addingP2p = false
                                    add.isEnabled=true; add.text="Tekrar dene"
                                    info.text="Type 1 ve Type 0 başarısız: ${DahuaTunnelManager.lastError()}\nType 1 ayrıntısı: $type1Error"
                                }
                            } else {
                                addingP2p = false
                                DahuaTunnelManager.stop()
                                add.isEnabled=true; add.text="Tekrar dene"
                                val type1Detail=if(activeType==0 && type1Error.isNotBlank()) "\nType 1 ayrıntısı: $type1Error" else ""
                                info.text="P2P hatası (Type $activeType): $firstError$type1Detail"
                            }
                        }
                        else -> {
                            val elapsed = android.os.SystemClock.elapsedRealtime() - begin
                            if(elapsed > (dahuaP2pTimeoutMs(activeType))) {
                                val details = dahuaP2pFailureDetails()
                                addingP2p = false
                                DahuaTunnelManager.stop()
                                add.isEnabled=true; add.text="Tekrar dene"
                                info.text=if (dahuaP2pAuthorizationDenied(details)) dahuaP2pAuthorizationMessage(details) else "P2P bağlantı zaman aşımı.\n" + details.ifBlank { "Motor henüz yanıt vermedi." }
                            } else {
                                info.text=dahuaP2pProgress(activeType, elapsed)
                                handler.postDelayed(this,300)
                            }
                        }
                    }
                } }
                handler.postDelayed(poll,300)
            }
            val entered=name.text.toString().trim()
            if(entered.isNotBlank()) connect(entered) else {
                val nameInput=BulutUi.input(this, "Kamera adı").apply { }
                BulutUi.dialog(this).setTitle("Cihaz adı zorunlu")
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
        val profiles = cameraRepository.all()
        if (::emptyHomeView.isInitialized) emptyHomeView.visibility = if (cameraTab == 0 && profiles.isEmpty()) View.VISIBLE else View.GONE
        val query = cameraSearchQuery.trim().lowercase(java.util.Locale("tr", "TR"))
        val matches = profiles.filter { it.name.lowercase(java.util.Locale("tr", "TR")).contains(query) ||
            it.name.contains(query, ignoreCase = true) }
        renderCameraGrid(savedCamerasView, matches)
        if (query.isNotEmpty() && matches.isEmpty()) {
            savedCamerasView.addView(BulutUi.label(this, "Kamera bulunamadı", size = 14f, color = BulutTokens.textDim))
        }
        if (::favoritesCards.isInitialized) {
            val favorites = profiles.filter { it.isFavorite }
            emptyFavoritesView.visibility = if (favorites.isEmpty()) View.VISIBLE else View.GONE
            renderCameraGrid(favoritesCards, favorites)
        }
    }

    private fun renderCameraGrid(target: LinearLayout, profiles: List<CameraProfile>) {
        target.removeAllViews()
        target.orientation = LinearLayout.VERTICAL
        BulutUi.pad(target, 14f, 8f, 14f, 18f)
        profiles.chunked(2).forEach { pair ->
            val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            pair.forEachIndexed { index, profile ->
                row.addView(buildCameraCard(profile), LinearLayout.LayoutParams(0, -2, 1f).apply {
                    if (index == 0) marginEnd = BulutUi.dpi(this@MainActivity, 8f)
                })
            }
            if (pair.size == 1) row.addView(View(this), LinearLayout.LayoutParams(0, 0, 1f))
            target.addView(row, LinearLayout.LayoutParams(-1, -2).apply {
                bottomMargin = BulutUi.dpi(this@MainActivity, 10f)
            })
        }
    }

    private fun buildCameraCard(profile: CameraProfile): View {
        val isConnected = getSharedPreferences("bulut_live", 0).getBoolean(profile.id, false)
        val channels = if (profile.isP2p) decodeSavedChannels(profile.channelsJson) else emptyList()
        val channelInfo = if (profile.isP2p) {
            channels.size.takeIf { it > 0 }?.let { "$it kanal" }
        } else {
            profile.channel.takeIf { it > 0 }?.let { "CH " + it.toString().padStart(2, '0') }
        }
        return BulutUi.cameraCard(
            ctx = this,
            name = profile.name,
            connectionType = if (profile.isP2p) "P2P" else "IP",
            channelInfo = channelInfo,
            isLive = isConnected,
            isFavorite = profile.isFavorite,
            previewBitmap = android.graphics.BitmapFactory.decodeFile(cameraPreviewFile(profile.id).absolutePath),
            onOpen = { openSavedCamera(profile) },
            onMore = { anchor ->
                BulutUi.cameraOptions(anchor, profile.isFavorite,
                    onFavorite = {
                        cameraRepository.setFavorite(profile.id, !profile.isFavorite)
                        renderSavedCameras()
                    },
                    onDelete = {
                        BulutUi.dialog(this@MainActivity)
                            .setTitle("Kamerayı sil")
                            .setMessage("${profile.name} kayıtlı kameralardan silinsin mi?")
                            .setNegativeButton("Vazgeç", null)
                            .setPositiveButton("Sil") { _, _ ->
                                cameraRepository.delete(profile.id)
                                cameraPreviewFile(profile.id).delete()
                                renderSavedCameras()
                            }.show()
                    })
            }
        )
    }

    private fun setLive(id: String, live: Boolean) {
        val prefs = getSharedPreferences("bulut_live", 0)
        if (prefs.getBoolean(id, false) == live) return
        prefs.edit().putBoolean(id, live).apply()
        if (::savedCamerasView.isInitialized) renderSavedCameras()
    }

    private fun buildSettingsContent(): LinearLayout {
        val content = BulutUi.card(this, padH = 12f, padV = 12f, padB = 12f, radius = 16f)
        fun add(view: View) {
            content.addView(view, LinearLayout.LayoutParams(-1, -2).apply {
                topMargin = BulutUi.dpi(this@MainActivity, 0f)
            })
        }
        fun section(title: String) {
            add(BulutUi.label(this, title, size = 12f, bold = true, color = BulutTokens.accentBlue, padT = 13f, padB = 4f))
        }
        fun action(title: String, value: String = "", callback: () -> Unit): BulutUi.SettingsRow =
            BulutUi.settingRow(this, title, value, callback).also { add(it); add(BulutUi.settingDivider(this)) }
        fun toggle(title: String, key: String, default: Boolean, onChange: () -> Unit = {}) {
            val check = BulutUi.settingToggle(this, title).apply {
                isChecked = prefs.getBoolean(key, default)
                setOnCheckedChangeListener { _, checked ->
                    prefs.edit().putBoolean(key, checked).apply()
                    onChange()
                }
            }
            add(check)
            add(BulutUi.settingDivider(this))
        }
        fun choice(title: String, key: String, default: String, choices: List<Pair<String, String>>) {
            fun selected(): Int = choices.indexOfFirst { it.first == prefs.getString(key, default) }
                .takeIf { it >= 0 } ?: 0
            lateinit var row: BulutUi.SettingsRow
            fun display(): String = choices[selected()].second
            row = action(title, display()) {
                BulutUi.dialog(this).setTitle(title)
                    .setSingleChoiceItems(choices.map { it.second }.toTypedArray(), selected()) { dialog, index ->
                        prefs.edit().putString(key, choices[index].first).apply()
                        row.setValue(display())
                        dialog.dismiss()
                    }.setNegativeButton("Vazgeç", null).show()
            }
        }

        add(BulutUi.label(this, "Ayarlar", size = 25f, bold = true))
        section("Görüntü ve yayın")
        choice("Varsayılan görüntü kalitesi", "setting_quality", "profile",
            listOf("profile" to "Kamera ayarı", "hd" to "HD", "sd" to "SD"))
        choice("Varsayılan kamera düzeni", "setting_columns", "auto",
            listOf("auto" to "Otomatik", "2" to "2 sütun", "4" to "4 sütun"))
        toggle("Otomatik yeniden bağlanma", "setting_reconnect", true)
        choice("Önizleme yenileme sıklığı", "setting_preview_seconds", "3",
            listOf("1" to "1 saniye", "3" to "3 saniye", "5" to "5 saniye", "10" to "10 saniye", "0" to "Kapalı"))
        toggle("Varsayılan kamera sesi (RTSP)", "setting_audio", false)
        section("Güvenlik")
        lateinit var pinRow: BulutUi.SettingsRow
        lateinit var biometricRow: BulutUi.SettingsRow
        fun refreshLockRows() {
            pinRow.setValue(if (BulutApplication.hasPin(this)) "Açık" else "Kapalı")
            biometricRow.setValue(if (BulutApplication.hasBiometric(this)) "Açık" else "Kapalı")
        }
        pinRow = action("PIN ile giriş") { BulutApplication.editPin(this) { refreshLockRows() } }
        biometricRow = action("Biyometrik kilit") { BulutApplication.editBiometric(this) { refreshLockRows() } }
        refreshLockRows()
        toggle("Son uygulamalarda görüntüyü gizle", "setting_hide_recents", false) {
            BulutApplication.applyPrivacy(this)
            if (Build.VERSION.SDK_INT < 33 && prefs.getBoolean("setting_hide_recents", false)) {
                BulutUi.dialog(this).setMessage("Android 12 ve daha eski sürümlerde bu ayar ekran görüntülerini ve ekran kaydını da engeller.")
                    .setPositiveButton("Tamam", null).show()
            }
        }
        section("Depolama ve veriler")
        action("Kamera yedeği oluştur / geri yükle") { startActivity(Intent(this, CameraBackupActivity::class.java)) }
        action("Önizlemeleri temizle") {
            BulutUi.dialog(this).setTitle("Önizlemeleri temizle")
                .setMessage("Yalnızca kaydedilmiş kamera küçük resimleri silinecek. Kameralar ve video kayıtları korunacak.")
                .setNegativeButton("Vazgeç", null)
                .setPositiveButton("Temizle") { _, _ ->
                    previewGeneration++
                    val directory = File(filesDir, "camera_previews")
                    val success = !directory.exists() || directory.deleteRecursively()
                    renderSavedCameras()
                    android.widget.Toast.makeText(this, if (success) "Önizlemeler temizlendi." else "Bazı önizlemeler silinemedi.", android.widget.Toast.LENGTH_SHORT).show()
                }.show()
        }
        action("Depolama kullanımı") { showStorageUsage() }
        section("Uygulama tercihleri")
        action("Tema", if (BulutTokens.dark) "Koyu" else "Açık") {
            BulutUi.dialog(this).setTitle("Tema")
                .setSingleChoiceItems(arrayOf("Açık", "Koyu"), if (BulutTokens.dark) 1 else 0) { dialog, index ->
                    val dark = index == 1
                    dialog.dismiss()
                    if (BulutTokens.dark != dark) {
                        prefs.edit().putString("setting_theme", if (dark) "dark" else "light").apply()
                        BulutTokens.dark = dark
                        recreate()
                    }
                }.setNegativeButton("Vazgeç", null).show()
        }
        toggle("Canlı görüntüde ekranı açık tut", "setting_keep_screen", true) { applyKeepScreenOn() }
        action("Bildirim ayarları") {
            val target = if (Build.VERSION.SDK_INT >= 26) {
                Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName)
            } else Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName"))
            runCatching { startActivity(target) }.onFailure {
                startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
            }
        }
        section("Sistem")
        settingsUpdateButton = action("Güncellemeleri kontrol et") { checkForAppUpdate() }
        updateStatusView = BulutUi.label(this, "Henüz güncelleme kontrolü yapılmadı", size = 13f, color = BulutTokens.textDim, padL = 4f, padT = 5f, padB = 5f).also { add(it) }
        action("Bağlantı tanılama") { startActivity(Intent(this, RtspDiagnosticsActivity::class.java)) }
        action("Otomatik bağlantı testi") {
            val profiles = cameraRepository.all()
            if (profiles.isEmpty()) {
                BulutUi.dialog(this).setMessage("Önce yetkili bir test kamerası ekleyin.").setPositiveButton("Tamam", null).show()
            } else BulutUi.dialog(this).setTitle("Test kamerasını seç")
                .setItems(profiles.map { it.name }.toTypedArray()) { _, index ->
                    val profile = profiles[index]
                    stopPlayback()
                    deferredP2pStop?.let(handler::removeCallbacks)
                    deferredP2pStop = null
                    DahuaTunnelManager.stop()
                    val target = if (profile.isP2p && profile.brand.equals("XMEye", true)) {
                        val cfg = XmeyeViewerLaunch.Session(profile.id, profile.name, profile.serialNumber,
                            profile.username, cameraRepository.readPassword(profile.id),
                            (profile.channel - 1).coerceIn(0, 63), decodeSavedChannels(profile.channelsJson).size,
                            profile.useSubStream, true, false, true, 0L, true)
                        XmeyeViewerLaunch.intent(this, cfg).setClass(this, NativeConnectionBenchmarkActivity::class.java)
                    } else Intent(this, ConnectionBenchmarkActivity::class.java).putExtra("benchmark.profile", profile.id)
                    startActivity(target)
                }.setNegativeButton("Vazgeç", null).show()
        }

        action("Uygulama hakkında") {
            val version = packageManager.getPackageInfo(packageName, 0).versionName.orEmpty()
            BulutUi.dialog(this).setTitle("Bulut Kamera")
                .setMessage("Sürüm: $version\nPaket: $packageName\nAndroid: ${Build.VERSION.RELEASE}\nKayıtlı kamera: ${cameraRepository.all().size}")
                .setPositiveButton("Tamam", null).show()
        }
        return content
    }

    private fun showStorageUsage() {
        val previewDirectory = File(filesDir, "camera_previews")
        fun bytes(dir: File?): Long = dir?.walkTopDown()?.filter { it.isFile }?.sumOf { it.length() } ?: 0L
        Thread {
            val previews = bytes(previewDirectory)
            val internal = bytes(filesDir)
            val cache = bytes(cacheDir)
            val external = bytes(getExternalFilesDir(null))
            fun formatted(value: Long) = android.text.format.Formatter.formatFileSize(this, value)
            val report = "Kamera önizlemeleri: ${formatted(previews)}\nDiğer dahili dosyalar: ${formatted((internal - previews).coerceAtLeast(0L))}\nÖnbellek: ${formatted(cache)}\nUygulamaya özel harici dosyalar: ${formatted(external)}\nToplam (bu alanlar): ${formatted(internal + cache + external)}\nOrtak galeri dosyaları, APK ve Android'in sistem verileri dahil değildir."
            runOnUiThread {
                if (!isFinishing && !isDestroyed) BulutUi.dialog(this).setTitle("Depolama kullanımı")
                    .setMessage(report).setPositiveButton("Tamam", null).show()
            }
        }.start()
    }

    private fun cameraPreviewFile(id: String): java.io.File {
        val dir = java.io.File(filesDir, "camera_previews").apply { mkdirs() }
        val key = java.security.MessageDigest.getInstance("SHA-256")
            .digest(id.toByteArray(Charsets.UTF_8)).joinToString("") { "%02x".format(it.toInt() and 255) }
        return java.io.File(dir, "$key.jpg")
    }

    private var previewGeneration = 0L
    private var previewCaptureInFlight = false
    private var previewLastCapture = 0L

    private fun captureLastCameraPreview() {
        val id = activeProfileId ?: return
        val generation = previewGeneration
        if (android.os.Build.VERSION.SDK_INT < 26 || previewCaptureInFlight ||
            !::detailViewer.isInitialized || !::detailOverlay.isInitialized ||
            detailOverlay.visibility != View.VISIBLE || detailViewer.width <= 0 || detailViewer.height <= 0 ||
            !hasWindowFocus()) return
        val now = android.os.SystemClock.elapsedRealtime()
        val interval = prefs.getString("setting_preview_seconds", "3")?.toLongOrNull() ?: 3L
        if (interval <= 0L || now - previewLastCapture < interval * 1000L) return
        if (Build.VERSION.SDK_INT < 33 && prefs.getBoolean("setting_hide_recents", false)) return
        val xmeye = xmeyeConnection
        if (xmeye != null) {
            previewCaptureInFlight = true
            previewLastCapture = now
            xmeye.captureFrame(320) { bitmap ->
                try {
                    if (bitmap != null && generation == previewGeneration && activeProfileId == id &&
                        xmeyeConnection === xmeye && cameraRepository.all().any { it.id == id }) {
                        val file = android.util.AtomicFile(cameraPreviewFile(id))
                        val output = file.startWrite()
                        try {
                            if (!bitmap.compress(android.graphics.Bitmap.CompressFormat.JPEG, 82, output)) {
                                throw java.io.IOException("Preview JPEG")
                            }
                            file.finishWrite(output)
                        } catch (_: Exception) { file.failWrite(output) }
                    }
                } catch (_: Exception) {
                    // A failed preview must not interrupt playback.
                } finally {
                    bitmap?.recycle()
                    previewCaptureInFlight = false
                }
            }
            return
        }
        val view = detailViewer
        val location = IntArray(2)
        view.getLocationInWindow(location)
        val rect = android.graphics.Rect(location[0], location[1], location[0] + view.width, location[1] + view.height)
        val bitmap = android.graphics.Bitmap.createBitmap(320, (320f * view.height / view.width).toInt().coerceIn(1, 320), android.graphics.Bitmap.Config.ARGB_8888)
        previewCaptureInFlight = true
        previewLastCapture = now
        val expand = detailExpandButton
        val previousAlpha = expand.alpha
        expand.alpha = 0f
        // Wait for the overlay-free frame to reach the window before copying.
        view.postOnAnimation {
            view.postOnAnimation capture@{
                try {
                    if (activeProfileId != id || !view.isShown) {
                        expand.alpha = previousAlpha
                        bitmap.recycle()
                        previewCaptureInFlight = false
                        return@capture
                    }
                    android.view.PixelCopy.request(window, rect, bitmap, { result ->
                        expand.alpha = previousAlpha
                try {
                    if (result == android.view.PixelCopy.SUCCESS && generation == previewGeneration && cameraRepository.all().any { it.id == id }) {
                        val file = android.util.AtomicFile(cameraPreviewFile(id))
                        val output = file.startWrite()
                        try {
                            if (!bitmap.compress(android.graphics.Bitmap.CompressFormat.JPEG, 82, output)) {
                                throw java.io.IOException("Preview JPEG")
                            }
                            file.finishWrite(output)
                        } catch (e: Exception) {
                            file.failWrite(output)
                        }
                        if (activeProfileId != id) renderSavedCameras()
                    }
                } catch (_: Exception) {
                    // A failed thumbnail must never interrupt camera playback.
                } finally {
                    bitmap.recycle()
                    previewCaptureInFlight = false
                }
            }, Handler(Looper.getMainLooper()))
                } catch (_: Exception) {
                    expand.alpha = previousAlpha
                    bitmap.recycle()
                    previewCaptureInFlight = false
                }
            }
        }
    }

    private fun markLive() {
        activeProfileId?.let { setLive(it, true) }
        if (::detailStateValue.isInitialized) detailStateValue.text = "Görüntü geliyor"
    }

    private fun openSavedCamera(profile: CameraProfile) {
        if (profile.isP2p && profile.brand.equals("XMEye", true)) {
            startXmeyePlayback(profile, cameraRepository.readPassword(profile.id), defaultSubStream(profile.useSubStream))
            return
        }
        cameraNameInput.setText(profile.name)
        userInput.setText(profile.username)
        passInput.setText(cameraRepository.readPassword(profile.id))
        subCheck.isChecked=defaultSubStream(profile.useSubStream)
        if (::detailQualityGlyph.isInitialized)
            detailQualityGlyph.text = if (profile.isP2p && !profile.brand.equals("XMEye", true) &&
                !profile.brand.equals("V380", true) && subCheck.isChecked) "SD" else "HD"
        playbackMuted = !prefs.getBoolean("setting_audio", false)
        tunnelReconnectAttempts = 0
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
        val showXmeyeInfo = profile.isP2p && profile.brand.equals("XMEye", true)
        detailXmeyeDiagnostics.visibility = if (showXmeyeInfo) View.VISIBLE else View.GONE
        detailXmeyePtzButton.visibility = if (showXmeyeInfo) View.VISIBLE else View.GONE
        listOf(detailXmeyePtzValue, detailXmeyeRouteValue).forEach {
            (it.parent as? View)?.visibility = if (showXmeyeInfo) View.VISIBLE else View.GONE
            it.text = "Sorgulanıyor"
        }
        playerView.resizeMode = androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FILL
        detailOverlay.visibility=View.VISIBLE
        applyKeepScreenOn()
        // The detail overlay is added after the home screen; keep the global
        // bottom navigation above it so its controls remain reachable.
        if (::mainNavBar.isInitialized) mainNavBar.bringToFront()
        detailLiveHandler.removeCallbacks(detailLivePoll)
        detailLiveHandler.post(detailLivePoll)
        activeProfileId=profile.id
        previewLastCapture = 0L
        setLive(profile.id,false)
        detailStateValue.text="Bağlanıyor"
        setDetailFullscreen(false)
        startPlayback()
    }

    // bulut:video-begin (kamera/video izleme alani; tema kapisi disi)
    private fun buildCameraDetailOverlay(screen: FrameLayout, root: LinearLayout) {
        val density=resources.displayMetrics.density
        fun dp(v:Int)=(v*density).toInt()
        listOf<View>(playerView,multiCameraGrid,statusView,connectBtn).forEach { view ->
            (view.parent as? ViewGroup)?.removeView(view)
        }
        playerView.layoutParams=FrameLayout.LayoutParams(-1,-1)
        multiCameraGrid.layoutParams=FrameLayout.LayoutParams(-1,-1)
        detailOverlay=BulutUi.mainScreen(this).apply {
            tag = "bulut-video-overlay"
            visibility=View.GONE
        }
        val body=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(dp(18),dp(12),dp(18),dp(12)) }
        detailBody=body
        detailHeader=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.CENTER_VERTICAL; setPadding(0,dp(3),0,dp(12)) }
        val back=BulutUi.chip(this, "‹", size = 31f, padH = 0f, padV = 0f, onClick = {
            if(detailFullscreen) setDetailFullscreen(false) else closeCameraDetail()
        })
        detailHeader.addView(back,LinearLayout.LayoutParams(dp(44),dp(44)))
        val titles=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(dp(12),0,0,0) }
        detailTitle=BulutUi.label(this, "Kamera", size = 19f, bold = true).apply { maxLines=1 }
        detailSubtitle=BulutUi.label(this, "Kamera görüntüsü", size = 12f, color = BulutTokens.textDim, padT = 3f)
        titles.addView(detailTitle); titles.addView(detailSubtitle)
        detailHeader.addView(titles,LinearLayout.LayoutParams(0,-2,1f))
        detailLiveIndicator=BulutUi.chip(this, "● ÇEVRİMDIŞI", size = 9f, padH = 8f, padV = 7f).apply {
            setTextColor(BulutTokens.statusOfflineText)
        }
        detailHeader.addView(detailLiveIndicator,LinearLayout.LayoutParams(-2,dp(38)).apply { rightMargin=dp(7) })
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
        detailExpandButton=BulutUi.chip(this, "⛶", size = 23f, padH = 0f, padV = 0f, onClick = {
            setDetailFullscreen(!detailFullscreen)
        })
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

        statusView.setTextColor(BulutTokens.textDim); statusView.textSize=12f
        statusView.gravity=android.view.Gravity.CENTER; statusView.setPadding(dp(4),dp(5),dp(4),dp(5))
        detailControls=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.CENTER; setPadding(0,dp(8),0,dp(8)) }
        fun control(glyph:String,label:String,action:()->Unit): TextView {
            val item=BulutUi.card(this, clickable = true, padH = 0f, padV = 0f).apply {
                gravity=android.view.Gravity.CENTER
                isFocusable=true; setOnClickListener { action() }
            }
            val glyphView = BulutUi.label(this, glyph, size = 21f, gravity = android.view.Gravity.CENTER)
            item.addView(glyphView)
            item.addView(BulutUi.label(this, label, size = 10f, padT = 3f, gravity = android.view.Gravity.CENTER))
            detailControls.addView(item,LinearLayout.LayoutParams(0,dp(60),1f).apply { leftMargin=dp(4); rightMargin=dp(4) })
            return glyphView
        }
        control("◖))","Ses") {
            val xmeye = xmeyeConnection
            if (xmeye != null) {
                val next = !playbackMuted
                val accepted = xmeye.setMuted(next)
                if (accepted) playbackMuted = next
                android.widget.Toast.makeText(this, if (!accepted) "XMEye ses ayarı şu anda kullanılamıyor." else if (next) "Ses kapatma isteği gönderildi" else "Ses açma isteği gönderildi", android.widget.Toast.LENGTH_SHORT).show()
                return@control
            }
            playbackMuted = !playbackMuted
            player?.volume = if (playbackMuted) 0f else 1f
            multiPlayers.forEachIndexed { index, pair -> pair.second.volume = if (!playbackMuted && index == 0) 1f else 0f }
            android.widget.Toast.makeText(this,if(playbackMuted) "Ses kapatıldı" else "Ses açıldı",android.widget.Toast.LENGTH_SHORT).show()
        }
        control("▣","Fotoğraf") { captureCameraSnapshot() }
        control("◉","Hareket") { toggleMotionDetection() }
        control("●","Kayıt") { toggleScreenRecording() }
        control("▤","Kayıtlar") {
            val xmeye = xmeyeConnection
            if (xmeye == null) startActivity(Intent(this, RecordingLibraryActivity::class.java))
            else BulutUi.dialog(this).setTitle("Kayıtlar")
                .setItems(arrayOf("Telefondaki kayıtlar", "Kayıt cihazındaki geçmiş görüntüler")) { _, index ->
                    if (index == 0) startActivity(Intent(this, RecordingLibraryActivity::class.java))
                    else if (xmeyeConnection !== xmeye || !xmeye.showRemoteArchive()) {
                        android.widget.Toast.makeText(this, "Önce XMEye cihazına bağlanın.", android.widget.Toast.LENGTH_SHORT).show()
                    }
                }.setNegativeButton("Kapat", null).show()
        }
        detailQualityGlyph = control("HD","Kalite") {
            subCheck.isChecked=!subCheck.isChecked
            val profile = savedActiveProfile()
            if (profile?.isP2p == true && !profile.brand.equals("XMEye", true) && !profile.brand.equals("V380", true))
                detailQualityGlyph.text = if (subCheck.isChecked) "SD" else "HD"
            if (xmeyeConnection != null) startPlayback()
            else if(player!=null || multiPlayers.isNotEmpty() || p2pActive) { stopPlayback(); startPlayback() }
            android.widget.Toast.makeText(this,if(subCheck.isChecked) "Akıcı alt akış" else "Yüksek kaliteli ana akış",android.widget.Toast.LENGTH_SHORT).show()
        }

        detailInfo=BulutUi.card(this, padH = 15f, padV = 11f)
        detailInfo.addView(BulutUi.label(this, "Bağlantı bilgileri", size = 14f, bold = true, padB = 6f))
        fun infoRow(label:String,value:String):TextView {
            val row=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.CENTER_VERTICAL }
            row.addView(BulutUi.label(this, label, size = 11f),LinearLayout.LayoutParams(0,-2,1f))
            val valueView=BulutUi.label(this, value, size = 11f, gravity = android.view.Gravity.END)
            row.addView(valueView); detailInfo.addView(row); return valueView
        }
        detailStateValue=infoRow("Durum","Bağlanıyor")
        detailTypeValue=infoRow("Bağlantı türü","IP")
        detailXmeyePtzValue=infoRow("Cihaz PTZ desteği","Doğrulanamadı")
        detailXmeyeRouteValue=infoRow("Bağlantı yolu","Doğrulanamadı")
        listOf(detailXmeyePtzValue, detailXmeyeRouteValue).forEach {
            (it.parent as? View)?.visibility = View.GONE
        }
        infoRow("Görüntü","Canlı yayın alanı")
        detailXmeyeDiagnostics = BulutUi.button(this, "XMEye tanılama").apply {
            visibility = View.GONE
            setOnClickListener {
                val report = xmeyeConnection?.diagnosticReport()
                if (report != null) {
                    BulutUi.dialog(this@MainActivity).setTitle("XMEye tanılama")
                        .setMessage(report).setPositiveButton("Kopyala") { _, _ ->
                            val clipboard = getSystemService(android.content.Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager
                            clipboard?.setPrimaryClip(android.content.ClipData.newPlainText("XMEye tanılama", report))
                        }.setNegativeButton("Kapat", null).show()
                } else android.widget.Toast.makeText(this@MainActivity, "XMEye oturumu açık değil.", android.widget.Toast.LENGTH_SHORT).show()
            }
        }
        detailInfo.addView(detailXmeyeDiagnostics)
        detailXmeyePtzButton = BulutUi.button(this, "XMEye yön kontrolü").apply {
            visibility = View.GONE
            setOnClickListener {
                if (xmeyeConnection?.showPtzControl() != true)
                    android.widget.Toast.makeText(this@MainActivity, "PTZ için kanal keşfi tamamlanmış, canlı bir kanal seçin.", android.widget.Toast.LENGTH_LONG).show()
            }
        }
        detailInfo.addView(detailXmeyePtzButton)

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
    // bulut:video-end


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
        val xmeye = xmeyeConnection
        if (xmeye != null) {
            if (xmeyeSnapshotPending) return
            xmeyeSnapshotPending = true
            xmeye.captureFrame(1920, requireSelected = true) { bitmap ->
                if (bitmap == null || xmeyeConnection !== xmeye || isFinishing || isDestroyed) {
                    bitmap?.recycle()
                    xmeyeSnapshotPending = false
                    if (!isFinishing && !isDestroyed) android.widget.Toast.makeText(this, "XMEye görüntüsü henüz alınamadı.", android.widget.Toast.LENGTH_SHORT).show()
                } else {
                    pendingXmeyeSnapshot = bitmap
                    try { openSnapshotDestination() } catch (_: Exception) {
                        pendingXmeyeSnapshot?.recycle()
                        pendingXmeyeSnapshot = null
                        xmeyeSnapshotPending = false
                    }
                }
            }
            return
        }
        openSnapshotDestination()
    }

    private fun openSnapshotDestination() {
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
        if (requestCode == XmeyeViewerLaunch.MULTI_REQUEST) {
            xmeyeMultiViewerOpen = false
            renderSavedCameras()
            if (resultCode != RESULT_OK) android.widget.Toast.makeText(this, "XMEye çoklu izleme ekranı kapandı.", android.widget.Toast.LENGTH_SHORT).show()
            return
        }
        if (requestCode == XmeyeViewerLaunch.REQUEST) {
            finishXmeyeViewer(resultCode, data)
            return
        }
        if (requestCode != SNAPSHOT_CREATE_REQUEST) return
        if (xmeyeSnapshotPending) {
            val bitmap = pendingXmeyeSnapshot
            pendingXmeyeSnapshot = null
            xmeyeSnapshotPending = false
            try {
                if (resultCode == RESULT_OK && bitmap != null) {
                    val target = data?.data ?: return
                    contentResolver.openOutputStream(target)?.use { output ->
                        check(bitmap.compress(android.graphics.Bitmap.CompressFormat.JPEG, 92, output))
                    } ?: error("Dosya açılamadı")
                    android.widget.Toast.makeText(this, "Kamera görüntüsü kaydedildi.", android.widget.Toast.LENGTH_LONG).show()
                }
            } catch (_: Exception) {
                android.widget.Toast.makeText(this, "XMEye görüntüsü kaydedilemedi.", android.widget.Toast.LENGTH_LONG).show()
            } finally { bitmap?.recycle() }
            return
        }
        if (resultCode != RESULT_OK) return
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
            val xmeye = xmeyeConnection
            if (xmeye != null) {
                xmeye.toggleNativeRecording()
                return
            }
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

    // bulut:video-begin (kamera/video izleme alani; tema kapisi disi)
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
            detailOverlay.background = BulutUi.mainScreen(this).background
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
    // bulut:video-end

    private fun closeCameraDetail() {
        detailLiveHandler.removeCallbacks(detailLivePoll)
        if(detailFullscreen) setDetailFullscreen(false)
        stopPlayback()
        activeProfileId?.let { setLive(it, false) }
        activeProfileId=null
        renderSavedCameras()
        detailOverlay.visibility=View.GONE
        applyKeepScreenOn()
    }

    override fun onBackPressed() {
        if (closeChannelFullscreen()) return
        if(::detailOverlay.isInitialized && detailOverlay.visibility==View.VISIBLE) {
            if(detailFullscreen) setDetailFullscreen(false) else closeCameraDetail()
        } else super.onBackPressed()
    }

    /** Starts up to four independent RTSP sessions in a 2x2 grid. P2P profiles are not included yet. */
    // bulut:video-begin (kamera/video izleme alani; tema kapisi disi)
    private fun startMultiCameraPlayback() {
        val profiles = cameraRepository.all().take(MAX_SIMULTANEOUS_CAMERAS)
        if (profiles.isEmpty()) {
            statusView.text = "Çoklu görüntüleme için önce en az bir IP/RTSP kamera kaydedin."
            return
        }
        stopPlayback()
        multiCameraGrid.removeAllViews()
        val columns = preferredColumns(3)
        multiCameraGrid.columnCount = columns
        multiCameraGrid.rowCount = (profiles.size + columns - 1) / columns
        playbackMuted = !prefs.getBoolean("setting_audio", false)
        multiCameraGrid.visibility = View.VISIBLE
        playerView.visibility = View.GONE
        multiViewBtn.text = "Çoklu görüntülemeyi durdur"
        connectBtn.text = "Durdur"

        profiles.forEachIndexed { index, profile ->
            val tile = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(4, 4, 4, 8)
            }
            val tileStatus = BulutUi.label(this, "${profile.name}: Bağlanıyor…", size = 12f).apply { maxLines = 2 }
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
                GridLayout.spec(index / columns, 1f),
                GridLayout.spec(index % columns, 1f)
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
            exo.volume = if (!playbackMuted && index == 0) 1f else 0f // Avoid mixing several camera microphones.
            var retryCount = 0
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
                    if (autoReconnect() && retryCount < 3) {
                        retryCount++
                        handler.postDelayed({
                            if (autoReconnect() && multiPlayers.any { it.second === exo }) exo.prepare()
                        }, retryCount * 2000L)
                    }
                }
            })
            val source = if (profile.isP2p && profile.brand == "V380") {
                val stream = runCatching { newV380Stream(profile, password) }.getOrNull()
                if (stream == null || !V380Stream.executable(this).canExecute()) {
                    tileStatus.text = "${profile.name}: V380 motoru kullanılamıyor"
                    return@forEachIndexed
                }
                multiV380Streams += stream
                stream.mediaSource()
            } else RtspMediaSource.Factory()
                .setForceUseRtpTcp(true)
                .createMediaSource(MediaItem.fromUri(buildRtspUrl(
                    profile.host, profile.rtspPort, profile.username, password,
                    profile.channel, defaultSubStream(profile.useSubStream), profile.rtspPath, profile.brand
                )))
            exo.setMediaSource(source)
            exo.playWhenReady = true
            exo.prepare()
        }
        statusView.text = "${profiles.size} kamera için ayrı RTSP bağlantısı başlatıldı. Kamera/ağ kapasitesine bağlı olarak akış sayısı sınırlanabilir."
    }
    // bulut:video-end


    /** Opens every discovered recorder channel in a balanced grid without asking the user to select one. */
    /** Starts every discovered DVR channel automatically, with a centered loading indicator per tile. */
    // bulut:video-begin (kamera/video izleme alani; tema kapisi disi)
    private fun startDahuaChannelGrid(
        host: String, port: Int, user: String, pass: String,
        channels: List<DahuaChannelDiscovery.Channel>, sub: Boolean,
        pathOverride: String? = null, p2p: Boolean = false
    ) {
        val routeGeneration = dahuaRouteGeneration
        if (p2p) failedDahuaPorts.clear()
        val routeCameraId = if (p2p) activeProfileId else null
        val routeSerial = if (p2p) serialInput.text.toString().trim().uppercase() else ""
        val maxGridStreams = if (p2p) {
            DahuaTunnelManager.activeRtspPortCount().coerceAtLeast(1)
        } else remoteUiSettings.maxChannels
        val streams = channels.ifEmpty { listOf(DahuaChannelDiscovery.Channel(1, "Kanal 1")) }
            .take(minOf(remoteUiSettings.maxChannels, maxGridStreams))
        releaseMultiPlayers()
        multiCameraGrid.removeAllViews()
        // Fixed DVR layouts: 2x2, 4x2, 4x4 and 8x4.
        val automaticCapacity = when {
            streams.size <= 4 -> 4
            streams.size <= 8 -> 8
            streams.size <= 16 -> 16
            else -> 32
        }
        val columns = preferredColumns(when (automaticCapacity) {
            4 -> 2
            8 -> 4
            16 -> 4
            else -> 8
        })
        val rows = if (prefs.getString("setting_columns", "auto") == "auto") automaticCapacity / columns
            else (streams.size + columns - 1) / columns
        val capacity = rows * columns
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
            exo.volume = if (!playbackMuted && index == 0) 1f else 0f
            if (p2p) {
                startDahuaP2pTile(exo, tile, loading, errorOverlay, channel.number,
                    DahuaTunnelManager.LOCAL_PORT + index, user, pass, sub,
                    pathOverride, routeGeneration, routeCameraId, routeSerial, index)
                return@forEachIndexed
            }

            // Generic IP/RTSP playback is unchanged: TCP, then UDP, then bounded retry.
            var directUdpTried = false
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
                        }
                        Player.STATE_ENDED -> {
                            activeProfileId?.let { setLive(it, false) }
                            loading.visibility = View.GONE
                            errorOverlay.text = "Yayın sona erdi"
                            errorOverlay.visibility = View.VISIBLE
                        }
                    }
                }
                override fun onRenderedFirstFrame() { markLive() }
                override fun onPlayerError(error: PlaybackException) {
                    if (!directUdpTried) {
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
                    if (autoReconnect() && channelRetryCount < 3) {
                        val delay = retryDelays[channelRetryCount]
                        channelRetryCount++
                        loading.visibility = View.VISIBLE
                        errorOverlay.visibility = View.GONE
                        statusView.text = "Kanal ${channel.number}: ${channelRetryCount}. yeniden deneme (${delay / 1000.0} sn)"
                        handler.postDelayed({
                            if (multiPlayers.any { it.second === exo }) {
                                val retryUrl = buildRtspUrl(host, port, user, pass, channel.number, sub, pathOverride,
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
                        .distinct().joinToString(" <- ").ifBlank { error.errorCodeName }.take(500)
                    activeProfileId?.let { setLive(it, false) }
                    loading.visibility = View.GONE
                    errorOverlay.text = "RTSP hata: ${error.errorCodeName}\n${detail}"
                    errorOverlay.visibility = View.VISIBLE
                    statusView.text = "Kanal ${channel.number} RTSP hatası: ${detail}"
                }
            })
            val url = buildRtspUrl(host, port, user, pass, channel.number, sub, pathOverride,
                brandSpinner.selectedItem?.toString() ?: "Dahua / Imou")
            exo.setMediaSource(RtspMediaSource.Factory().setForceUseRtpTcp(true)
                .createMediaSource(MediaItem.fromUri(url)))
            exo.playWhenReady = true
            handler.postDelayed({
                if (multiPlayers.any { it.second === exo }) exo.prepare()
            }, index * 650L)
        }
        if (p2p && cachedRouteFallback != null) {
            handler.postDelayed({
                if (p2pActive && routeGeneration == dahuaRouteGeneration &&
                    routeCameraId == activeProfileId && confirmedRouteGeneration != routeGeneration &&
                    DahuaRoute.mayRediscover(dahuaP2pFailureDetails(), routeAuthorizationDenied)) {
                    val fallback = cachedRouteFallback
                    cachedRouteFallback = null
                    fallback?.invoke()
                }
            }, DahuaPlaybackPlan.ROUTE_TRIAL_TIMEOUT_MS + streams.size * 650L)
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
            if (p2p) "\n\${DahuaTunnelManager.portStatus()}" else ""
    }

    /** Reference 147: direct Media3 RTSP over the authenticated UNIFIED loopback tunnel.
     * HTTP/MPEG-TS is an independent playback fallback, never a new authorization path. */
    private fun startDahuaP2pTile(
        exo: ExoPlayer, tile: FrameLayout, loading: View, errorOverlay: TextView,
        channel: Int, port: Int, user: String, pass: String, requestedSub: Boolean,
        pathOverride: String?, generation: Long, cameraId: String?, serial: String, index: Int
    ) {
        val remembered = cameraId?.let {
            cameraRepository.dahuaPlaybackMethod(it, serial, user, pass, channel, requestedSub)
        }
        var plan = DahuaPlaybackPlan(requestedSub, remembered)
        var token = 0
        var listener: Player.Listener? = null
        var exhausted = false
        var everRendered = false
        val attemptFailures = mutableListOf<String>()

        fun active() = p2pActive && generation == dahuaRouteGeneration &&
            cameraId == activeProfileId && multiPlayers.any { it.second === exo }

        fun authorizationDenied(details: String = ""): Boolean =
            routeAuthorizationDenied || DahuaPlaybackPlan.authorizationDenied(details) ||
                dahuaP2pAuthorizationDenied(dahuaP2pFailureDetails())

        fun stopAttempt() {
            token++
            listener?.let(exo::removeListener)
            listener = null
            exo.stop()
            exo.clearMediaItems()
        }

        fun deny() {
            if (!active() || routeAuthorizationDenied) return
            routeAuthorizationDenied = true
            plan.next(authorizationDenied = true)
            cachedRouteFallback = null
            cameraId?.let(cameraRepository::forgetDahuaRoute)
            stopAttempt()
            handler.post {
                if (active()) failP2p(dahuaP2pAuthorizationMessage("RTSP AUTHORIZATION_DENIED"))
            }
        }

        fun finish(detail: String) {
            exhausted = true
            if (!everRendered) {
                cameraId?.let { cameraRepository.forgetDahuaPlayback(it, channel, requestedSub) }
                failedDahuaPorts.add(port)
            }
            if (multiPlayers.none { it.second !== exo && it.second.isPlaying && it.second.videoSize.width > 0 })
                cameraId?.let { setLive(it, false) }
            loading.visibility = View.GONE
            val summary = attemptFailures.ifEmpty { listOf(detail) }.joinToString("\n")
            errorOverlay.text = "Görüntü gelmedi\n127.0.0.1:$port\n$summary"
            errorOverlay.visibility = View.VISIBLE
            statusView.text = "P2P kanal $channel: $detail"
            // Do not dismantle a route that already delivered a frame on another
            // channel. If every tile failed, try the next authorized route now.
            if (active() && !everRendered && failedDahuaPorts.size == multiPlayers.size &&
                confirmedRouteGeneration != generation && cachedRouteFallback != null) {
                handler.post {
                    if (active() && confirmedRouteGeneration != generation &&
                        failedDahuaPorts.size == multiPlayers.size &&
                        DahuaRoute.mayRediscover(dahuaP2pFailureDetails(), routeAuthorizationDenied)) {
                        val fallback = cachedRouteFallback
                        cachedRouteFallback = null
                        fallback?.invoke()
                    }
                }
            }
        }

        fun advance(detail: String) {
            if (!active() || routeAuthorizationDenied) return
            if (authorizationDenied(detail)) { deny(); return }
            stopAttempt()
            val attempt = plan.next()
            if (attempt == null) { finish(detail); return }
            val thisToken = token
            var rendered = false
            val name = if (attempt.method == DahuaPlaybackMethod.DIRECT_RTSP) "RTSP/Media3" else "HTTP/MPEG-TS"
            val label = "$name / ${if (attempt.sub) "alt" else "ana"} akış"
            fun current() = active() && token == thisToken && !routeAuthorizationDenied
            fun failed(reason: String, denialDetails: String = "") {
                if (!current()) return
                if (authorizationDenied(denialDetails)) { deny(); return }
                val stage = DahuaTunnelManager.rtspStage(port)
                attemptFailures.add(if (stage.isBlank()) reason else "$reason ($stage)")
                // Invalidate callbacks before scheduling the next source on the main thread.
                stopAttempt()
                if (rendered && !autoReconnect()) {
                    finish(reason)
                    return
                }
                val nextToken = token
                handler.post {
                    if (active() && token == nextToken && !routeAuthorizationDenied) advance(reason)
                }
            }

            loading.visibility = View.VISIBLE
            errorOverlay.visibility = View.GONE
            statusView.text = "P2P kanal $channel: $label deneniyor..."
            val source = if (attempt.method == DahuaPlaybackMethod.DIRECT_RTSP) {
                val url = buildRtspUrl("127.0.0.1", port, user, pass, channel, attempt.sub,
                    pathOverride, "Dahua / Imou")
                RtspMediaSource.Factory().setForceUseRtpTcp(true).createMediaSource(MediaItem.fromUri(url))
            } else DahuaTunnelManager.videoSource(port, channel, attempt.sub)
            if (source == null) { failed("$label kullanılamıyor"); return }

            listener = object : Player.Listener {
                override fun onPlaybackStateChanged(state: Int) {
                    if (!current()) return
                    when (state) {
                        Player.STATE_BUFFERING -> loading.visibility = View.VISIBLE
                        Player.STATE_READY -> {
                            if (rendered) loading.visibility = View.GONE
                            else statusView.text = "P2P kanal $channel: $label hazır, ilk kare bekleniyor."
                        }
                        Player.STATE_ENDED -> failed("$label yayın sona erdi")
                    }
                }

                override fun onRenderedFirstFrame() {
                    if (!current() || rendered) return
                    if (authorizationDenied()) { deny(); return }
                    if (DahuaTunnelManager.status() != DahuaTunnelManager.STATUS_READY) return
                    rendered = true
                    everRendered = true
                    failedDahuaPorts.remove(port)
                    DahuaTunnelManager.markVideoVerified(serial, user, pass)
                    markLive()
                    loading.visibility = View.GONE
                    errorOverlay.visibility = View.GONE
                    statusView.text = "P2P kanal $channel: $label görüntü doğrulandı."
                    if (cameraId != null) {
                        cameraRepository.rememberDahuaPlayback(cameraId, serial, user, pass,
                            channel, requestedSub, attempt.method)
                        if (confirmedRouteGeneration != generation) {
                            confirmedRouteGeneration = generation
                            cachedRouteFallback = null
                            val verified = pendingDahuaRoute?.let { route ->
                                DahuaTunnelManager.confirmedRoute() ?: route.copy(
                                    transport = DahuaRoute.observedTransport(DahuaTunnelManager.diagnostics(), route.transport))
                            }
                            if (verified != null)
                                cameraRepository.rememberDahuaRoute(cameraId, serial, user, pass, verified)
                        }
                    }
                }

                override fun onPlayerError(error: PlaybackException) {
                    val causes = generateSequence(error as Throwable?) { it.cause }
                        .take(8).joinToString(" ") { it.message.orEmpty() }
                    val httpStatus = generateSequence(error as Throwable?) { it.cause }
                        .take(8).filterIsInstance<androidx.media3.datasource.HttpDataSource.InvalidResponseCodeException>()
                        .firstOrNull()?.responseCode
                    val protocolStatus = DahuaPlaybackPlan.protocolStatus(causes, httpStatus)
                    val detail = protocolStatus?.let { " ($it)" }.orEmpty()
                    failed("$label: ${error.errorCodeName}$detail", "$causes $detail")
                }
            }
            listener?.let(exo::addListener)
            exo.setMediaSource(source)
            exo.playWhenReady = true
            exo.prepare()
            handler.postDelayed({
                if (current() && !rendered) failed("$label: ilk video karesi zaman aşımı")
            }, DahuaPlaybackPlan.FIRST_FRAME_TIMEOUT_MS)
        }

        tile.setOnClickListener {
            if (exhausted && active() && !routeAuthorizationDenied) {
                exhausted = false
                everRendered = false
                attemptFailures.clear()
                failedDahuaPorts.remove(port)
                plan = DahuaPlaybackPlan(requestedSub, null)
                advance("Yeniden deneme")
            }
        }
        handler.postDelayed({
            if (active()) advance("İlk bağlantı")
        }, index * 650L)
    }

    // bulut:video-end

    private var channelFullscreenLayer: android.widget.FrameLayout? = null
    private var channelFullscreenTile: android.widget.FrameLayout? = null
    private var channelFullscreenPlayer: PlayerView? = null
    private var channelFullscreenParams: ViewGroup.LayoutParams? = null
    private var channelFullscreenPrevOrientation =
        android.content.pm.ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED

    /** Shows one existing channel player full-screen; Back returns to the unchanged grid. */
    // bulut:video-begin (kamera/video izleme alani; tema kapisi disi)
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
    // bulut:video-end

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
        multiV380Streams.forEach { it.stop() }
        multiV380Streams.clear()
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

    private var xmeyeMultiViewerOpen = false

    private fun showMultiPlaybackChoice() {
        val cameras = cameraRepository.all().filter { it.isP2p && it.brand.equals("XMEye", true) && it.serialNumber.isNotBlank() }
            .distinctBy { XmeyeMultiPolicy.normalized(it.serialNumber) }
        if (cameras.size < 2) {
            startMultiCameraPlayback()
            return
        }
        BulutUi.dialog(this).setTitle("Çoklu görüntüleme")
            .setItems(arrayOf("IP / RTSP", "XMEye / iCSee")) { _, which ->
                if (which == 0) startMultiCameraPlayback()
                else selectXmeyeMulti(cameras)
            }.setNegativeButton("Vazgeç", null).show()
    }

    private fun selectXmeyeMulti(cameras: List<CameraProfile>) {
        val checked = BooleanArray(cameras.size) { it < minOf(2, cameras.size) }
        val dialog = BulutUi.dialog(this).setTitle("2–4 XMEye cihazı seçin")
            .setMultiChoiceItems(cameras.map { it.name }.toTypedArray(), checked) { _, index, value -> checked[index] = value }
            .setPositiveButton("İzle", null).setNegativeButton("Vazgeç", null).create()
        dialog.setOnShowListener {
            dialog.getButton(android.app.AlertDialog.BUTTON_POSITIVE).setOnClickListener {
                val selected = cameras.filterIndexed { index, _ -> checked[index] }
                if (!XmeyeMultiPolicy.valid(selected.map { it.serialNumber })) {
                    android.widget.Toast.makeText(this, "2–4 farklı cihaz seçin.", android.widget.Toast.LENGTH_SHORT).show()
                } else {
                    dialog.dismiss()
                    launchXmeyeMulti(selected)
                }
            }
        }
        dialog.show()
    }

    private fun launchXmeyeMulti(profiles: List<CameraProfile>) {
        if (xmeyeMultiViewerOpen || pendingXmeyeViewerProfileId != null) return
        if (::detailOverlay.isInitialized && detailOverlay.visibility == View.VISIBLE) closeCameraDetail()
        else stopPlayback()
        val sessions = profiles.map { profile ->
            val count = decodeSavedChannels(profile.channelsJson).size.takeIf { it in 1..64 } ?: 0
            XmeyeViewerLaunch.Session(profile.id, profile.name, profile.serialNumber, profile.username,
                cameraRepository.readPassword(profile.id), (profile.channel - 1).coerceIn(0, 63), count,
                true, true, autoReconnect(), prefs.getBoolean("setting_keep_screen", true), 0L,
                prefs.getBoolean("setting_hide_recents", false))
        }
        xmeyeMultiViewerOpen = true
        try {
            startActivityForResult(XmeyeViewerLaunch.multiIntent(this, sessions), XmeyeViewerLaunch.MULTI_REQUEST)
        } catch (_: Exception) {
            xmeyeMultiViewerOpen = false
            android.widget.Toast.makeText(this, "XMEye çoklu izleme ekranı açılamadı.", android.widget.Toast.LENGTH_LONG).show()
        }
    }

    private var pendingXmeyeViewerProfileId: String? = null

    private fun startXmeyePlayback(profile: CameraProfile, password: String, sub: Boolean) {
        if (pendingXmeyeViewerProfileId != null) return
        // The UI process never starts FunSDK live JNI. Camera credentials travel once via Binder.
        if (::detailOverlay.isInitialized && detailOverlay.visibility == View.VISIBLE) closeCameraDetail()
        else stopPlayback()
        setLive(profile.id, false)
        val count = decodeSavedChannels(profile.channelsJson).size.takeIf { it in 1..64 } ?: 0
        val session = XmeyeViewerLaunch.Session(
            profile.id, profile.name, profile.serialNumber, profile.username, password,
            (profile.channel - 1).coerceIn(0, 63), count, sub, !prefs.getBoolean("setting_audio", false),
            autoReconnect(), prefs.getBoolean("setting_keep_screen", true),
            prefs.getString("setting_preview_seconds", "3")?.toLongOrNull() ?: 3L,
            prefs.getBoolean("setting_hide_recents", false)
        )
        pendingXmeyeViewerProfileId = profile.id
        try {
            startActivityForResult(XmeyeViewerLaunch.intent(this, session), XmeyeViewerLaunch.REQUEST)
        } catch (_: Exception) {
            pendingXmeyeViewerProfileId = null
            android.widget.Toast.makeText(this, "XMEye izleme ekranı açılamadı.", android.widget.Toast.LENGTH_LONG).show()
        }
    }

    private fun finishXmeyeViewer(resultCode: Int, data: Intent?) {
        val id = pendingXmeyeViewerProfileId ?: return
        pendingXmeyeViewerProfileId = null
        val count = data?.getIntExtra(XmeyeViewerLaunch.RESULT_CHANNEL_COUNT, 0) ?: 0
        if (resultCode == RESULT_OK && count in 1..64) {
            val fresh = cameraRepository.all().firstOrNull { it.id == id }
            if (fresh != null) {
                val channels = org.json.JSONArray()
                for (number in 1..count) channels.put(org.json.JSONObject().put("number", number).put("name", "Kanal $number"))
                runCatching { cameraRepository.upsert(fresh.copy(channelsJson = channels.toString())) }
            }
        }
        setLive(id, false)
        renderSavedCameras()
        if (resultCode != RESULT_OK) {
            android.widget.Toast.makeText(this, "XMEye izleme ekranı kapandı. Kamerayı yeniden açabilirsiniz.", android.widget.Toast.LENGTH_LONG).show()
        }
    }

    private var v380Stream: V380Stream? = null
    private val multiV380Streams = mutableListOf<V380Stream>()

    private fun newV380Stream(profile: CameraProfile, password: String): V380Stream =
        V380Stream(V380Stream.executable(this), V380Stream.Config(profile.serialNumber, profile.host,
            profile.rtspPort, profile.username, password))

    private fun startV380Playback(profile: CameraProfile, password: String) {
        stopPlayback()
        setLive(profile.id, false)
        val stream = runCatching { newV380Stream(profile, password) }.getOrNull()
        if (stream == null || !V380Stream.executable(this).canExecute()) {
            detailStateValue.text = "V380 motoru veya cihaz bilgileri kullanılamıyor"
            statusView.text = detailStateValue.text
            return
        }
        v380Stream = stream
        val exo = ExoPlayer.Builder(this).build()
        player = exo
        playerView.visibility = View.VISIBLE
        playerView.player = exo
        exo.volume = if (playbackMuted) 0f else 1f
        exo.addListener(object : Player.Listener {
            override fun onRenderedFirstFrame() {
                if (player === exo) markLive()
            }
            override fun onPlaybackStateChanged(state: Int) {
                if (player !== exo) return
                if (state == Player.STATE_BUFFERING) detailStateValue.text = "V380 bağlantısı bekleniyor"
                if (state == Player.STATE_ENDED) { setLive(profile.id, false); detailStateValue.text = "V380 yayını sona erdi" }
            }
            override fun onPlayerError(error: PlaybackException) {
                if (player !== exo) return
                setLive(profile.id, false)
                detailStateValue.text = "V380 yayın hatası: ${error.errorCodeName}"
                stopPlayback(keepStatus = true)
            }
        })
        detailStateValue.text = "V380 bağlantısı kuruluyor"
        connectBtn.text = "Durdur"
        exo.setMediaSource(stream.mediaSource())
        exo.playWhenReady = true
        exo.prepare()
    }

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

        val selectedV380 = savedActiveProfile()?.takeIf { it.isP2p && it.brand == "V380" }
        if (selectedV380 != null) {
            startV380Playback(selectedV380, pass)
            return
        }

        val selectedXmeye = savedActiveProfile()?.takeIf { it.isP2p && it.brand.equals("XMEye", true) }
        if (selectedXmeye != null) {
            startXmeyePlayback(selectedXmeye, pass, sub)
            return
        }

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

        val cachedP2p = savedProfile?.takeIf { it.isP2p }
        val cameraId = cachedP2p?.id
        val savedRoute = cameraId?.let { cameraRepository.dahuaRoute(it, serial, user, pass) }
        if (!DahuaTunnelManager.available(this)) {
            statusView.text = "Hata: Dahua P2P motoru (libdahuathird.so) APK icinde yok. README'ye bakin."
            connectBtn.text = "Baglan"
            return
        }

        val count = cachedChannels.size.coerceIn(1, 9).takeIf { cachedChannels.isNotEmpty() } ?: 9
        val ready: () -> Unit = {
            val generation = dahuaRouteGeneration
            if (cachedChannels.isNotEmpty()) {
                startDahuaChannelGrid("127.0.0.1", DahuaTunnelManager.LOCAL_PORT, user, pass, cachedChannels, sub, p2p = true)
            } else discoverDahuaChannels("127.0.0.1", 18080, user, pass, p2pVerification = true) {
                if (generation == dahuaRouteGeneration && p2pActive)
                    startDahuaChannelGrid("127.0.0.1", DahuaTunnelManager.LOCAL_PORT, user, pass, discoveredDahuaChannels, sub, p2p = true)
            }
        }

        fun discoverAgain() {
            if (cameraId != activeProfileId || routeAuthorizationDenied) return
            // If the cached tunnel actually opened but yielded no video, try a
            // different transport before allowing ordinary discovery again.
            val observed = DahuaTunnelManager.confirmedRoute()?.transport
            val alternate = observed?.let { DahuaRoute.nextMediaTransport(it,
                p2pRelayRetried, p2pTcpRelayRetried) }
            cachedRouteFallback = null
            releaseMultiPlayers()
            DahuaTunnelManager.stop()
            cameraId?.let(cameraRepository::forgetDahuaRoute)
            p2pRelayRetried = relay || observed == DahuaRoute.Transport.UDP
            p2pTcpRelayRetried = observed == DahuaRoute.Transport.TCP
            p2pLegacyTypeRetried = false
            val nextUdp = alternate == DahuaRoute.Transport.UDP || (alternate == null && relay)
            val nextTcp = alternate == DahuaRoute.Transport.TCP
            // The saved Type/profile/port are hints, never credentials or a grant.
            startTunnel(serial, user, pass, nextUdp, nextTcp, 1, rtspPortCount = count,
                app = null, reconnect = true, onReady = ready)
        }

        // The HD/SD control and reopening a recently viewed camera use the
        // verified live process for the identical credentials and port capacity.
        val reusable = DahuaTunnelManager.reusableRoute(serial, user, pass, count)
        if (reusable != null) {
            val generation = ++dahuaRouteGeneration
            p2pActive = true
            routeAuthorizationDenied = false
            pendingDahuaRoute = reusable
            p2pRelayRetried = reusable.transport == DahuaRoute.Transport.UDP
            p2pTcpRelayRetried = reusable.transport == DahuaRoute.Transport.TCP
            p2pLegacyTypeRetried = reusable.type == 0
            cachedRouteFallback = { discoverAgain() }
            statusView.text = "Doğrulanmış P2P oturumu kullanılıyor..."
            ready()
            watchTunnel(generation)
            return
        }

        if (savedRoute != null) {
            cachedRouteFallback = { discoverAgain() }
            p2pRelayRetried = false
            p2pTcpRelayRetried = false
            p2pLegacyTypeRetried = false
            startTunnel(serial, user, pass, savedRoute.transport == DahuaRoute.Transport.UDP,
                savedRoute.transport == DahuaRoute.Transport.TCP, savedRoute.type,
                rtspPortCount = savedRoute.streams, app = savedRoute.profile.takeIf { it.isNotBlank() },
                reconnect = true, remembered = savedRoute, onReady = ready)
        } else {
            cachedRouteFallback = null
            p2pRelayRetried = relay
            p2pTcpRelayRetried = false
            p2pLegacyTypeRetried = false
            startTunnel(serial, user, pass, relay, false, 1, rtspPortCount = count,
                app = null, reconnect = true, onReady = ready)
        }
    }

    private fun discoverDahuaChannels(host: String, httpPort: Int, username: String, password: String,
                                     p2pVerification: Boolean = false, done: () -> Unit) {
        statusView.text = "Cihaz kanalları otomatik okunuyor..."
        val discoveryGeneration = dahuaRouteGeneration
        val discoveryCameraId = activeProfileId
        Thread {
            val discovery = runCatching { DahuaChannelDiscovery.fetch(host, httpPort, username, password,
                stopOnAuthorizationDenied = p2pVerification) }
            if (p2pVerification && discovery.exceptionOrNull()?.let {
                    it is DahuaChannelDiscovery.AuthorizationDenied || dahuaP2pAuthorizationDenied(it.message.orEmpty())
                } == true) {
                handler.post {
                    if (discoveryGeneration == dahuaRouteGeneration && p2pActive && discoveryCameraId == activeProfileId) {
                        routeAuthorizationDenied = true
                        cachedRouteFallback = null
                        discoveryCameraId?.let(cameraRepository::forgetDahuaRoute)
                        failP2p(dahuaP2pAuthorizationMessage("AUTHORIZATION_DENIED"))
                    }
                }
                return@Thread
            }
            val channels = discovery.getOrDefault(emptyList())
            if (!p2pVerification) discoveredDahuaChannels = channels
            if (!p2pVerification && channels.isNotEmpty()) activeProfileId?.let { id ->
                cameraRepository.all().firstOrNull { it.id == id }?.let { profile ->
                    cameraRepository.upsert(profile.copy(channelsJson = encodeChannels(channels)))
                }
            }
            handler.post {
                if (p2pVerification) {
                    if (discoveryGeneration != dahuaRouteGeneration || !p2pActive ||
                        discoveryCameraId != activeProfileId) return@post
                    discoveredDahuaChannels = channels
                    if (channels.isNotEmpty()) discoveryCameraId?.let { id ->
                        cameraRepository.all().firstOrNull { it.id == id }?.let {
                            cameraRepository.upsert(it.copy(channelsJson = encodeChannels(channels)))
                        }
                    }
                }
                if (channels.isNotEmpty()) {
                    val labels = channels.map { "Kanal ${it.number} - ${it.name}" }
                    channelSpinner.adapter = ArrayAdapter(BulutUi.spinnerContext(this), android.R.layout.simple_spinner_dropdown_item, labels)
                    channelSpinner.setSelection(0)
                    channelInput.setText(channels.first().number.toString())
                    statusView.text = "Otomatik bulundu: ${channels.size} kanal — ${channels.joinToString { it.name }}"
                } else {
                    channelSpinner.adapter = ArrayAdapter(BulutUi.spinnerContext(this), android.R.layout.simple_spinner_dropdown_item, listOf("Kanal 1 (kayıt cihazı listesi alınamadı)"))
                    channelInput.setText("1")
                    statusView.text = "Kanal listesi okunamadı: ${discovery.exceptionOrNull()?.message ?: "yanıt boş veya kanal adı bulunamadı"}. 1. kanal deneniyor."
                }
                done()
            }
        }.start()
    }

    // Two profiles may each perform discovery, device-info and channel reads.
    // The old 30-second outer deadline could kill a valid Type-1 handshake.
    private fun dahuaP2pTimeoutMs(deviceType: Int): Long = if (deviceType == 1) 210_000L else 120_000L

    private fun dahuaP2pFailureDetails(): String {
        val error = DahuaTunnelManager.lastError()
        val diagnostics = DahuaTunnelManager.diagnostics()
        return if (diagnostics.isBlank()) error else "$error\n$diagnostics"
    }

    private fun dahuaP2pAuthorizationDenied(details: String): Boolean =
        DahuaEnginePolicy.authorizationDenied(details)

    private fun dahuaP2pLegacyCompatible(details: String): Boolean =
        !dahuaP2pAuthorizationDenied(details) &&
            details.contains("P2P_LEGACY_PROTOCOL_UNSUPPORTED")

    private fun dahuaP2pAuthorizationMessage(details: String): String =
        "Dahua P2P kimlik doğrulaması reddedildi. Cihaz kullanıcı adı, şifre ve verilen erişim yetkisini kontrol edin. Hesap bağlantısı değiştirilmedi.\n$details"

    private fun dahuaP2pProgress(deviceType: Int, elapsedMs: Long): String {
        val nativeStage = DahuaTunnelManager.stageProgress()
        if (nativeStage.isNotBlank()) return "$nativeStage · Type $deviceType · toplam ${elapsedMs / 1000} sn"
        val step = DahuaTunnelManager.diagnostics().lineSequence().lastOrNull { it.startsWith("P2P preflight ") }.orEmpty()
        val description = when {
            step.endsWith("cloud warmup") -> "Bulut sunucusuna bağlanılıyor"
            step.endsWith("online lookup") -> "Cihazın çevrimiçi durumu kontrol ediliyor"
            step.endsWith("device info / RandSalt") -> "Cihaz kimlik doğrulama bilgisi bekleniyor"
            step.endsWith("waiting for channel response") -> "P2P kanal yanıtı bekleniyor"
            step.endsWith("channel verified") -> "Kanal doğrulandı, bağlantı portları hazırlanıyor"
            else -> "P2P bağlantısı kuruluyor"
        }
        return "$description (Type $deviceType, ${elapsedMs / 1000} sn)"
    }

    /** Tek Dahua P2P motorunu başlatır; kayıtlı rota yalnızca bağlantı tercihlerini sağlar. */
    private fun startTunnel(
        serial: String, username: String, password: String, relay: Boolean, tcpRelay: Boolean,
        deviceType: Int, portRetry: Int = 0, rtspPortCount: Int = 9, app: String? = null,
        reconnect: Boolean = false, remembered: DahuaRoute? = null,
        profileRetryAttempted: Boolean = false, onReady: () -> Unit
    ) {
        val generation = ++dahuaRouteGeneration
        pendingDahuaRoute = null
        routeAuthorizationDenied = false
        p2pActive = true
        val selectedTransport = remembered?.transport
        val useTcp = selectedTransport == DahuaRoute.Transport.TCP || (selectedTransport == null && tcpRelay)
        val useUdp = selectedTransport == DahuaRoute.Transport.UDP || (selectedTransport == null && relay)
        val selectedType = remembered?.type ?: deviceType
        val selectedCount = remembered?.streams ?: rtspPortCount
        val selectedApp = remembered?.profile?.takeIf { it.isNotBlank() } ?: app
        if (useUdp) p2pRelayRetried = true
        if (useTcp) p2pTcpRelayRetried = true
        statusView.text = when {
            selectedType == 0 -> "Durum: Eski tip Dahua P2P bağlanıyor..."
            useTcp -> "Durum: P2P TCP relay bağlanıyor..."
            useUdp -> "Durum: P2P UDP relay bağlanıyor..."
            else -> "Durum: Dahua P2P bağlantısı kuruluyor..."
        }
        val started = DahuaTunnelManager.start(
            this@MainActivity, serial, username, password, useUdp, useTcp,
            selectedType, selectedCount, selectedApp, reconnect,
            preferDirect = selectedTransport == DahuaRoute.Transport.DIRECT
        )
        fun retryRemembered(details: String): Boolean {
            if (remembered == null || !DahuaRoute.mayRediscover(details, routeAuthorizationDenied)) return false
            val fallback = cachedRouteFallback ?: return false
            cachedRouteFallback = null
            fallback()
            return true
        }
        fun retryWithoutProfile(details: String, deadlineReached: Boolean = false): Boolean {
            if (profileRetryAttempted || selectedApp.isNullOrBlank()) return false
            if (DahuaEnginePolicy.classifyFailure(details, deadlineReached) !=
                DahuaEnginePolicy.FailureKind.CONNECTIVITY_OR_PROTOCOL) return false
            startTunnel(
                serial, username, password, useUdp, useTcp, selectedType,
                rtspPortCount = selectedCount, app = null, reconnect = reconnect,
                remembered = remembered?.copy(profile = ""), profileRetryAttempted = true,
                onReady = onReady
            )
            return true
        }
        if (!started) {
            p2pActive = false
            val failure = dahuaP2pFailureDetails()
            if (retryRemembered(failure)) return
            if (dahuaP2pAuthorizationDenied(failure)) {
                activeProfileId?.let(cameraRepository::forgetDahuaRoute)
                failP2p(dahuaP2pAuthorizationMessage(failure))
                return
            }
            if (retryWithoutProfile(failure)) return
            DahuaTunnelManager.stop()
            statusView.text = "Hata: Dahua P2P bağlantısı başlatılamadı: $failure"
            connectBtn.text = "Bağlan"
            return
        }
        val startedAt = android.os.SystemClock.elapsedRealtime()
        val poll = object : Runnable {
            override fun run() {
                if (!p2pActive || generation != dahuaRouteGeneration) return
                when (DahuaTunnelManager.status()) {
                    DahuaTunnelManager.STATUS_READY -> {
                        val details = dahuaP2pFailureDetails()
                        if (dahuaP2pAuthorizationDenied(details)) {
                            routeAuthorizationDenied = true
                            activeProfileId?.let(cameraRepository::forgetDahuaRoute)
                            failP2p(dahuaP2pAuthorizationMessage(details))
                            return
                        }
                        val winner = DahuaTunnelManager.detectedAppProfile().lowercase()
                            .takeIf { it == "smartpss" || it == "dmss" || it == "easy4ip" }
                            ?: selectedApp?.lowercase()?.takeIf { it in setOf("smartpss", "dmss", "easy4ip") }.orEmpty()
                        val preference = when {
                            useTcp -> DahuaRoute.Transport.TCP
                            useUdp -> DahuaRoute.Transport.UDP
                            else -> DahuaRoute.Transport.AUTO
                        }
                        pendingDahuaRoute = DahuaTunnelManager.confirmedRoute() ?: DahuaRoute(
                            DahuaRoute.Engine.UNIFIED, winner,
                            DahuaRoute.observedTransport(DahuaTunnelManager.diagnostics(), preference),
                            selectedType, DahuaTunnelManager.activeRtspPortCount().coerceIn(1, 9)
                        )
                        // Fresh discoveries also need a bounded media fallback:
                        // open local ports alone do not prove a working stream.
                        if (cachedRouteFallback == null) {
                            val actual = pendingDahuaRoute?.transport ?: preference
                            val next = DahuaRoute.nextMediaTransport(actual, p2pRelayRetried, p2pTcpRelayRetried)
                            if (next != null) {
                                cachedRouteFallback = {
                                    if (p2pActive && generation == dahuaRouteGeneration && !routeAuthorizationDenied) {
                                        releaseMultiPlayers()
                                        DahuaTunnelManager.stop()
                                        if (actual == DahuaRoute.Transport.UDP) p2pRelayRetried = true
                                        if (actual == DahuaRoute.Transport.TCP) p2pTcpRelayRetried = true
                                        startTunnel(serial, username, password,
                                            next == DahuaRoute.Transport.UDP, next == DahuaRoute.Transport.TCP,
                                            selectedType, rtspPortCount = selectedCount, app = null,
                                            reconnect = reconnect, onReady = onReady)
                                    }
                                }
                            }
                        }
                        onReady()
                        watchTunnel(generation)
                    }
                    DahuaTunnelManager.STATUS_ERROR -> {
                        val err = dahuaP2pFailureDetails()
                        if (dahuaP2pAuthorizationDenied(err)) {
                            routeAuthorizationDenied = true
                            activeProfileId?.let(cameraRepository::forgetDahuaRoute)
                            failP2p(dahuaP2pAuthorizationMessage(err))
                            return
                        }
                        if (retryRemembered(err)) return
                        if (retryWithoutProfile(err)) return
                        if (err.contains("gerekli portlar eksik", ignoreCase = true) && portRetry < 2) {
                            startTunnel(serial, username, password, useUdp, useTcp, selectedType,
                                portRetry + 1, selectedCount, selectedApp, reconnect, onReady = onReady)
                            return
                        }
                        val legacyTypeNeeded = selectedType == 1 && !p2pLegacyTypeRetried &&
                            dahuaP2pLegacyCompatible(err)
                        if (legacyTypeNeeded) {
                            p2pLegacyTypeRetried = true
                            startTunnel(serial, username, password, false, false, 0,
                                rtspPortCount = selectedCount, app = selectedApp, reconnect = reconnect, onReady = onReady)
                        } else if (err.contains("Tunnel failed:") && err.contains("P2P preflight:")) {
                            failP2p("P2P doğrulaması tamamlanamadı: $err")
                        } else if (!useUdp && !useTcp && !p2pRelayRetried) {
                            p2pRelayRetried = true
                            startTunnel(serial, username, password, true, false, selectedType,
                                rtspPortCount = selectedCount, app = selectedApp, reconnect = reconnect, onReady = onReady)
                        } else if (useUdp && !p2pTcpRelayRetried) {
                            p2pTcpRelayRetried = true
                            startTunnel(serial, username, password, false, true, selectedType,
                                rtspPortCount = selectedCount, app = selectedApp, reconnect = reconnect, onReady = onReady)
                        } else {
                            failP2p("Dahua P2P bağlantısı kurulamadı: $err")
                        }
                    }
                    else -> {
                        val elapsed = android.os.SystemClock.elapsedRealtime() - startedAt
                        if (elapsed > dahuaP2pTimeoutMs(selectedType)) {
                            val details = dahuaP2pFailureDetails()
                            if (dahuaP2pAuthorizationDenied(details)) {
                                activeProfileId?.let(cameraRepository::forgetDahuaRoute)
                                failP2p(dahuaP2pAuthorizationMessage(details))
                            } else if (retryRemembered(details)) return
                            else if (retryWithoutProfile(details, deadlineReached = true)) return
                            else if (!useUdp && !useTcp && !p2pRelayRetried) {
                                p2pRelayRetried = true
                                startTunnel(serial, username, password, true, false, selectedType,
                                    rtspPortCount = selectedCount, app = selectedApp, reconnect = reconnect, onReady = onReady)
                            } else if (useUdp && !p2pTcpRelayRetried) {
                                p2pTcpRelayRetried = true
                                startTunnel(serial, username, password, false, true, selectedType,
                                    rtspPortCount = selectedCount, app = selectedApp, reconnect = reconnect, onReady = onReady)
                            } else failP2p("P2P zaman aşımı.\n" + details.ifBlank { "Motor henüz yanıt vermedi." })
                        } else {
                            statusView.text = dahuaP2pProgress(selectedType, elapsed)
                            handler.postDelayed(this, 300)
                        }
                    }
                }
            }
        }
        handler.postDelayed(poll, 300)
    }

    /** Yayin sirasinda tunelin dusup dusmedigini izler. */
    private fun watchTunnel(generation: Long) {
        val watch = object : Runnable {
            override fun run() {
                if (!p2pActive || generation != dahuaRouteGeneration) return
                if (DahuaTunnelManager.status() == DahuaTunnelManager.STATUS_ERROR) {
                    val id = activeProfileId
                    val err = dahuaP2pFailureDetails()
                    val denied = dahuaP2pAuthorizationDenied(err)
                    if (denied) id?.let(cameraRepository::forgetDahuaRoute)
                    if (DahuaRoute.mayRediscover(err, routeAuthorizationDenied) && cachedRouteFallback != null) {
                        val fallback = cachedRouteFallback
                        cachedRouteFallback = null
                        fallback?.invoke()
                        return
                    }
                    failP2p(if (denied) dahuaP2pAuthorizationMessage(err) else "P2P tuneli koptu: $err")
                    if (!denied && !routeAuthorizationDenied && autoReconnect() && id != null && tunnelReconnectAttempts < 3) {
                        tunnelReconnectAttempts++
                        statusView.text = "P2P yeniden bağlanıyor (${tunnelReconnectAttempts}/3)…"
                        handler.postDelayed({
                            if (activeProfileId == id && detailOverlay.isShown && autoReconnect() &&
                                lifecycle.currentState.isAtLeast(androidx.lifecycle.Lifecycle.State.RESUMED)) startPlayback()
                        }, 3000L)
                    }
                } else {
                    handler.postDelayed(this, 1000)
                }
            }
        }
        handler.postDelayed(watch, 1000)
    }

    private fun failP2p(message: String) {
        val denied = routeAuthorizationDenied || dahuaP2pAuthorizationDenied(message)
        stopPlayback(keepStatus = true)
        if (denied) {
            deferredP2pStop?.let(handler::removeCallbacks)
            deferredP2pStop = null
            DahuaTunnelManager.stop()
        }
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
        exo.volume = if (playbackMuted) 0f else 1f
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
        v380Stream?.stop()
        v380Stream = null
        val activeXmeye = xmeyeConnection
        if (activeXmeye != null) {
            activeXmeye.stop()
            (activeXmeye.parent as? ViewGroup)?.removeView(activeXmeye)
            xmeyeConnection = null
            playerView.visibility = View.VISIBLE
        }
        handler.removeCallbacksAndMessages(null)
        p2pActive = false
        ++dahuaRouteGeneration
        pendingDahuaRoute = null
        cachedRouteFallback = null
        playerView.player = null
        player?.release()
        player = null
        releaseMultiPlayers()
        connectBtn.text = "Baglan"
        if (DahuaTunnelManager.hasVerifiedSession()) {
            deferredP2pStop?.let(handler::removeCallbacks)
            deferredP2pStop = Runnable { DahuaTunnelManager.stop(); deferredP2pStop = null }
            handler.postDelayed(deferredP2pStop!!, 5 * 60 * 1000L)
        } else DahuaTunnelManager.stop()
        if (!keepStatus) statusView.text = "Durum: Baglanti kapali"
    }

    override fun onStop() {
        super.onStop()
        ++xmeyeQrGeneration
        xmeyeResumeId = if (xmeyeConnection != null && ::detailOverlay.isInitialized && detailOverlay.visibility == View.VISIBLE) activeProfileId else null
        window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        stopPlayback()
        if (DahuaTunnelManager.status() == DahuaTunnelManager.STATUS_READY) {
            deferredP2pStop?.let(handler::removeCallbacks)
            deferredP2pStop = Runnable { DahuaTunnelManager.stop(); deferredP2pStop = null }
            handler.postDelayed(deferredP2pStop!!, 2 * 60 * 1000L)
        }
    }

    override fun onDestroy() {
        v380Stream?.stop()
        multiV380Streams.forEach { it.stop() }
        xmeyeConnection?.stop()
        pendingXmeyeSnapshot?.recycle()
        pendingXmeyeSnapshot = null
        deferredP2pStop?.let(handler::removeCallbacks)
        DahuaTunnelManager.stop()
        super.onDestroy()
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
