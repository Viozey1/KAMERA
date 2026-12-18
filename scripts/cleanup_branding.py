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
    s = re.sub(r'\\s+android:(?:icon|roundIcon|logo)="[^"]*"', "", s)
    manifest.write_text(s, encoding="utf-8")

# Remove the old header mark and empty-state logo artwork, preserving labels,
# camera-empty messaging, navigation, and all camera functionality.
if MAIN.is_file():
    s = MAIN.read_text(encoding="utf-8")
    s, n1 = re.subn(
        r'            val logo = FrameLayout\\(this@MainActivity\\)\\.apply \\{.*?'
        r'            addView\\(logo, LinearLayout\\.LayoutParams\\(\\(42\\*density\\)\\.toInt\\(\\), \\(42\\*density\\)\\.toInt\\(\\)\\)\\)\\n',
        "", s, count=1, flags=re.S)
    s, n2 = re.subn(
        r'            val icon = android\\.widget\\.ImageView\\(this@MainActivity\\)\\.apply \\{.*?'
        r'            addView\\(icon, LinearLayout\\.LayoutParams\\(\\(78\\*density\\)\\.toInt\\(\\), \\(62\\*density\\)\\.toInt\\(\\)\\)\\.apply \\{ bottomMargin=\\(18\\*density\\)\\.toInt\\(\\) \\}\\)\\n',
        "", s, count=1, flags=re.S)
    if n1 != 1 or n2 != 1:
        raise SystemExit(f"Branding cleanup anchors mismatch: header={n1}, empty_state={n2}")
    MAIN.write_text(s, encoding="utf-8")

# Fail if any branded drawable or launcher reference remains active.
for p in RES.rglob("*"):
    if p.is_file() and any(k in p.name.lower() for k in
                           ("ic_cloud_camera", "bulut_splash_logo", "bulut_kamera_app_icon")):
        raise SystemExit(f"Branding resource remains: {p}")
print("Legacy app logo, launcher artwork, and custom splash branding removed.")
