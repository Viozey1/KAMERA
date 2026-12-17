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

# Rounded translucent bubble buttons, excluding checkboxes.
rep("if (view is Button) {", "if (view is Button && view !is android.widget.CompoundButton) {")
s, n = re.subn(r"cornerRadius = 14f \* density\s+setColor\(Color\.rgb\(35, 112, 220\)\)",
               "cornerRadius = 20f * density\n                setColor(Color.argb(38,255,255,255))\n                setStroke(density.toInt().coerceAtLeast(1), Color.argb(100,255,255,255))", s, count=1)
if n != 1:
    raise SystemExit("UI polish: button background style missing")
rep("            view.stateListAnimator = null",
"""            view.stateListAnimator = null
            val lp = view.layoutParams
            if (lp is ViewGroup.MarginLayoutParams && lp.topMargin == 0) {
                lp.topMargin = (8 * density).toInt()
                view.layoutParams = lp
            }""")

# Blue glass theme resources for Android dialogs.
res = base / "res"
(res / "values").mkdir(parents=True, exist_ok=True)
(res / "drawable").mkdir(parents=True, exist_ok=True)
(res / "drawable/bulut_dialog_bg.xml").write_text("""<inset xmlns:android="http://schemas.android.com/apk/res/android" android:inset="20dp">
    <shape android:shape="rectangle">
        <gradient android:angle="315" android:startColor="#09377E" android:centerColor="#1669C4" android:endColor="#3797DC"/>
        <corners android:radius="28dp"/>
    </shape>
</inset>
""", encoding="utf-8")
(res / "drawable/bulut_bubble.xml").write_text("""<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#26FFFFFF"/>
    <stroke android:width="1dp" android:color="#64FFFFFF"/>
    <corners android:radius="20dp"/>
</shape>
""", encoding="utf-8")
(res / "values/bulut_dialog.xml").write_text("""<resources>
    <style name="BulutDialog" parent="android:Theme.Material.Dialog.Alert">
        <item name="android:windowBackground">@drawable/bulut_dialog_bg</item>
        <item name="android:textColorPrimary">#FFFFFF</item>
        <item name="android:textColorSecondary">#D7EDFF</item>
        <item name="android:colorAccent">#9DD8FF</item>
        <item name="android:buttonBarButtonStyle">@style/BulutDialogButton</item>
    </style>
    <style name="BulutDialogButton" parent="android:Widget.Material.Button.Borderless">
        <item name="android:background">@drawable/bulut_bubble</item>
        <item name="android:textColor">#FFFFFF</item>
        <item name="android:textAllCaps">false</item>
        <item name="android:layout_marginStart">8dp</item>
    </style>
</resources>
""", encoding="utf-8")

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
