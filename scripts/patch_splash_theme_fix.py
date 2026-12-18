from pathlib import Path
import re

nl = chr(10)
base = Path("source/bulutkamera-work/app/src/main")
main = base / "java/com/bulut/kamera/MainActivity.kt"
s = main.read_text(encoding="utf-8")
anchor = "import androidx.appcompat.app.AppCompatActivity" + nl
if "import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen" not in s:
    if anchor not in s:
        raise SystemExit("AndroidX AppCompat import anchor missing")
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
def set_item(text, name, value):
    pattern = rf'<item\b(?=[^>]*\bname=["\'](?:android:)?{re.escape(name)}["\'])[^>]*/>'
    item = f'<item name="android:{name}">{value}</item>'
    if re.search(pattern, text):
        return re.sub(pattern, item, text, count=1)
    end = text.find("</style>")
    if end < 0:
        raise SystemExit("Android splash style closing tag not found")
    return text[:end] + "    " + item + nl + text[end:]
t = set_item(t, "windowSplashScreenAnimatedIcon", "@drawable/bulut_splash_logo")
t = set_item(t, "windowSplashScreenBackground", "#2370DC")
t = t.replace('name="android:postSplashScreenTheme"', 'name="postSplashScreenTheme"')
p.write_text(t, encoding="utf-8")
print("Android 12+ splash uses the cloud-camera mark on the app theme blue.")
