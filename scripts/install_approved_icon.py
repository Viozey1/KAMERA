from pathlib import Path
import re
from PIL import Image

REPO = Path(".")
ICON = REPO / "1000063709.png"
ROOT = Path("source/bulutkamera-work/app/src/main")
RES = ROOT / "res"

if not ICON.is_file():
    raise SystemExit("1000063709.png not found in repository root")
if not ROOT.is_dir():
    raise SystemExit(f"Android source not found: {ROOT}")

image = Image.open(ICON).convert("RGBA")
if image.width != image.height:
    raise SystemExit(f"App icon must be square; got {image.width}x{image.height}")

# Preserve the exact uploaded artwork; only resize for Android density buckets.
for density, size in {
    "mdpi": 48, "hdpi": 72, "xhdpi": 96,
    "xxhdpi": 144, "xxxhdpi": 192,
}.items():
    folder = RES / f"mipmap-{density}"
    folder.mkdir(parents=True, exist_ok=True)
    image.resize((size, size), Image.Resampling.LANCZOS).save(folder / "ic_launcher.png", optimize=True)
    image.resize((size, size), Image.Resampling.LANCZOS).save(folder / "ic_launcher_round.png", optimize=True)

# Keep one unchanged high-resolution copy for in-app branding and splash use.
nd = RES / "drawable-nodpi"
nd.mkdir(parents=True, exist_ok=True)
image.save(nd / "app_logo.png", optimize=True)

# Recreate legacy in-app and splash resource names from the same uploaded artwork.
for resource_name in ("ic_cloud_camera_mark.png", "ic_cloud_camera_outline.png", "bulut_splash_logo.png", "bulut_kamera_app_icon.png"):
    image.save(nd / resource_name, optimize=True)

# Re-enable the same single uploaded icon in the Android application manifest.
for manifest in ROOT.rglob("AndroidManifest.xml"):
    content = manifest.read_text(encoding="utf-8")
    app = re.search(r"<application\b[^>]*>", content, flags=re.S)
    if not app:
        continue
    tag = app.group(0)
    tag = re.sub(r'\s+android:(?:icon|roundIcon|logo)="[^"]*"', "", tag)
    tag = tag[:-1] + ' android:icon="@mipmap/ic_launcher" android:roundIcon="@mipmap/ic_launcher_round">'
    content = content[:app.start()] + tag + content[app.end():]
    manifest.write_text(content, encoding="utf-8")

# Fail closed if any density bucket or manifest did not receive the selected icon.
for density in ("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi"):
    for name in ("ic_launcher.png", "ic_launcher_round.png"):
        if not (RES / f"mipmap-{density}" / name).is_file():
            raise SystemExit(f"Missing generated launcher resource: {density}/{name}")
for manifest in ROOT.rglob("AndroidManifest.xml"):
    if "<application" in manifest.read_text(encoding="utf-8") and 'android:icon="@mipmap/ic_launcher"' not in manifest.read_text(encoding="utf-8"):
        raise SystemExit(f"Launcher icon not assigned in {manifest}")
# Android's anydpi adaptive-icon XML takes precedence over the density PNGs on modern launchers.
# Remove those templates so Android resolves the exact uploaded bitmap from mipmap-* instead.
for adaptive_dir in (RES / "mipmap-anydpi", RES / "mipmap-anydpi-v26"):
    for adaptive_name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        adaptive_file = adaptive_dir / adaptive_name
        if adaptive_file.exists():
            adaptive_file.unlink()

# Remove stale monochrome/foreground layers that can cause launchers to show a different mark.
for stale_name in ("ic_launcher_foreground.xml", "ic_launcher_monochrome.xml"):
    stale_file = RES / "drawable" / stale_name
    if stale_file.exists():
        stale_file.unlink()

print("Installed the single approved 1000063709.png as Android launcher artwork in all density buckets.")
