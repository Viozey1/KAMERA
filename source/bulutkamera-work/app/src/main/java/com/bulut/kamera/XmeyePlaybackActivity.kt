package com.bulut.kamera

import android.app.Activity
import android.content.Intent
import android.content.pm.ActivityInfo
import android.graphics.Bitmap
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.AtomicFile
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import java.io.File
import java.security.MessageDigest

/** Live JNI and decoder surfaces are confined to the private :funsdk_live process. */
class XmeyePlaybackActivity : Activity() {
    private var config: XmeyeViewerLaunch.Session? = null
    private var connection: XmeyeFunSdkConnection? = null
    private val handler = Handler(Looper.getMainLooper())
    private lateinit var videoContainer: FrameLayout
    private lateinit var detailBody: LinearLayout
    private lateinit var detailRoot: FrameLayout
    private lateinit var expandButton: TextView
    private lateinit var liveIndicator: TextView
    private lateinit var viewer: FrameLayout
    private lateinit var header: LinearLayout
    private lateinit var controls: ScrollView
    private lateinit var status: TextView
    private lateinit var info: TextView
    private var started = false
    private var full = false
    private var sub = true
    private var muted = true
    private var count = 0
    private var pendingPhoto: Bitmap? = null
    private var photoBusy = false
    private var previewBusy = false
    private var motion = false
    private var samples: IntArray? = null
    private var lastMotion = 0L
    private var route = ""
    private var ptz = ""
    private val previewTick = object : Runnable {
        override fun run() {
            if (!started) return
            val cfg = config ?: return
            if (hasWindowFocus() && cfg.previewSeconds > 0 && !(cfg.hideRecents && Build.VERSION.SDK_INT < 33) && !previewBusy && !photoBusy) capturePreview(cfg)
            handler.postDelayed(this, cfg.previewSeconds.coerceAtLeast(1L).coerceAtMost(3600L) * 1000L)
        }
    }
    private val motionTick = object : Runnable {
        override fun run() {
            if (!started || !motion) return
            val current = connection
            if (current != null && hasWindowFocus() && !previewBusy && !photoBusy) {
                current.captureFrame(96, requireSelected = true) { bitmap ->
                    try {
                        if (bitmap != null && connection === current && motion && started) {
                            val next = IntArray(bitmap.width * bitmap.height)
                            bitmap.getPixels(next, 0, bitmap.width, 0, 0, bitmap.width, bitmap.height)
                            val previous = samples
                            if (previous != null && previous.size == next.size && next.isNotEmpty()) {
                                val changed = next.indices.count { i ->
                                    val a = previous[i]; val b = next[i]
                                    kotlin.math.abs((a shr 16 and 255) - (b shr 16 and 255)) +
                                        kotlin.math.abs((a shr 8 and 255) - (b shr 8 and 255)) +
                                        kotlin.math.abs((a and 255) - (b and 255)) > 105
                                }
                                val now = android.os.SystemClock.elapsedRealtime()
                                if (changed.toDouble() / next.size >= 0.12 && now - lastMotion >= 12000) {
                                    lastMotion = now
                                    toast("Kamera görüntüsünde hareket algılandı.")
                                }
                            }
                            samples = next
                        }
                    } finally { bitmap?.recycle() }
                    if (started && motion) handler.postDelayed(this, 1200L)
                }
                return
            }
            handler.postDelayed(this, 1200L)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        config = XmeyeViewerLaunch.consume(intent)
        val cfg = config ?: run { finish(); return }
        sub = cfg.sub
        muted = cfg.muted
        count = cfg.cachedCount
        // Privacy is carried by the launching process in addition to app lifecycle privacy.
        if (cfg.hideRecents) {
            if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)
            else window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        }
        BulutUi.systemBars(window)
        // bulut:video-begin (restore shared camera detail layout)
        val root = BulutUi.mainScreen(this)
        fun dp(v: Int) = BulutUi.dpi(this, v.toFloat())
        val body = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(18), dp(12), dp(18), dp(12)) }
        header = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = android.view.Gravity.CENTER_VERTICAL; setPadding(0, dp(3), 0, dp(12)) }
        header.addView(BulutUi.chip(this, "‹", size = 31f, padH = 0f, padV = 0f, onClick = { if (full) setFullscreen(false) else finish() }), LinearLayout.LayoutParams(dp(44), dp(44)))
        val titles = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(12), 0, 0, 0) }
        titles.addView(BulutUi.label(this, cfg.name, size = 19f, bold = true).apply { maxLines = 1 })
        titles.addView(BulutUi.label(this, "P2P kamera", size = 12f, color = BulutTokens.textDim, padT = 3f))
        header.addView(titles, LinearLayout.LayoutParams(0, -2, 1f))
        val live = BulutUi.chip(this, "● ÇEVRİMDIŞI", size = 9f, padH = 8f, padV = 7f)
        live.setTextColor(BulutTokens.statusOfflineText)
        header.addView(live, LinearLayout.LayoutParams(-2, dp(38)))
        body.addView(header)
        val video = object : FrameLayout(this) {
            override fun onMeasure(w: Int, h: Int) {
                val width = View.MeasureSpec.getSize(w)
                super.onMeasure(w, if (!full && width > 0) View.MeasureSpec.makeMeasureSpec((width * 9f / 16f).toInt(), View.MeasureSpec.EXACTLY) else h)
            }
        }
        video.setBackgroundColor(android.graphics.Color.BLACK)
        viewer = FrameLayout(this)
        video.addView(viewer, FrameLayout.LayoutParams(-1, -1))
        val expand = BulutUi.chip(this, "⛶", size = 23f, padH = 0f, padV = 0f, onClick = { setFullscreen(!full) })
        video.addView(expand, FrameLayout.LayoutParams(dp(44), dp(44), android.view.Gravity.TOP or android.view.Gravity.END).apply { topMargin = dp(10); rightMargin = dp(10) })
        body.addView(video, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(18) })
        status = BulutUi.label(this, "XMEye hazırlanıyor…", size = 12f, color = BulutTokens.textDim, gravity = android.view.Gravity.CENTER)
        body.addView(status)
        val actions = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = android.view.Gravity.CENTER; setPadding(0, dp(8), 0, dp(8)) }
        val details = BulutUi.card(this, padH = 15f, padV = 11f)
        details.addView(BulutUi.label(this, "Bağlantı bilgileri", size = 14f, bold = true, padB = 6f))
        fun row(label: String, value: String): TextView {
            val line = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = android.view.Gravity.CENTER_VERTICAL }
            line.addView(BulutUi.label(this, label, size = 11f), LinearLayout.LayoutParams(0, -2, 1f))
            val text = BulutUi.label(this, value, size = 11f, gravity = android.view.Gravity.END)
            line.addView(text); details.addView(line); return text
        }
        info = row("Durum", "Bağlanıyor")
        row("Bağlantı türü", "P2P")
        row("Görüntü", "Canlı yayın alanı")
        fun action(glyph: String, label: String, call: () -> Unit): TextView {
            val item = BulutUi.card(this, clickable = true, padH = 0f, padV = 0f).apply {
                gravity = android.view.Gravity.CENTER
                isFocusable = true; setOnClickListener { call() }
            }
            val glyphView = BulutUi.label(this, glyph, size = 21f, gravity = android.view.Gravity.CENTER)
            item.addView(glyphView)
            item.addView(BulutUi.label(this, label, size = 10f, padT = 3f, gravity = android.view.Gravity.CENTER))
            actions.addView(item, LinearLayout.LayoutParams(0, dp(60), 1f).apply { leftMargin = dp(4); rightMargin = dp(4) })
            return glyphView
        }
        fun extra(label: String, call: () -> Unit) { details.addView(BulutUi.button(this, label, onClick = call)) }
        action("◖))", "Ses") {
            val next = !muted
            if (connection?.setMuted(next) == true) {
                muted = next
                toast(if (muted) "Ses kapatma isteği gönderildi" else "Ses açma isteği gönderildi")
            } else toast("Önce canlı kanala bağlanın.")
        }
        action("▣", "Fotoğraf") { takePhoto() }
        action("◉", "Hareket") {
            motion = !motion
            samples = null
            handler.removeCallbacks(motionTick)
            if (motion) handler.post(motionTick)
            toast(if (motion) "Hareket algılama başladı" else "Hareket algılama kapatıldı")
        }
        action("●", "Kayıt") { connection?.toggleNativeRecording() ?: toast("Önce kameraya bağlanın.") }
        action("▤", "Kayıtlar") {
            BulutUi.dialog(this).setTitle("Kayıtlar").setItems(arrayOf("Telefondaki kayıtlar", "Kayıt cihazındaki geçmiş görüntüler")) { _, which ->
                if (which == 0) startActivity(Intent(this, RecordingLibraryActivity::class.java))
                else if (connection?.showRemoteArchive() != true) toast("Önce kameraya bağlanın.")
            }.setNegativeButton("Kapat", null).show()
        }
        lateinit var qualityGlyph: TextView
        qualityGlyph = action(if (sub) "SD" else "HD", "Kalite") {
            sub = !sub
            qualityGlyph.text = if (sub) "SD" else "HD"
            restart()
            toast(if (sub) "Akıcı" else "Yüksek kalite")
        }
        extra("XMEye yön kontrolü") { if (connection?.showPtzControl() != true) toast("Keşfedilmiş canlı bir kanal seçin.") }
        extra("XMEye tanılama") {
            val report = connection?.diagnosticReport() ?: "Oturum açık değil."
            BulutUi.dialog(this).setTitle("XMEye tanılama").setMessage(report).setPositiveButton("Kopyala") { _, _ ->
                val clipboard = getSystemService(CLIPBOARD_SERVICE) as? android.content.ClipboardManager
                clipboard?.setPrimaryClip(android.content.ClipData.newPlainText("XMEye tanılama", report))
            }.setNegativeButton("Kapat", null).show()
        }
        extra("Yeniden bağlan") { restart() }
        controls = ScrollView(this).apply {
            addView(LinearLayout(this@XmeyePlaybackActivity).apply {
                orientation = LinearLayout.VERTICAL
                addView(actions)
                addView(details, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(6); bottomMargin = dp(8) })
            })
        }
        body.addView(controls, LinearLayout.LayoutParams(-1, 0, 1f))
        root.addView(body, FrameLayout.LayoutParams(-1, -1))
        videoContainer = video
        detailBody = body
        detailRoot = root
        expandButton = expand
        liveIndicator = live
        setContentView(root)
        // bulut:video-end
        updateInfo()
    }

    private fun updateInfo() {
        if (!::info.isInitialized) return
        info.text = listOf("XMEye P2P", count.takeIf { it > 0 }?.let { "$it kanal" }, route.takeIf { it.isNotBlank() }, ptz.takeIf { it.isNotBlank() }).filterNotNull().joinToString(" • ")
    }

    override fun onStart() {
        super.onStart()
        if (config == null) return
        started = true
        if (config?.keepScreen == true) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        // Do not connect behind the app's PIN dialog.
        if (hasFocus && config?.hideRecents == true) {
            if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)
            else window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        }
        if (hasFocus && started && connection == null && !isFinishing &&
            findViewById<View>(android.R.id.content)?.visibility == View.VISIBLE) connect()
    }

    private fun connect() {
        val cfg = config ?: return
        if (!started || connection != null || !::viewer.isInitialized) return
        val session = XmeyeFunSdkConnection(this, cfg.uid, cfg.username, cfg.password, cfg.channel,
            onStatus = { status.text = it },
            onReady = { status.text = "Canlı görüntü"; liveIndicator.text = "● CANLI" },
            onDisconnected = { status.text = "Bağlantı kapalı"; liveIndicator.text = "● ÇEVRİMDIŞI" },
            onChannelCount = {
                count = it
                setResult(RESULT_OK, Intent().putExtra(XmeyeViewerLaunch.RESULT_CHANNEL_COUNT, it))
                updateInfo()
            },
            onDeviceReachability = { if (it == true) { route = "Cihaz çevrimiçi"; updateInfo() } },
            useSubStream = sub, reconnectEnabled = cfg.reconnect, initiallyMuted = muted,
            cachedChannelCount = count.takeIf { it in 1..64 },
            onPtzCapability = {
                ptz = if (it == XmeyeDeviceCapabilities.Ptz.REPORTED) "PTZ bildirildi" else ""
                updateInfo()
            },
            onNetworkRoute = {
                route = when (it) {
                    XmeyeDeviceCapabilities.Route.P2P -> "P2P"
                    XmeyeDeviceCapabilities.Route.RELAY -> "Aktarım"
                    XmeyeDeviceCapabilities.Route.DIRECT_IP -> "Doğrudan IP"
                    else -> ""
                }
                updateInfo()
            }
        )
        connection = session
        viewer.addView(session, FrameLayout.LayoutParams(-1, -1))
        session.start()
        handler.removeCallbacks(previewTick)
        handler.post(previewTick)
        if (motion) { handler.removeCallbacks(motionTick); handler.post(motionTick) }
    }

    private fun disconnect() {
        handler.removeCallbacks(previewTick)
        handler.removeCallbacks(motionTick)
        val old = connection
        connection = null
        old?.stop()
        if (::viewer.isInitialized) viewer.removeAllViews()
        samples = null
        previewBusy = false
    }

    private fun restart() {
        disconnect()
        if (started && hasWindowFocus()) connect()
    }

    private fun capturePreview(cfg: XmeyeViewerLaunch.Session) {
        val current = connection ?: return
        if (!current.isStreamStarted) return
        previewBusy = true
        current.captureFrame(320) { bitmap ->
            try {
                if (bitmap != null && connection === current && started) {
                    val key = MessageDigest.getInstance("SHA-256").digest(cfg.id.toByteArray(Charsets.UTF_8))
                        .joinToString("") { "%02x".format(it.toInt() and 255) }
                    val dir = File(filesDir, "camera_previews").apply { mkdirs() }
                    val file = AtomicFile(File(dir, "$key.jpg"))
                    val output = file.startWrite()
                    try {
                        check(bitmap.compress(Bitmap.CompressFormat.JPEG, 82, output))
                        file.finishWrite(output)
                    } catch (_: Exception) { file.failWrite(output) }
                }
            } catch (_: Exception) {
                // Preview failure must not stop video.
            } finally { bitmap?.recycle(); previewBusy = false }
        }
    }

    private fun takePhoto() {
        val current = connection ?: return
        if (photoBusy) return
        photoBusy = true
        current.captureFrame(1920, requireSelected = true) { bitmap ->
            if (bitmap == null || connection !== current || !started || isFinishing) {
                bitmap?.recycle()
                photoBusy = false
                toast("Görüntü henüz alınamadı.")
                return@captureFrame
            }
            pendingPhoto = bitmap
            try {
                startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "image/jpeg"
                    putExtra(Intent.EXTRA_TITLE, "Bulut-Kamera-${System.currentTimeMillis()}.jpg")
                }, PHOTO)
            } catch (_: Exception) {
                pendingPhoto?.recycle(); pendingPhoto = null; photoBusy = false
            }
        }
    }

    @Deprecated("Activity result compatibility")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != PHOTO) return
        val bitmap = pendingPhoto
        pendingPhoto = null
        photoBusy = false
        try {
            if (resultCode == RESULT_OK && bitmap != null) {
                val uri = data?.data ?: return
                contentResolver.openOutputStream(uri)?.use { check(bitmap.compress(Bitmap.CompressFormat.JPEG, 92, it)) }
                    ?: error("Dosya açılamadı")
                toast("Kamera görüntüsü kaydedildi.")
            }
        } catch (_: Exception) { toast("Görüntü kaydedilemedi.") }
        finally { bitmap?.recycle() }
    }

    // bulut:video-begin (fullscreen video; not theme styling)
    private fun setFullscreen(value: Boolean) {
        full = value
        if (value && videoContainer.parent === detailBody) {
            detailBody.removeView(videoContainer)
            detailRoot.addView(videoContainer, FrameLayout.LayoutParams(-1, -1))
        } else if (!value && videoContainer.parent === detailRoot) {
            detailRoot.removeView(videoContainer)
            detailBody.addView(videoContainer, 1, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = BulutUi.dpi(this@XmeyePlaybackActivity, 18f) })
        }
        expandButton.text = if (value) "×" else "⛶"
        videoContainer.requestLayout()
        header.visibility = if (value) View.GONE else View.VISIBLE
        controls.visibility = if (value) View.GONE else View.VISIBLE
        status.visibility = if (value) View.GONE else View.VISIBLE
        requestedOrientation = if (value) ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE else ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
        window.decorView.systemUiVisibility = if (value) View.SYSTEM_UI_FLAG_FULLSCREEN or
            View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY else 0
    }
    // bulut:video-end

    @Deprecated("Back closes fullscreen before leaving the viewer")
    override fun onBackPressed() { if (full) setFullscreen(false) else finish() }

    override fun finish() {
        if (config != null) setResult(RESULT_OK, Intent().putExtra(XmeyeViewerLaunch.RESULT_CHANNEL_COUNT, count))
        super.finish()
    }

    override fun onStop() {
        started = false
        disconnect()
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        super.onStop()
    }

    override fun onDestroy() {
        disconnect()
        handler.removeCallbacksAndMessages(null)
        pendingPhoto?.recycle()
        pendingPhoto = null
        config = null
        super.onDestroy()
    }

    private fun toast(message: String) = Toast.makeText(this, message, Toast.LENGTH_SHORT).show()
    companion object { private const val PHOTO = 7543 }
}
