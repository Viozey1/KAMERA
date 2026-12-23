package com.bulut.kamera

import android.app.Activity
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.View
import android.view.WindowManager
import android.widget.GridLayout
import android.widget.FrameLayout
import android.widget.LinearLayout

/** Independent-device monitor; one muted stream per device. Lives outside the main app process. */
class XmeyeMultiPlaybackActivity : Activity() {
    private var configs: List<XmeyeViewerLaunch.Session> = emptyList()
    private val handler = Handler(Looper.getMainLooper())
    private val sessions = mutableListOf<XmeyeFunSdkConnection>()
    private lateinit var grid: GridLayout
    private var active = false
    private var running = false
    private var generation = 0

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        configs = XmeyeViewerLaunch.consumeMulti(intent).orEmpty()
        if (configs.isEmpty()) { finish(); return }
        BulutUi.systemBars(window)
        val screen = BulutUi.screen(this)
        screen.addView(BulutUi.button(this, "‹ Geri", onClick = { finish() }))
        screen.addView(BulutUi.label(this, "XMEye çoklu görüntüleme", bold = true))
        grid = GridLayout(this).apply {
            columnCount = 2
            rowCount = (configs.size + 1) / 2
        }
        screen.addView(grid, LinearLayout.LayoutParams(-1, 0, 1f))
        screen.addView(BulutUi.button(this, "Yeniden bağlan", onClick = { disconnect(); if (active && hasWindowFocus()) connect() }))
        setContentView(screen)
    }

    override fun onStart() {
        super.onStart()
        active = true
        if (configs.any { it.keepScreen }) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus && configs.any { it.hideRecents }) {
            if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)
            else window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        }
        if (hasFocus && active && !running && !isFinishing &&
            findViewById<View>(android.R.id.content)?.visibility == View.VISIBLE) connect()
    }

    private fun connect() {
        if (!active || running || !::grid.isInitialized || configs.isEmpty()) return
        running = true
        val epoch = ++generation
        grid.removeAllViews()
        for ((index, cfg) in configs.withIndex()) {
            val tile = BulutUi.column(this, pad = 4f)
            tile.addView(BulutUi.label(this, cfg.name, bold = true))
            val status = BulutUi.label(this, "Bekleniyor")
            tile.addView(status)
            val surface = FrameLayout(this)
            tile.addView(surface, LinearLayout.LayoutParams(-1, 0, 1f))
            grid.addView(tile, GridLayout.LayoutParams(GridLayout.spec(index / 2, 1f), GridLayout.spec(index % 2, 1f)).apply {
                width = 0
                height = 0
            })
            // Stagger SDK login; callbacks must belong to this registration and generation.
            handler.postDelayed({
                if (!active || !running || generation != epoch) return@postDelayed
                val session = XmeyeFunSdkConnection(this, cfg.uid, cfg.username, cfg.password, cfg.channel,
                    onStatus = { if (generation == epoch) status.text = it },
                    onReady = { if (generation == epoch) status.text = "Canlı" },
                    onDisconnected = { if (generation == epoch) status.text = "Bağlantı kapalı" },
                    onChannelCount = {},
                    onDeviceReachability = {},
                    useSubStream = true, reconnectEnabled = cfg.reconnect, initiallyMuted = true,
                    cachedChannelCount = cfg.cachedCount.takeIf { it in 1..64 },
                    multiPreviewOnly = true
                )
                sessions.add(session)
                surface.addView(session, FrameLayout.LayoutParams(-1, -1))
                session.start()
            }, index * 1200L)
        }
    }

    private fun disconnect() {
        running = false
        ++generation
        handler.removeCallbacksAndMessages(null)
        sessions.forEach { it.stop() }
        sessions.clear()
        if (::grid.isInitialized) grid.removeAllViews()
    }

    override fun finish() {
        if (configs.isNotEmpty()) setResult(RESULT_OK)
        super.finish()
    }

    override fun onStop() {
        active = false
        disconnect()
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        super.onStop()
    }

    override fun onDestroy() {
        disconnect()
        configs = emptyList()
        super.onDestroy()
    }
}
