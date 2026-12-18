from pathlib import Path
import re

ROOT = Path("source/bulutkamera-work/app/src/main")
RES = ROOT / "res"
MAIN = ROOT / "java/com/bulut/kamera/MainActivity.kt"

if not ROOT.is_dir():
    raise SystemExit(f"Android source not found: {ROOT}")

# Remove legacy branding artwork and all launcher image variants.
for pattern in ("ic_cloud_camera_mark.*", "ic_cloud_camera_outline.*",
                "bulut_splash_logo.*", "bulut_kamera_app_icon.*"):
    for p in RES.rglob(pattern):
        if p.is_file():
            p.unlink()

for folder_name in ("mipmap-*", "drawable*"):
    for folder in RES.glob(folder_name):
        if folder.is_dir():
            for p in folder.glob("ic_launcher*"):
                if p.is_file():
                    p.unlink()

for p in (RES / "values/colors_launcher.xml",
          RES / "values-v31/bulut_splash.xml"):
    if p.exists():
        p.unlink()

# Remove any custom launcher/splash references from every manifest.
for manifest in ROOT.rglob("AndroidManifest.xml"):
    s = manifest.read_text(encoding="utf-8")
    s = re.sub(r'\s+android:(?:icon|roundIcon|logo)="[^"]*"', "", s)
    manifest.write_text(s, encoding="utf-8")

# Preserve existing in-app logo views; the installer recreates their drawable names from the newly approved artwork.
print("Removed legacy artwork files while preserving in-app logo views for the approved replacement.")
