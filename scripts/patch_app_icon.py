from pathlib import Path
import hashlib
import re
import cairosvg

APP = Path("source/bulutkamera-work/app/src/main")
SOURCE = Path("assets/bulut_kamera_app_icon.svg")
EXPECTED_GIT_BLOB_SHA = "2f7db85f678cb7d63a359445572cdbe6efc623b6"

if not APP.is_dir():
    raise SystemExit(f"Android app source not found: {APP}")
if not SOURCE.is_file():
    raise SystemExit(f"Locked Bulut Kamera SVG is missing: {SOURCE}")

data = SOURCE.read_bytes()
actual_git_sha = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
if actual_git_sha != EXPECTED_GIT_BLOB_SHA:
    raise SystemExit("LOGO LOCK: approved launcher artwork changed without approval; build stopped.")

drawable = APP / "res/drawable-nodpi"
drawable.mkdir(parents=True, exist_ok=True)
# Remove every legacy launcher asset so Android cannot fall back to an old logo.
for old_icon in APP.glob("res/**/ic_launcher*"):
    if old_icon.is_file():
        old_icon.unlink()
# The approved artwork is the only launcher image retained.

cairosvg.svg2png(bytestring=data, write_to=str(drawable / "ic_launcher.png"),
                 output_width=1024, output_height=1024)

manifests = list(APP.glob("**/AndroidManifest.xml"))
if not manifests:
    raise SystemExit("AndroidManifest.xml not found")

for manifest in manifests:
    xml = manifest.read_text(encoding="utf-8")
    match = re.search(r"<application\b[^>]*>", xml, flags=re.DOTALL)
    if not match:
        raise SystemExit(f"AndroidManifest.xml has no application opening tag: {manifest}")
    tag = match.group(0)
    for attr in ("icon", "roundIcon"):
        pattern = rf"""android:{attr}\s*=\s*["'][^"']*["']"""
        replacement = f'android:{attr}="@drawable/ic_launcher"'
        if re.search(pattern, tag):
            tag = re.sub(pattern, replacement, tag, count=1)
        else:
            tag = tag[:-1] + f' android:{attr}="@drawable/ic_launcher">'
    xml = xml[:match.start()] + tag + xml[match.end():]
    manifest.write_text(xml, encoding="utf-8")

print("Installed the locked 1024px Bulut Kamera launcher icon.")
