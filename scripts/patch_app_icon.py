from pathlib import Path
import hashlib
import re
import shutil

APP = Path("source/bulutkamera-work/app/src/main")
SOURCE = Path("assets/bulut_kamera_app_icon.png")
EXPECTED_GIT_BLOB_SHA = "5b4f25d10cfdd6cce80aeac84ebe2017403c6f3e"
if not APP.is_dir():
    raise SystemExit(f"Android app source not found: {APP}")
if not SOURCE.is_file():
    raise SystemExit(f"Locked Bulut Kamera PNG is missing: {SOURCE}")
data = SOURCE.read_bytes()
actual_git_sha = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
if actual_git_sha != EXPECTED_GIT_BLOB_SHA:
    raise SystemExit("LOGO LOCK: approved launcher artwork changed without approval; build stopped.")
drawable = APP / "res/drawable-nodpi"
drawable.mkdir(parents=True, exist_ok=True)
# Remove the old same-name WEBP resource to avoid an Android duplicate-resource conflict.
old_webp = drawable / "ic_launcher.webp"
if old_webp.exists():
    old_webp.unlink()
shutil.copyfile(SOURCE, drawable / "ic_launcher.png")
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
print("LOCKED launcher icon installed from pinned PNG for icon and roundIcon.")
