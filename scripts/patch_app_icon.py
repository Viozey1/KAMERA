from pathlib import Path
import re
import cairosvg

ROOT = Path("source/bulutkamera-work/app/src/main")
SVG = Path("assets/bulut_kamera_app_icon.svg")
if not SVG.is_file():
    raise SystemExit("Approved launcher SVG is missing.")
if not ROOT.is_dir():
    raise SystemExit(f"Android app source not found: {ROOT}")

# Render the approved white-cloud/camera-eye mark on the app's blue tile.
png = cairosvg.svg2png(url=str(SVG), output_width=1024, output_height=1024)
for density, size in [("mdpi",48),("hdpi",72),("xhdpi",96),("xxhdpi",144),("xxxhdpi",192)]:
    folder = ROOT / f"res/mipmap-{density}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ic_launcher.png").write_bytes(cairosvg.svg2png(bytestring=SVG.read_bytes(), output_width=size, output_height=size))
# Keep a full-resolution fallback for launchers and tooling that request a drawable.
folder = ROOT / "res/drawable-nodpi"
folder.mkdir(parents=True, exist_ok=True)
(folder / "bulut_kamera_app_icon.png").write_bytes(png)

# Use the same artwork for both normal and round launcher references.
for manifest in ROOT.glob("**/AndroidManifest.xml"):
    xml = manifest.read_text(encoding="utf-8")
    if 'android:icon=' in xml:
        xml = re.sub(r'android:icon="[^"]*"', 'android:icon="@mipmap/ic_launcher"', xml)
    else:
        xml = xml.replace("<application", '<application android:icon="@mipmap/ic_launcher"', 1)
    if 'android:roundIcon=' in xml:
        xml = re.sub(r'android:roundIcon="[^"]*"', 'android:roundIcon="@mipmap/ic_launcher"', xml)
    manifest.write_text(xml, encoding="utf-8")
print("Installed the approved blue launcher icon with white cloud and camera-eye lens.")
