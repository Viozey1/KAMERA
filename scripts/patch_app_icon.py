from pathlib import Path
import re

APP = Path("source/bulutkamera-work/app/src/main")
if not APP.is_dir():
    raise SystemExit(f"Android app source not found: {APP}")

# Remove the custom launcher artwork and its manifest references entirely.
for name in ("ic_launcher.png", "ic_launcher.webp", "bulut_splash_logo.png"):
    for p in APP.glob("**/" + name):
        p.unlink(missing_ok=True)

for manifest in APP.glob("**/AndroidManifest.xml"):
    xml = manifest.read_text(encoding="utf-8")
    xml = re.sub(r'\s+android:(?:icon|roundIcon)="[^"]*"', "", xml)
    manifest.write_text(xml, encoding="utf-8")

print("Removed custom launcher and splash logo assets and manifest icon references.")
