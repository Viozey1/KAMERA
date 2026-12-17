from pathlib import Path
import re

base = Path("source/bulutkamera-work/app/src/main")
main = base / "java/com/bulut/kamera/MainActivity.kt"
s = main.read_text(encoding="utf-8")


def rep(old, new, count=1):
    global s
    if old not in s:
        raise SystemExit("UI polish anchor missing: " + old[:160])
    s = s.replace(old, new, count)


# 1) Keep the multi-camera grid attached to the visible detail screen.
rep("multiViewBtn, multiCameraGrid, dvripTestBtn).forEach { view ->",
    "multiViewBtn, dvripTestBtn).forEach { view ->")

# 2) Show connection status in the camera detail screen.
rep("        body.addView(detailControls)\n",
    "        body.addView(statusView,LinearLayout.LayoutParams(-1,-2))\n        body.addView(detailControls)\n")
rep("        statusView.visibility=View.GONE\n        connectBtn.visibility=View.GONE",
    "        statusView.visibility=View.VISIBLE\n        connectBtn.visibility=View.GONE")
rep("detailInfo.visibility=View.VISIBLE; statusView.visibility=View.GONE",
    "detailInfo.visibility=View.VISIBLE; statusView.visibility=View.VISIBLE")
rep('infoRow("Durum","Önizleme modu")',
    'detailStateValue=infoRow("Durum","Bağlanıyor")')

# 3) Reflect actual video arrival in the saved-camera indicator.
rep("    private lateinit var detailOverlay: FrameLayout",
    """    private lateinit var detailOverlay: FrameLayout
    private lateinit var detailStateValue: TextView
    private var activeProfileId: String? = null""")
rep("    private fun openSavedCamera(profile: CameraProfile) {",
    """    private fun setLive(id: String, live: Boolean) {
        getSharedPreferences("bulut_live", 0).edit().putBoolean(id, live).apply()
    }

    private fun markLive() {
        activeProfileId?.let { setLive(it, true) }
        if (::detailStateValue.isInitialized) detailStateValue.text = "Görüntü geliyor"
    }

    private fun openSavedCamera(profile: CameraProfile) {""")
rep("        detailOverlay.visibility=View.VISIBLE\n        setDetailFullscreen(false)\n        startPlayback()",
    """        detailOverlay.visibility=View.VISIBLE
        setDetailFullscreen(false)
        activeProfileId=profile.id
        setLive(profile.id,false)
        detailStateValue.text="Bağlanıyor"
        startPlayback()""")
rep("        stopPlayback()\n        detailOverlay.visibility=View.GONE",
    "        stopPlayback()\n        activeProfileId=null\n        renderSavedCameras()\n        detailOverlay.visibility=View.GONE")
rep("setColor(Color.rgb(101,240,176))",
    'setColor(if(getSharedPreferences("bulut_live",0).getBoolean(profile.id,false)) Color.rgb(101,240,176) else Color.rgb(255,82,82))')

s, n = re.subn(r"Player\.STATE_READY\s*->\s*\{",
               "Player.STATE_READY -> {\n                            markLive()", s, count=1)
if n == 0:
    raise SystemExit("UI polish: player ready callback missing")

# 4) Side margins for camera cards and add forms.
rep("savedCamerasView.setPadding(0, (8* density).toInt(), (8* density).toInt(), (14* density).toInt())",
    "savedCamerasView.setPadding((22* density).toInt(), (8* density).toInt(), (12* density).toInt(), (14* density).toInt())")
# Also accept the source's compact spacing variant.
if "savedCamerasView.setPadding((22* density).toInt()" not in s:
    s, n = re.subn(r"savedCamerasView\.setPadding\(0,\s*\(8\s*\*\s*density\)\.toInt\(\),\s*\(8\s*\*\s*density\)\.toInt\(\),\s*\(14\s*\*\s*density\)\.toInt\(\)\)",
                   "savedCamerasView.setPadding((22*density).toInt(), (8*density).toInt(), (12*density).toInt(), (14*density).toInt())", s, count=1)
    if n == 0:
        raise SystemExit("UI polish: saved camera side-margin anchor missing")

s, n = re.subn(r"d\.window\?\.setLayout\(-1,\s*-1\)",
               "d.window?.setLayout(resources.displayMetrics.widthPixels - (32*resources.displayMetrics.density).toInt(), -2); d.window?.decorView?.let { applyBulutButtonStyle(it) }",
               s)
if n == 0:
    raise SystemExit("UI polish: add-form dialog sizing anchor missing")

# 5) Bubble buttons; do not style checkboxes as ordinary buttons.
rep("if (view is Button) {",
    "if (view is Button && view !is android.widget.CompoundButton) {")
s, n = re.subn(r"cornerRadius\s*=\s*14f\s*\*\s*density\s+setColor\(Color\.rgb\(35,\s*112,\s*220\)\)",
               "cornerRadius = 20f * density\n                setColor(Color.argb(38,255,255,255))\n                setStroke(density.toInt().coerceAtLeast(1), Color.argb(100,255,255,255))",
               s, count=1)
if n == 0:
    raise SystemExit("UI polish: button background style anchor missing")
rep("view.stateListAnimator = null",
    """view.stateListAnimator = null
            val lp = view.layoutParams
            if (lp is ViewGroup.MarginLayoutParams && lp.topMargin == 0) {
                lp.topMargin = (8 * density).toInt()
                view.layoutParams = lp
            }""")

# 6) Apply the blue glass theme to system dialogs.
s, n = re.subn(r"android\.app\.AlertDialog\.Builder\((this@MainActivity|this)\)",
               r"android.app.AlertDialog.Builder(\1, R.style.BulutDialog)", s)
if n == 0:
    raise SystemExit("UI polish: no AlertDialog builders found")

s, n = re.subn(
    r'val scanProgress = android\.app\.ProgressDialog\.show\(\s*this@MainActivity,\s*"Wi-Fi ağı taranıyor",\s*"Aynı ağdaki ONVIF kameralar aranıyor\.\.\.",\s*true,\s*false\s*\)',
    '''val scanProgress = android.app.ProgressDialog(this@MainActivity, R.style.BulutDialog).apply {
                setTitle("Wi-Fi ağı taranıyor")
                setMessage("Aynı ağdaki ONVIF kameralar aranıyor...")
                isIndeterminate = true
                setCancelable(false)
                show()
            }''', s)
if n != 1:
    raise SystemExit(f"UI polish: expected one Wi-Fi scan progress dialog, found {n}")

# 7) Keep the floating add button on the home screen and fade the scrollbar.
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
        setContentView(screen)""")

main.write_text(s, encoding="utf-8")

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
print("Applied complete UI polish, camera visibility, and requested button changes.")
