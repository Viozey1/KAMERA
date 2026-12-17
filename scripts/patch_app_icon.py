from pathlib import Path
import hashlib
import re

APP = Path("source/bulutkamera-work/app/src/main")
SOURCE = Path("assets/bulut_kamera_app_icon.xml")
EXPECTED_SHA256 = "db304073706582469b254e0c89fffb5b9d3e9e621b904c2aef59db2726ddd710"

if not APP.is_dir():
    raise SystemExit(f"Android app source not found: {APP}")
if not SOURCE.is_file():
    raise SystemExit(f"Locked Bulut Kamera logo is missing: {SOURCE}")

logo = SOURCE.read_bytes()
actual = hashlib.sha256(logo).hexdigest()
if actual != EXPECTED_SHA256:
    raise SystemExit("LOGO LOCK: approved logo asset changed without approval; build stopped.")

drawable = APP / "res/drawable"
drawable.mkdir(parents=True, exist_ok=True)
(drawable / "ic_launcher.xml").write_bytes(logo)
legacy_png = APP / "res/drawable-nodpi/ic_launcher.png"
if legacy_png.exists():
    legacy_png.unlink()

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
        replacement = f'android:{attr}="@drawable/ic_launcher"'
        if re.search(pattern, tag):
            tag = re.sub(pattern, replacement, tag, count=1)
        else:
            tag = tag[:-1] + f' android:{attr}="@drawable/ic_launcher">'
    manifest.write_text(xml[:start] + tag + xml[end + 1:], encoding="utf-8")

print("LOCKED Bulut Kamera cloud-camera logo installed as the launcher icon.")
