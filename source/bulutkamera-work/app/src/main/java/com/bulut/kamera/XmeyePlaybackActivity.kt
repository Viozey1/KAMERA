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
        val body = BulutUi.screen(this)
        header = BulutUi.column(this, pad = 0f).apply {
            addView(BulutUi.button(this@XmeyePlaybackActivity, "‹ Geri", onClick = { finish() }))
            addView(BulutUi.label(this@XmeyePlaybackActivity, cfg.name, bold = true))
            info = BulutUi.label(this@XmeyePlaybackActivity, "XMEye P2P")
            addView(info)
        }
        body.addView(header)
        viewer = FrameLayout(this)
        body.addView(viewer, LinearLayout.LayoutParams(-1, 0, 1f))
        status = BulutUi.label(this, "XMEye hazırlanıyor…")
        body.addView(status)
        val actions = BulutUi.column(this, pad = 0f)
        fun action(label: String, call: () -> Unit) {
            actions.addView(BulutUi.button(this, label, onClick = call))
        }
        action("Tam ekran") { setFullscreen(true) }
        action("Ses") {
            val next = !muted
            if (connection?.setMuted(next) == true) {
                muted = next
                toast(if (muted) "Ses kapatma isteği gönderildi" else "Ses açma isteği gönderildi")
            } else toast("Önce canlı kanala bağlanın.")
        }
        action("Fotoğraf") { takePhoto() }
        action("Video kaydı") { connection?.toggleNativeRecording() ?: toast("Önce kameraya bağlanın.") }
        action("Kayıtlar") {
            BulutUi.dialog(this).setTitle("Kayıtlar").setItems(arrayOf("Telefondaki kayıtlar", "Kayıt cihazındaki geçmiş görüntüler")) { _, which ->
                if (which == 0) startActivity(Intent(this, RecordingLibraryActivity::class.java))
                else if (connection?.showRemoteArchive() != true) toast("Önce kameraya bağlanın.")
            }.setNegativeButton("Kapat", null).show()
        }
        action("Görüntü kalitesi") { sub = !sub; restart(); toast(if (sub) "Akıcı" else "Yüksek kalite") }
        action("PTZ") { if (connection?.showPtzControl() != true) toast("Keşfedilmiş canlı bir kanal seçin.") }
        action("Hareket algılama") {
            motion = !motion
            samples = null
            handler.removeCallbacks(motionTick)
            if (motion) handler.post(motionTick)
            toast(if (motion) "Hareket algılama başladı" else "Hareket algılama kapatıldı")
        }
        action("Bağlantı tanılaması") {
            val report = connection?.diagnosticReport() ?: "Oturum açık değil."
            BulutUi.dialog(this).setTitle("XMEye tanılama").setMessage(report).setPositiveButton("Kopyala") { _, _ ->
                val clipboard = getSystemService(CLIPBOARD_SERVICE) as? android.content.ClipboardManager
                clipboard?.setPrimaryClip(android.content.ClipData.newPlainText("XMEye tanılama", report))
            }.setNegativeButton("Kapat", null).show()
        }
        action("Yeniden bağlan") { restart() }
        controls = ScrollView(this).apply { addView(actions) }
        body.addView(controls, LinearLayout.LayoutParams(-1, BulutUi.dpi(this, 220f)))
        setContentView(body)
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
            onReady = { status.text = "Canlı görüntü" },
            onDisconnected = { status.text = "Bağlantı kapalı" },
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
