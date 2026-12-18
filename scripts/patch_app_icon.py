from pathlib import Path
import hashlib
import re

APP = Path("source/bulutkamera-work/app/src/main")
SOURCE = Path("assets/bulut_kamera_app_icon.webp")
EXPECTED_SHA256 = "5519971f9c70fcf1b170f1bcbdb3ed7d9ecf3984267275da3cf6a71a2e04ed3e"

if not APP.is_dir():
    raise SystemExit(f"Android app source not found: {APP}")
if not SOURCE.is_file():
    raise SystemExit(f"Locked Bulut Kamera launcher image is missing: {SOURCE}")

logo = SOURCE.read_bytes()
actual = hashlib.sha256(logo).hexdigest()
if actual != EXPECTED_SHA256:
    raise SystemExit("LOGO LOCK: approved launcher image changed without approval; build stopped.")

drawable = APP / "res/drawable-nodpi"
drawable.mkdir(parents=True, exist_ok=True)
(drawable / "ic_launcher.webp").write_bytes(logo)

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
            tag = tag[:-1] + f' android:{attr}="@drawable/ic_launcher">'
    manifest.write_text(xml[:start] + tag + xml[end + 1:], encoding="utf-8")

# Point legacy and adaptive launcher resources at the approved cloud-camera artwork.
mipmap = APP / "res/mipmap-anydpi"
mipmap.mkdir(parents=True, exist_ok=True)
(mipmap / "ic_launcher.xml").write_text(
    '<layer-list xmlns:android="http://schemas.android.com/apk/res/android">'
    '<item android:drawable="@color/launcher_background"/>'
    '<item android:left="12%" android:top="12%" android:right="12%" android:bottom="12%" android:drawable="@drawable/ic_launcher"/>'
    '</layer-list>', encoding="utf-8"
)
adaptive = APP / "res/mipmap-anydpi-v26"
adaptive.mkdir(parents=True, exist_ok=True)
(adaptive / "ic_launcher.xml").write_text(
    '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">'
    '<background android:drawable="@color/launcher_background"/>'
    '<foreground android:drawable="@drawable/ic_launcher_inset"/>'
    '<monochrome android:drawable="@drawable/ic_launcher_inset"/>'
    '</adaptive-icon>', encoding="utf-8"
)
(drawable / "ic_launcher_inset.xml").write_text(
    '<inset xmlns:android="http://schemas.android.com/apk/res/android" '
    'android:drawable="@drawable/ic_launcher" '
    'android:insetLeft="12%" android:insetTop="12%" '
    'android:insetRight="12%" android:insetBottom="12%"/>',
    encoding="utf-8"
)

print("LOCKED approved Bulut Kamera image installed as legacy and adaptive Android launcher icon.")
