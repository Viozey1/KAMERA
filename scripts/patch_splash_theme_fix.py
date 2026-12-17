from pathlib import Path
import re

base = Path("source/bulutkamera-work/app/src/main")
main = base / "java/com/bulut/kamera/MainActivity.kt"
s = main.read_text(encoding="utf-8")
s = s.replace("import androidx.appcompat.app.AppCompatActivity\\n", "import androidx.appcompat.app.AppCompatActivity\\nimport androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen\\n", 1)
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
if old not in s:
    if "splashScreenCompat.setKeepOnScreenCondition" not in s:
        raise SystemExit("AndroidX SplashScreen insertion anchor missing")
s = s.replace(old, new, 1)
main.write_text(s, encoding="utf-8")

scanner = base / "java/com/bulut/kamera/BulutQrCaptureActivity.kt"
q = scanner.read_text(encoding="utf-8")
q = q.replace("com.journeyapps.barcodescanner.R.id.zxing_barcode_scanner", "R.id.zxing_barcode_scanner")
scanner.write_text(q, encoding="utf-8")

app = base.parents[1]
gradle_files = [x for x in (app / "build.gradle.kts", app / "build.gradle") if x.exists()]
if not gradle_files:
    raise SystemExit("App Gradle file missing")
gf = gradle_files[0]
g = gf.read_text(encoding="utf-8")
if "core-splashscreen" not in g:
    dep = '    implementation("androidx.core:core-splashscreen:1.0.1")\\n' if gf.name.endswith(".kts") else "    implementation 'androidx.core:core-splashscreen:1.0.1'\\n"
    m = re.search(r"dependencies\\s*\\{", g)
    if not m:
        raise SystemExit("Gradle dependencies block missing")
    g = g[:m.end()] + "\\n" + dep + g[m.end():]
    gf.write_text(g, encoding="utf-8")

# The AndroidX compatibility splash uses the same platform theme but does not
# require the non-platform postSplashScreenTheme attribute.
p = base / "res/values-v31/bulut_splash.xml"
t = p.read_text(encoding="utf-8")
t = t.replace('<item name="android:postSplashScreenTheme">@style/Theme.Material3.DayNight.NoActionBar</item>', '')
p.write_text(t, encoding="utf-8")
print("Fixed AndroidX SplashScreen API usage, scanner resource lookup, and splash dependency.")
