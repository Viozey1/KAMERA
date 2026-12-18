from pathlib import Path
import hashlib
import shutil
import xml.etree.ElementTree as ET

APP = Path("source/bulutkamera-work/app/src/main")
SOURCE = Path("assets/bulut_kamera_app_icon.png")
EXPECTED_GIT_BLOB_SHA = "5b4f25d10cfdd6cce80aeac84ebe2017403c6f3e"
ANDROID_NS = "http://schemas.android.com/apk/res/android"

if not APP.is_dir():
    raise SystemExit(f"Android app source not found: {APP}")
if not SOURCE.is_file():
    raise SystemExit(f"Locked Bulut Kamera PNG is missing: {SOURCE}")

data = SOURCE.read_bytes()
actual_git_sha = hashlib.sha1(
    b"blob " + str(len(data)).encode() + b"\\0" + data
).hexdigest()
if actual_git_sha != EXPECTED_GIT_BLOB_SHA:
    raise SystemExit("LOGO LOCK: approved launcher artwork changed without approval; build stopped.")

drawable = APP / "res/drawable-nodpi"
drawable.mkdir(parents=True, exist_ok=True)
old_webp = drawable / "ic_launcher.webp"
if old_webp.exists():
    old_webp.unlink()
shutil.copyfile(SOURCE, drawable / "ic_launcher.png")

manifests = list(APP.glob("**/AndroidManifest.xml"))
if not manifests:
    raise SystemExit("AndroidManifest.xml not found")

for manifest in manifests:
    # Parse and update the manifest as XML; never edit its opening tag with string slicing.
    tree = ET.parse(manifest)
    root = tree.getroot()
    application = root.find("application")
    if application is None:
        raise SystemExit(f"AndroidManifest.xml has no application element: {manifest}")
    application.set(f"{{{ANDROID_NS}}}icon", "@drawable/ic_launcher")
    application.set(f"{{{ANDROID_NS}}}roundIcon", "@drawable/ic_launcher")
    tree.write(manifest, encoding="utf-8", xml_declaration=True)

print("LOCKED launcher icon installed; manifest safely parsed and updated.")
