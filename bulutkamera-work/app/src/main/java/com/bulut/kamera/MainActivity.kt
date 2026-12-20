package com.bulut.kamera

import android.content.Context
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.InputType
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.GridLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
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

    companion object { private const val MAX_SIMULTANEOUS_CAMERAS = 4 }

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
    private lateinit var connectBtn: Button
    private lateinit var dvripTestBtn: Button
    private lateinit var discoverBtn: Button
    private lateinit var saveCameraBtn: Button
    private lateinit var multiViewBtn: Button
    private lateinit var multiCameraGrid: GridLayout
    private lateinit var cameraNameInput: EditText
    private lateinit var savedCamerasView: LinearLayout
    private lateinit var statusView: TextView
    private lateinit var playerView: PlayerView

    private var player: ExoPlayer? = null
    private val multiPlayers = mutableListOf<Pair<PlayerView, ExoPlayer>>()
    private var p2pActive = false
    private var p2pRelayRetried = false
    private val handler = Handler(Looper.getMainLooper())
    private val prefs by lazy { getSharedPreferences("kamera", Context.MODE_PRIVATE) }
    private val cameraRepository by lazy { CameraRepository(this) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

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
            hint = "RTSP yolu (Hikvision: /Streaming/Channels/101; bos = Dahua)"
            inputType = InputType.TYPE_CLASS_TEXT
            setText(prefs.getString("rtsp_path", ""))
        }
        cameraNameInput = EditText(this).apply {
            hint = "Kamera adı"
        }
        channelInput = EditText(this).apply {
            hint = "Kanal (1 ile baslar)"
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
            setText(CredentialStore.read(this))
        }
        subCheck = CheckBox(this).apply {
            text = "Alt akis (daha akici)"
            isChecked = prefs.getBoolean("sub", true)
        }
        discoverBtn = Button(this).apply { text = "ONVIF cihazlarını tara" }
        saveCameraBtn = Button(this).apply { text = "Kamerayı kaydet" }
        multiViewBtn = Button(this).apply { text = "Çoklu canlı görüntüle (en fazla 4)" }
        multiCameraGrid = GridLayout(this).apply {
            columnCount = 2
            visibility = View.GONE
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            )
        }
        savedCamerasView = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        connectBtn = Button(this).apply { text = "Baglan" }
        dvripTestBtn = Button(this).apply { text = "XMEye / iCSee DVRIP girisini test et" }
        statusView = TextView(this).apply { text = "Durum: Hazir" }
        playerView = PlayerView(this).apply {
            useController = false
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                (240 * resources.displayMetrics.density).toInt()
            )
        }

        listOf(modeGroup, serialInput, relayCheck, cameraNameInput, hostInput, portInput, rtspPathInput, channelInput,
            userInput, passInput, subCheck, discoverBtn, saveCameraBtn, savedCamerasView, multiViewBtn, multiCameraGrid, dvripTestBtn, connectBtn, statusView, playerView)
            .forEach { root.addView(it) }

        modeGroup.setOnCheckedChangeListener { _, _ -> updateModeUi() }
        updateModeUi()

        setContentView(ScrollView(this).apply { addView(root) })
        renderSavedCameras()

        saveCameraBtn.setOnClickListener { saveCameraProfile() }
        multiViewBtn.setOnClickListener {
            if (multiPlayers.isNotEmpty()) stopPlayback()
            else startMultiCameraPlayback()
        }

        discoverBtn.setOnClickListener {
            statusView.text = "Durum: Yerel ağda ONVIF cihazları aranıyor..."
            discoverBtn.isEnabled = false
            OnvifDiscovery.discover(this) { devices, error ->
                discoverBtn.isEnabled = true
                when {
                    devices.isNotEmpty() -> {
                        hostInput.setText(devices.first())
                        modeGroup.check(modeDirect.id)
                        statusView.text = "ONVIF cihazı bulundu: ${devices.joinToString(", ")} (ilk cihaz IP alanına aktarıldı)"
                    }
                    error != null -> statusView.text = "ONVIF tarama hatası: $error"
                    else -> statusView.text = "ONVIF cihazı bulunamadı. Kamera aynı Wi-Fi ağında ve ONVIF açık olmalı. IP adresini elle de ekleyebilirsiniz."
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
            if (multiPlayers.isNotEmpty() || player != null || p2pActive) stopPlayback()
            else startPlayback()
        }
    }

    private fun saveCameraProfile() {
        if (isP2p()) {
            statusView.text = "Dahua P2P profilleri için ayrı cihaz profili desteği henüz eklenmedi."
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
        val heading = TextView(this).apply {
            text = "Kayıtlı kameralar / Favoriler"
            textSize = 16f
            setPadding(0, 12, 0, 6)
        }
        savedCamerasView.addView(heading)
        cameraRepository.all().forEach { profile ->
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = android.view.Gravity.CENTER_VERTICAL
            }
            val select = Button(this).apply {
                text = "${profile.name}  (${profile.host})"
                isAllCaps = false
                setOnClickListener {
                    modeGroup.check(modeDirect.id)
                    cameraNameInput.setText(profile.name)
                    hostInput.setText(profile.host)
                    portInput.setText(profile.rtspPort.toString())
                    rtspPathInput.setText(profile.rtspPath)
                    channelInput.setText(profile.channel.toString())
                    userInput.setText(profile.username)
                    passInput.setText(cameraRepository.readPassword(profile.id))
                    subCheck.isChecked = profile.useSubStream
                    statusView.text = "Kamera profili yüklendi: ${profile.name}"
                }
            }
            row.addView(select, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            row.addView(Button(this).apply {
                text = if (profile.isFavorite) "★" else "☆"
                contentDescription = "Favoriyi değiştir"
                setOnClickListener {
                    cameraRepository.setFavorite(profile.id, !profile.isFavorite)
                    renderSavedCameras()
                }
            })
            row.addView(Button(this).apply {
                text = "Sil"
                setOnClickListener {
                    cameraRepository.delete(profile.id)
                    renderSavedCameras()
                }
            })
            savedCamerasView.addView(row)
        }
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
                    (150 * resources.displayMetrics.density).toInt()
                )
            }
            tile.addView(tileStatus)
            tile.addView(tilePlayerView)
            val params = GridLayout.LayoutParams(
                GridLayout.spec(index / 2, 1f),
                GridLayout.spec(index % 2, 1f)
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
                    profile.channel, profile.useSubStream, profile.rtspPath
                )))
            exo.setMediaSource(source)
            exo.playWhenReady = true
            exo.prepare()
        }
        statusView.text = "${profiles.size} kamera için ayrı RTSP bağlantısı başlatıldı. Kamera/ağ kapasitesine bağlı olarak akış sayısı sınırlanabilir."
    }

    private fun buildRtspUrl(
        host: String, port: Int, user: String, pass: String,
        channel: Int, sub: Boolean, pathOverride: String? = null
    ): String {
        val path = pathOverride?.takeIf { it.isNotBlank() }?.let {
            if (it.startsWith("/")) it else "/$it"
        } ?: "/cam/realmonitor?channel=$channel&subtype=${if (sub) 1 else 0}"
        return "rtsp://${Uri.encode(user)}:${Uri.encode(pass)}@$host:$port$path"
    }

    private fun releaseMultiPlayers() {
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
        if (::multiViewBtn.isInitialized) multiViewBtn.text = "Çoklu canlı görüntüle (en fazla 4)"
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

    private fun startPlayback() {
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

        if (!p2p) {
            playRtsp(host, port, user, pass, channel, sub, rtspPath)
            return
        }

        if (!P2pTunnel.available) {
            statusView.text = "Hata: P2P kutuphanesi (libdhp2p.so) APK icinde yok. README'ye bakin."
            connectBtn.text = "Baglan"
            return
        }

        p2pRelayRetried = relay
        startTunnel(serial, relay) { playRtsp("127.0.0.1", P2pTunnel.LOCAL_PORT, user, pass, channel, sub) }
    }

    /** Tuneli acar, hazir olunca onReady'yi cagirir. Dogrudan P2P olmazsa bir kez role ile dener. */
    private fun startTunnel(serial: String, relay: Boolean, onReady: () -> Unit) {
        p2pActive = true
        statusView.text = if (relay) "Durum: P2P (role) baglaniyor..." else "Durum: P2P baglaniyor..."
        if (!P2pTunnel.start(serial, relay)) {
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
                        onReady()
                        watchTunnel()
                    }
                    P2pTunnel.STATUS_ERROR -> {
                        val err = P2pTunnel.lastError()
                        // HTTP 403 is an authorization failure at the Easy4ip service/device.
                        // Switching to relay cannot repair missing channel authorization.
                        val authorizationDenied = err.contains("HTTP 403", ignoreCase = true) ||
                            err.contains("yetkilendirme", ignoreCase = true)
                        if (!authorizationDenied && !relay && !p2pRelayRetried) {
                            p2pRelayRetried = true
                            startTunnel(serial, true, onReady)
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
        val url = buildRtspUrl(host, port, user, pass, channel, sub, pathOverride)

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
                statusView.text = "Hata: ${error.errorCodeName}. Seri no/IP, sifre ve ag erisimini kontrol edin."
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
        handler.removeCallbacksAndMessages(null)
        p2pActive = false
        playerView.player = null
        player?.release()
        player = null
        releaseMultiPlayers()
        P2pTunnel.stop()
        connectBtn.text = "Baglan"
        if (!keepStatus) statusView.text = "Durum: Baglanti kapali"
    }

    override fun onStop() {
        super.onStop()
        stopPlayback()
    }
}
