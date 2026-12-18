from pathlib import Path
import hashlib
import cairosvg

EXPECTED_GIT_BLOB_SHA = "f785d15b39c53905f0a4b06fe3232177ba0af501"
base = Path("source/bulutkamera-work/app/src/main")
source = Path("assets/bulut_kamera_splash.svg")
if not source.is_file():
    raise SystemExit("LOGO LOCK: approved splash SVG is missing.")
data = source.read_bytes()
actual_git_sha = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\\0" + data).hexdigest()
if actual_git_sha != EXPECTED_GIT_BLOB_SHA:
    raise SystemExit("LOGO LOCK: approved splash artwork changed without approval.")
drawable = base / "res/drawable-nodpi"
drawable.mkdir(parents=True, exist_ok=True)
# Render the single approved cloud-camera mark. Android 12+ system splash
# displays it on the blue theme background; do not add a second Activity overlay.
cairosvg.svg2png(bytestring=data, write_to=str(drawable / "bulut_splash_logo.png"),
                 output_width=1024, output_height=680)

# Remove the previous duplicate in-app splash overlay if an older source
# already contains it. The native Android system splash remains the sole
# startup logo, avoiding sequential/repeated logos during launch.
main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = main.read_text(encoding="utf-8")
start_marker = "        // Bulut Kamera splash overlay: full theme-blue screen, centered cloud-camera mark."
if start_marker in s:
    start = s.index(start_marker)
    end_marker = "        }"
    end = s.index(end_marker, s.index("splashOverlay.post", start)) + len(end_marker)
    s = s[:start] + "        setContentView(screen)" + s[end:]
    main.write_text(s, encoding="utf-8")
    print("Removed duplicate in-app splash overlay; native Android splash is the only startup logo.")
else:
    print("No duplicate in-app splash overlay found; native Android splash remains the only startup logo.")
