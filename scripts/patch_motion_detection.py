from pathlib import Path

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = p.read_text(encoding="utf-8")

old = '        control("▣","Fotoğraf") { captureCameraSnapshot() }'
new = old + '\n        control("◉","Hareket") { toggleMotionDetection() }'
if old in s:
    s = s.replace(old, new, 1)
elif new not in s:
    raise SystemExit("Motion detection control anchor missing")

anchor = "    private fun setDetailFullscreen(enabled:Boolean, showControls:Boolean=false) {"
methods = r'''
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

'''
if "private fun toggleMotionDetection()" not in s:
    if s.count(anchor) != 1:
        raise SystemExit("Motion method insertion anchor mismatch")
    s = s.replace(anchor, methods + anchor, 1)

p.write_text(s, encoding="utf-8")
print("Experimental preview motion detection patch applied.")
