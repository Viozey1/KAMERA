from pathlib import Path
import re

nl = chr(10)
base = Path("source/bulutkamera-work/app/src/main")
main = base / "java/com/bulut/kamera/MainActivity.kt"
s = main.read_text(encoding="utf-8")
anchor = "import androidx.appcompat.app.AppCompatActivity" + nl
s = s.replace(anchor, anchor + "import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen" + nl, 1)
old = '''        super.onCreate(savedInstanceState)
        val splashStartedAt = android.os.SystemClock.uptimeMillis()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            splashScreen.setKeepOnScreenCondition { android.os.SystemClock.uptimeMillis() - splashStartedAt < 2200L }
        }'''
new = '''        val splashStartedAt = android.os.SystemClock.uptimeMillis()
        val splashScreenCompat = installSplashScreen()
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            splashScreenCompat.setKeepOnScreenCondition { android.os.SystemClock.uptimeMillis() - splashStartedAt < 2200L }
        }'''
if old in s:
    s = s.replace(old, new, 1)
elif "splashScreenCompat.setKeepOnScreenCondition" not in s:
    raise SystemExit("AndroidX SplashScreen insertion anchor missing")
main.write_text(s, encoding="utf-8")

scanner = base / "java/com/bulut/kamera/BulutQrCaptureActivity.kt"
q = scanner.read_text(encoding="utf-8")
q = q.replace("com.journeyapps.barcodescanner.R.id.zxing_barcode_scanner", "com.google.zxing.client.android.R.id.zxing_barcode_scanner")
scanner.write_text(q, encoding="utf-8")

app = base.parents[1]
gradle_files = [x for x in (app / "build.gradle.kts", app / "build.gradle") if x.exists()]
if not gradle_files:
    raise SystemExit("App Gradle file missing")
gf = gradle_files[0]
g = gf.read_text(encoding="utf-8")
if "core-splashscreen" not in g:
    pos = g.find("dependencies {")
    if pos < 0:
        raise SystemExit("Gradle dependencies block missing")
    pos += len("dependencies {")
    dep = '    implementation("androidx.core:core-splashscreen:1.0.1")' if gf.name.endswith(".kts") else "    implementation 'androidx.core:core-splashscreen:1.0.1'"
    g = g[:pos] + nl + dep + g[pos:]
    gf.write_text(g, encoding="utf-8")

p = base / "res/values-v31/bulut_splash.xml"
t = p.read_text(encoding="utf-8")
# Replace Android 12+ system splash placeholder with the approved cloud-and-eye logo.
icon_item = '<item name="android:windowSplashScreenAnimatedIcon">@drawable/bulut_splash_logo</item>'
pattern = r"""<item\\b(?=[^>]*\\bname=["'](?:android:)?windowSplashScreenAnimatedIcon["'])[^>]*/>|<item\\b(?=[^>]*\\bname=["'](?:android:)?windowSplashScreenAnimatedIcon["'])[^>]*>.*?</item>"""
if re.search(pattern, t, flags=re.S):
    t = re.sub(pattern, icon_item, t, count=1, flags=re.S)
else:
    style_end = t.find("</style>")
    if style_end < 0:
        raise SystemExit("Android splash style closing tag not found")
    t = t[:style_end] + "    " + icon_item + "\n" + t[style_end:]
t = t.replace('<item name="android:postSplashScreenTheme">@style/Theme.Material3.DayNight.NoActionBar</item>', '')
p.write_text(t, encoding="utf-8")
print("Fixed AndroidX SplashScreen API usage, scanner resource lookup, and splash dependency.")
