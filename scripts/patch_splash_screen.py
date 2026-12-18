from pathlib import Path
import re
import cairosvg

ROOT = Path("source/bulutkamera-work/app/src/main")
SVG = Path("assets/bulut_kamera_splash.svg")
if not ROOT.is_dir() or not SVG.is_file():
    raise SystemExit("Android source or approved splash SVG is missing.")

# Native Android 12+ splash: theme-blue canvas with the white cloud/camera-eye mark.
out = ROOT / "res/drawable-nodpi"
out.mkdir(parents=True, exist_ok=True)
(out / "bulut_splash_logo.png").write_bytes(
    cairosvg.svg2png(url=str(SVG), output_width=720, output_height=478)
)

# Remove any previous custom in-app overlay so Android shows only one native splash.
main = ROOT / "java/com/bulut/kamera/MainActivity.kt"
if main.is_file():
    s = main.read_text(encoding="utf-8")
    marker = "        // Bulut Kamera splash overlay: full theme-blue screen, centered cloud-camera mark."
    if marker in s:
        start = s.index(marker)
        end_marker = "        splashOverlay.post"
        if end_marker in s[start:]:
            end = s.index("        }", s.index(end_marker, start)) + len("        }")
            s = s[:start] + "        setContentView(screen)" + s[end:]
            main.write_text(s, encoding="utf-8")

# Update the Android 12 splash style without changing the app's normal theme.
p = ROOT / "res/values-v31/bulut_splash.xml"
if p.is_file():
    t = p.read_text(encoding="utf-8")
    def item(name, value, text):
        pat = r'<item\\b(?=[^>]*\\bname="(?:android:)?' + re.escape(name) + r'")[^>]*>.*?</item>|<item\\b(?=[^>]*\\bname="(?:android:)?' + re.escape(name) + r'")[^>]*/>'
        replacement = f'<item name="android:{name}">{value}</item>'
        if re.search(pat, text, flags=re.S):
            return re.sub(pat, replacement, text, count=1, flags=re.S)
        return text.replace("</style>", f"    {replacement}\\n</style>")
    t = item("windowSplashScreenBackground", "#087CFF", t)
    t = item("windowSplashScreenAnimatedIcon", "@drawable/bulut_splash_logo", t)
    t = item("windowSplashScreenIconBackgroundColor", "@android:color/transparent", t)
    t = t.replace('name="android:postSplashScreenTheme"', 'name="postSplashScreenTheme"')
    p.write_text(t, encoding="utf-8")
print("Installed native splash with theme-blue background and white cloud/camera-eye logo.")
