from pathlib import Path
import re

base = Path("source/bulutkamera-work/app/src/main")
main = base / "java/com/bulut/kamera/MainActivity.kt"
s = main.read_text(encoding="utf-8")
# Remove the artificial minimum splash hold; let Android hand off immediately.
s = re.sub(r'\s*if \(Build\.VERSION\.SDK_INT >= Build\.VERSION_CODES\.S\) \{\s*splashScreen(?:Compat)?\.setKeepOnScreenCondition \{[^}]*\}\s*\}', "", s)
s = s.replace("val splashStartedAt = android.os.SystemClock.uptimeMillis()", "")
main.write_text(s, encoding="utf-8")

# Keep the existing QR scanner compatibility fix, unrelated to branding.
scanner = base / "java/com/bulut/kamera/BulutQrCaptureActivity.kt"
q = scanner.read_text(encoding="utf-8")
q = q.replace("com.journeyapps.barcodescanner.R.id.zxing_barcode_scanner", "com.google.zxing.client.android.R.id.zxing_barcode_scanner")
scanner.write_text(q, encoding="utf-8")

p = base / "res/values-v31/bulut_splash.xml"
if p.is_file():
    t = p.read_text(encoding="utf-8")
    t = re.sub(r'<item\b(?=[^>]*\bname="(?:android:)?windowSplashScreenAnimatedIcon")[^>]*/>', '<item name="android:windowSplashScreenAnimatedIcon">@android:color/transparent</item>', t)
    t = t.replace('name="android:postSplashScreenTheme"', 'name="postSplashScreenTheme"')
    p.write_text(t, encoding="utf-8")
print("Disabled forced splash hold and custom splash artwork.")
