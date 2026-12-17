from pathlib import Path
import re

ROOT = Path("source/bulutkamera-work")
MAIN = ROOT / "app/src/main/java/com/bulut/kamera/MainActivity.kt"
RES = ROOT / "app/src/main/res"
MANIFEST = ROOT / "app/src/main/AndroidManifest.xml"
s = MAIN.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    if old not in s:
        raise SystemExit("Requested correction anchor missing: " + old[:140])
    s = s.replace(old, new, count)

# Keep the original launcher artwork; enlarge its existing artwork without redesigning it.
icon = RES / "drawable-nodpi/ic_launcher.png"
if not icon.is_file():
    raise SystemExit("Original launcher PNG is missing")
try:
    from PIL import Image
except ImportError as exc:
    raise SystemExit("Pillow is required to scale the existing launcher artwork") from exc
im = Image.open(icon).convert("RGBA")
bbox = im.getbbox()
if bbox:
    art = im.crop(bbox)
    scale = 1.16
    size = (max(1, round(art.width * scale)), max(1, round(art.height * scale)))
    art = art.resize(size, Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", im.size, (0, 0, 0, 0))
    canvas.alpha_composite(art, ((im.width - art.width)//2, (im.height - art.height)//2))
    canvas.save(icon)
m = MANIFEST.read_text(encoding="utf-8")
m = re.sub(r'android:(icon|roundIcon)="@mipmap/ic_launcher"', r'android:\1="@drawable/ic_launcher"', m)
if '@drawable/ic_launcher' not in m:
    raise SystemExit("Could not restore the original launcher PNG in the manifest")
MANIFEST.write_text(m, encoding="utf-8")

# Move Ev/Ayarlar navigation to the top, below the app title; keep it over normal screens.
rep("    private lateinit var detailOverlay: FrameLayout",
    "    private lateinit var detailOverlay: FrameLayout\n    private lateinit var mainNavBar: LinearLayout\n    private var updateStatusView: TextView? = null")
rep("        val navBar = LinearLayout(this).apply {",
    "        mainNavBar = LinearLayout(this).apply {")
rep("        navBar.addView(homeNav,LinearLayout.LayoutParams(0,-1,1f))",
    "        mainNavBar.addView(homeNav,LinearLayout.LayoutParams(0,-1,1f))")
rep("        navBar.addView(settingsNav,LinearLayout.LayoutParams(0,-1,1f))",
    "        mainNavBar.addView(settingsNav,LinearLayout.LayoutParams(0,-1,1f))")
rep("        screen.addView(navBar,FrameLayout.LayoutParams((236*density).toInt(),(70*density).toInt(),android.view.Gravity.BOTTOM or android.view.Gravity.CENTER_HORIZONTAL).apply {\n            bottomMargin=(14*density).toInt()\n        })",
    "        screen.addView(mainNavBar,FrameLayout.LayoutParams((236*density).toInt(),(70*density).toInt(),android.view.Gravity.TOP or android.view.Gravity.CENTER_HORIZONTAL).apply {\n            topMargin=(80*density).toInt()\n        })")
# Give the top navigation its own space and keep the add button at the bottom-right.
rep("topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt(); rightMargin=(10*density).toInt()",
    "topMargin=(160*density).toInt(); bottomMargin=(24*density).toInt(); rightMargin=(10*density).toInt()")
rep("topMargin=(82*density).toInt()",
    "topMargin=(164*density).toInt()")
rep("lp.topMargin = (78*density).toInt() + y",
    "lp.topMargin = (160*density).toInt() + y")
rep("topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt()",
    "topMargin=(160*density).toInt(); bottomMargin=(24*density).toInt()")
rep("topMargin=(86*density).toInt(); bottomMargin=(105*density).toInt()",
    "topMargin=(160*density).toInt(); bottomMargin=(24*density).toInt()")
rep("fabParams.bottomMargin=(100*density).toInt(); fab.layoutParams=fabParams",
    "fabParams.bottomMargin=(22*density).toInt(); fab.layoutParams=fabParams")

# The navigation remains visible on all regular screens and disappears only in true fullscreen playback.
rep("        detailFullscreen=enabled\n        detailFullscreenControlsVisible=enabled && showControls",
    "        detailFullscreen=enabled\n        detailFullscreenControlsVisible=enabled && showControls\n        if (::mainNavBar.isInitialized) mainNavBar.visibility = if (enabled) View.GONE else View.VISIBLE")

# Show update-check results in Settings rather than only in the hidden home form.
# Keep the update action focused on app releases; remote UI configuration refreshes separately.
s = s.replace('checkForAppUpdate(); refreshRemoteUiSettings()', 'checkForAppUpdate()')
s = s.replace('setOnMenuItemClickListener { checkForAppUpdate(); refreshRemoteUiSettings(); true }',
              'setOnMenuItemClickListener { checkForAppUpdate(); true }')

rep("    private fun checkForAppUpdate() {",
    """    private fun setUpdateStatus(message: String) {
        if (::statusView.isInitialized) statusView.text = message
        updateStatusView?.text = message
    }

    private fun checkForAppUpdate() {""")
s = s.replace('statusView.text = "Güncelleme kontrol ediliyor..."', 'setUpdateStatus("Güncelleme kontrol ediliyor...")')
s = s.replace('statusView.text = "Uygulama güncel. (Derleme $currentBuild)"', 'setUpdateStatus("Uygulama güncel. (Derleme $currentBuild)")')
s = s.replace('statusView.text = "Güncelleme için bir defa uygulama yükleme izni vermen gerekiyor."', 'setUpdateStatus("Güncelleme için bir defa uygulama yükleme izni vermen gerekiyor.")')
s = s.replace('statusView.text = "Güncelleme kontrolü başarısız: ${e.message ?: e.javaClass.simpleName}"', 'setUpdateStatus("Güncelleme kontrolü başarısız: ${e.message ?: e.javaClass.simpleName}")')
s = s.replace('statusView.text = "Android güncelleme onayı açılıyor. Ekrandaki Güncelle düğmesine dokun."', 'setUpdateStatus("Android güncelleme onayı açılıyor. Ekrandaki Güncelle düğmesine dokun.")')
s = s.replace('statusView.text = "Güncelleme kurulamadı: ${e.message ?: e.javaClass.simpleName}"', 'setUpdateStatus("Güncelleme kurulamadı: ${e.message ?: e.javaClass.simpleName}")')
if 'updateStatusView = TextView(this)' not in s:
    anchor = """        settingsPanel.addView(updateSetting)
        settingsPanel.addView(TextView(this).apply {"""
    replacement = """        settingsPanel.addView(updateSetting)
        val updateStatus = TextView(this).apply {
            text = "Henüz güncelleme kontrolü yapılmadı"
            textSize = 13f
            setTextColor(Color.rgb(215,237,255))
            setPadding((4*density).toInt(), (10*density).toInt(), (4*density).toInt(), 0)
        }
        updateStatusView = updateStatus
        settingsPanel.addView(updateStatus)
        settingsPanel.addView(TextView(this).apply {"""
    rep(anchor, replacement)
s = s.replace('setOnClickListener { checkForAppUpdate(); refreshRemoteUiSettings() }',
              'setOnClickListener { setUpdateStatus("Güncelleme kontrol ediliyor..."); checkForAppUpdate(); refreshRemoteUiSettings() }')
MAIN.write_text(s, encoding="utf-8")

# Fix the AndroidX splash theme attribute namespace that previously stopped resource linking.
splash = RES / "values-v31/bulut_splash.xml"
if splash.exists():
    x = splash.read_text(encoding="utf-8")
    x = x.replace('name="android:postSplashScreenTheme"', 'name="postSplashScreenTheme"')
    splash.write_text(x, encoding="utf-8")

print("Restored and enlarged the original launcher artwork; moved navigation to top; hid it only in fullscreen; surfaced update status; fixed splash theme resource.")
