from pathlib import Path
import re

base = Path("source/bulutkamera-work/app/src/main")
main = base / "java/com/bulut/kamera/MainActivity.kt"
s = main.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    if old not in s:
        raise SystemExit("UI polish anchor missing: " + old[:120])
    s = s.replace(old, new, count)

# Keep the live grid attached to the detail viewer.
rep("multiViewBtn, multiCameraGrid, dvripTestBtn).forEach { view ->",
    "multiViewBtn, dvripTestBtn).forEach { view ->")

# Show connection diagnostics inside the camera detail screen.
rep("        body.addView(detailViewer,LinearLayout.LayoutParams(-1,viewerHeight).apply { bottomMargin=dp(18) })\n",
    "        body.addView(detailViewer,LinearLayout.LayoutParams(-1,viewerHeight).apply { bottomMargin=dp(18) })\n        body.addView(statusView,LinearLayout.LayoutParams(-1,-2))\n")
rep("        statusView.visibility=View.GONE\n        connectBtn.visibility=View.GONE",
    "        statusView.visibility=View.VISIBLE\n        connectBtn.visibility=View.GONE")
rep("detailInfo.visibility=View.VISIBLE; statusView.visibility=View.GONE",
    "detailInfo.visibility=View.VISIBLE; statusView.visibility=View.VISIBLE")
rep('        infoRow("Durum","Önizleme modu")',
    '        detailStateValue=infoRow("Durum","Bağlanıyor")')

rep("    private lateinit var detailOverlay: FrameLayout",
    "    private lateinit var detailOverlay: FrameLayout\n    private lateinit var detailStateValue: TextView\n    private var activeProfileId: String? = null")
rep("    private fun openSavedCamera(profile: CameraProfile) {",
"""    private fun setLive(id: String, live: Boolean) {
        getSharedPreferences("bulut_live", 0).edit().putBoolean(id, live).apply()
    }

    private fun markLive() {
        activeProfileId?.let { setLive(it, true) }
        if (::detailStateValue.isInitialized) detailStateValue.text = "Görüntü geliyor"
    }

    private fun openSavedCamera(profile: CameraProfile) {""")
rep("        detailOverlay.visibility=View.VISIBLE\n        detailLiveHandler.removeCallbacks(detailLivePoll)\n        detailLiveHandler.post(detailLivePoll)\n        setDetailFullscreen(false)\n        startPlayback()",
    "        detailOverlay.visibility=View.VISIBLE\n        detailLiveHandler.removeCallbacks(detailLivePoll)\n        detailLiveHandler.post(detailLivePoll)\n        activeProfileId=profile.id\n        setLive(profile.id,false)\n        detailStateValue.text=\"Bağlanıyor\"\n        setDetailFullscreen(false)\n        startPlayback()")
rep("        stopPlayback()\n        detailOverlay.visibility=View.GONE",
    "        stopPlayback()\n        activeProfileId=null\n        renderSavedCameras()\n        detailOverlay.visibility=View.GONE")

# The card indicator reflects whether a frame was rendered in the latest session.
rep("background=GradientDrawable().apply { shape=GradientDrawable.OVAL; setColor(Color.rgb(101,240,176)) }",
    'background=GradientDrawable().apply { shape=GradientDrawable.OVAL; setColor(if(getSharedPreferences("bulut_live",0).getBoolean(profile.id,false)) Color.rgb(101,240,176) else Color.rgb(255,82,82)) }')
if "override fun onRenderedFirstFrame()" in s:
    s = s.replace("override fun onRenderedFirstFrame() {",
                  "override fun onRenderedFirstFrame() {\n                    if (p2p) markLive()", 1)
else:
    raise SystemExit("UI polish: rendered-frame callback missing")

# Card spacing.
rep("savedCamerasView.setPadding(0, (8*density).toInt(), (8*density).toInt(), (14*density).toInt())",
    "savedCamerasView.setPadding((22*density).toInt(), (8*density).toInt(), (12*density).toInt(), (14*density).toInt())")

# Dialog dimensions and theme.
s = re.sub(r"android\.app\.AlertDialog\.Builder\((this@MainActivity|this)\)",
           r"android.app.AlertDialog.Builder(\1, R.style.BulutDialog)", s)
s = s.replace("d.window?.setLayout(-1,-1)",
              "d.window?.setLayout(resources.displayMetrics.widthPixels - (32*resources.displayMetrics.density).toInt(), -2)")
old_progress = """val scanProgress = android.app.ProgressDialog.show(
                this@MainActivity, "Wi-Fi ağı taranıyor",
                "Aynı ağdaki ONVIF kameralar aranıyor...", true, false
            )"""
new_progress = """val scanProgress = android.app.ProgressDialog(this@MainActivity, R.style.BulutDialog).apply {
                setTitle("Wi-Fi ağı taranıyor")
                setMessage("Aynı ağdaki ONVIF kameralar aranıyor...")
                isIndeterminate = true
                setCancelable(false)
                show()
            }"""
if old_progress in s:
    s = s.replace(old_progress, new_progress, 1)
elif "ProgressDialog(this@MainActivity, R.style.BulutDialog)" not in s:
    raise SystemExit("UI polish: Wi-Fi scan progress dialog missing")

# Button appearance is owned only by BulutVisualSystem and BulutTheme.

# Dialog appearance is defined only by scripts/patch_design_system.py.

# Floating add button remains on the home screen only; fade the scrollbar while idle.
rep("        setContentView(screen)",
"""        fun syncFab() {
            val wanted = if (detailOverlay.visibility != View.VISIBLE && screen.hasWindowFocus()) View.VISIBLE else View.GONE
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
        setContentView(screen)""")

main.write_text(s, encoding="utf-8")
print("Applied complete requested UI polish and detail-view visibility fixes.")
