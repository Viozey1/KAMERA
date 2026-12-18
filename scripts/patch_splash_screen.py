from pathlib import Path
import re

base = Path("source/bulutkamera-work/app/src/main")
# Remove any prior in-app overlay block if present.
main = base / "java/com/bulut/kamera/MainActivity.kt"
s = main.read_text(encoding="utf-8")
start_marker = "        // Bulut Kamera splash overlay: full theme-blue screen, centered cloud-camera mark."
if start_marker in s:
    start = s.index(start_marker)
    end = s.index("        }", s.index("splashOverlay.post", start)) + len("        }")
    s = s[:start] + "        setContentView(screen)" + s[end:]
    main.write_text(s, encoding="utf-8")

# Delete generated custom splash art.
for p in base.glob("**/bulut_splash_logo.*"):
    p.unlink(missing_ok=True)

# Android 12+ still owns a brief system transition, but display no custom logo.
p = base / "res/values-v31/bulut_splash.xml"
if p.is_file():
    t = p.read_text(encoding="utf-8")
    t = re.sub(r'<item\b(?=[^>]*\bname="(?:android:)?windowSplashScreenAnimatedIcon")[^>]*/>', '<item name="android:windowSplashScreenAnimatedIcon">@android:color/transparent</item>', t)
    if "windowSplashScreenAnimatedIcon" not in t:
        t = t.replace("</style>", '    <item name="android:windowSplashScreenAnimatedIcon">@android:color/transparent</item>\n</style>')
    t = re.sub(r'<item\b(?=[^>]*\bname="(?:android:)?windowSplashScreenIconBackgroundColor")[^>]*/>', '<item name="android:windowSplashScreenIconBackgroundColor">@android:color/transparent</item>', t)
    t = t.replace("</style>", '    <item name="android:windowSplashScreenIconBackgroundColor">@android:color/transparent</item>\n</style>') if "windowSplashScreenIconBackgroundColor" not in t else t
    p.write_text(t, encoding="utf-8")

# Do not keep the system splash on screen for an artificial delay.
print("Removed custom splash logo and in-app splash overlay.")
