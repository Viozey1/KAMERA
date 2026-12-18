from pathlib import Path
import hashlib
import re
import cairosvg

APP = Path("source/bulutkamera-work/app/src/main")
SOURCE = Path("assets/bulut_kamera_app_icon.svg")
EXPECTED_SHA256 = "0a0a8c7714a48d23885f1033c7302b6fbffa1c1617865a66e27c3b11c3207810"

if not APP.is_dir():
    raise SystemExit(f"Android app source not found: {APP}")
if not SOURCE.is_file():
    raise SystemExit(f"Locked Bulut Kamera launcher SVG is missing: {SOURCE}")

logo = SOURCE.read_bytes()
actual = hashlib.sha256(logo).hexdigest()
if actual != EXPECTED_SHA256:
    raise SystemExit("LOGO LOCK: approved launcher artwork changed without approval; build stopped.")

drawable = APP / "res/drawable-nodpi"
drawable.mkdir(parents=True, exist_ok=True)
png_path = drawable / "ic_launcher.png"
cairosvg.svg2png(bytestring=logo, write_to=str(png_path), output_width=512, output_height=512)

manifests = list(APP.glob("**/AndroidManifest.xml"))
if not manifests:
    raise SystemExit("AndroidManifest.xml not found")
for manifest in manifests:
    xml = manifest.read_text(encoding="utf-8")
    start = xml.find("<application")
    end = xml.find(">", start)
    if start < 0 or end < 0:
        continue
    tag = xml[start:end + 1]
    for attr in ("icon", "roundIcon"):
        pattern = rf'android:{attr}="[^"]*"'
        replacement = f'android:{attr}="@mipmap/ic_launcher"'
        if re.search(pattern, tag):
            tag = re.sub(pattern, replacement, tag, count=1)
        else:
            tag = tag[:-1] + f' android:{attr}="@mipmap/ic_launcher">'
    manifest.write_text(xml[:start] + tag + xml[end + 1:], encoding="utf-8")

# Keep the blue rounded-square frame at full size. Never apply an inset to the icon.
mipmap = APP / "res/mipmap-anydpi"
mipmap.mkdir(parents=True, exist_ok=True)
(mipmap / "ic_launcher.xml").write_text(
    '<layer-list xmlns:android="http://schemas.android.com/apk/res/android">'
    '<item android:drawable="@color/launcher_background"/>'
    '<item android:drawable="@drawable/ic_launcher"/>'
    '</layer-list>', encoding="utf-8"
)
adaptive = APP / "res/mipmap-anydpi-v26"
adaptive.mkdir(parents=True, exist_ok=True)
(adaptive / "ic_launcher.xml").write_text(
    '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">'
    '<background android:drawable="@color/launcher_background"/>'
    '<foreground android:drawable="@drawable/ic_launcher"/>'
    '<monochrome android:drawable="@drawable/ic_launcher"/>'
    '</adaptive-icon>', encoding="utf-8"
)
stale_inset = drawable / "ic_launcher_inset.xml"
if stale_inset.exists():
    stale_inset.unlink()

print("LOCKED approved Bulut Kamera icon installed: full-size blue frame, smaller centered white cloud-camera mark.")
