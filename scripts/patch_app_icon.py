from pathlib import Path
import re
import cairosvg

ROOT = Path("source/bulutkamera-work/app/src/main")
RES = ROOT / "res"
SVG = Path("assets/bulut_kamera_app_icon.svg")

if not SVG.is_file():
    raise SystemExit("Approved launcher SVG is missing.")
if not ROOT.is_dir() or not RES.is_dir():
    raise SystemExit(f"Android app resources not found: {RES}")

# Remove Android adaptive-icon definitions and legacy layers first. Android 8+
# prefers mipmap-anydpi-v26 XML over density PNGs, which was allowing the
# original artwork to override the replacement icon.
legacy = [
    RES / "mipmap-anydpi-v26/ic_launcher.xml",
    RES / "mipmap-anydpi-v26/ic_launcher_round.xml",
    RES / "mipmap-anydpi/ic_launcher.xml",
    RES / "mipmap-anydpi/ic_launcher_round.xml",
    RES / "drawable/ic_launcher_background.xml",
    RES / "drawable/ic_launcher_foreground.xml",
    RES / "drawable-nodpi/ic_launcher_background.xml",
    RES / "drawable-nodpi/ic_launcher_foreground.xml",
]
for path in legacy:
    if path.exists():
        path.unlink()

# Remove all previous launcher-name variants in density folders. The exact
# new ic_launcher.png files are written immediately afterwards.
for folder in RES.glob("mipmap-*"):
    if folder.is_dir():
        for path in folder.glob("ic_launcher*"):
            if path.is_file():
                path.unlink()

# Remove any other stale drawable launcher layers, including bitmap variants.
for folder in RES.glob("drawable*"):
    if folder.is_dir():
        for path in folder.glob("ic_launcher*"):
            if path.is_file():
                path.unlink()

# Render and install the approved blue tile with the white cloud-camera mark.
svg_bytes = SVG.read_bytes()
for density, size in [("mdpi", 48), ("hdpi", 72), ("xhdpi", 96),
                      ("xxhdpi", 144), ("xxxhdpi", 192)]:
    folder = RES / f"mipmap-{density}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ic_launcher.png").write_bytes(
        cairosvg.svg2png(bytestring=svg_bytes, output_width=size, output_height=size)
    )

drawable = RES / "drawable-nodpi"
drawable.mkdir(parents=True, exist_ok=True)
(drawable / "bulut_kamera_app_icon.png").write_bytes(
    cairosvg.svg2png(bytestring=svg_bytes, output_width=1024, output_height=1024)
)

# Force both launcher attributes to the new raster resource, including manifests
# in flavor/source-set folders, and remove obsolete logo attributes.
manifests = list(ROOT.rglob("AndroidManifest.xml"))
if not manifests:
    raise SystemExit("AndroidManifest.xml not found; launcher icon was not linked.")
for manifest in manifests:
    xml = manifest.read_text(encoding="utf-8")
    xml, count_icon = re.subn(r'android:icon="[^"]*"', 'android:icon="@mipmap/ic_launcher"', xml)
    if count_icon == 0:
        xml = xml.replace("<application", '<application android:icon="@mipmap/ic_launcher"', 1)
    xml, count_round = re.subn(r'android:roundIcon="[^"]*"', 'android:roundIcon="@mipmap/ic_launcher"', xml)
    if count_round == 0:
        xml = re.sub(r'(<application\b)', r'\1 android:roundIcon="@mipmap/ic_launcher"', xml, count=1)
    xml = re.sub(r'\s+android:logo="[^"]*"', "", xml)
    manifest.write_text(xml, encoding="utf-8")

# Fail loudly if a higher-priority adaptive icon can still restore old artwork.
for path in (RES / "mipmap-anydpi-v26").glob("ic_launcher*.xml") if (RES / "mipmap-anydpi-v26").exists() else []:
    raise SystemExit(f"Legacy adaptive launcher icon remains: {path}")

print("Removed legacy/adaptive launcher icon assets and installed new blue cloud-camera PNGs.")
