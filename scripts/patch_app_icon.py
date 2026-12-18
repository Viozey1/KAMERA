from pathlib import Path
import hashlib
import re
import shutil
import cairosvg

APP = Path("source/bulutkamera-work/app/src/main")
SOURCE = Path("assets/bulut_kamera_app_icon.svg")
EXPECTED_SHA256 = "0a0a8c7714a48d23885f1033c7302b6fbffa1c1617865a66e27c3b11c3207810"

if not APP.is_dir():
    raise SystemExit(f"Android app source not found: {APP}")
if not SOURCE.is_file():
    raise SystemExit(f"Locked Bulut Kamera PNG is missing: {SOURCE}")

data = SOURCE.read_bytes()
actual_git_sha = hashlib.sha1(
    b"blob " + str(len(data)).encode() + b"\0" + data
).hexdigest()
if actual_git_sha != EXPECTED_GIT_BLOB_SHA:
    raise SystemExit("LOGO LOCK: approved launcher artwork changed without approval; build stopped.")

drawable = APP / "res/drawable-nodpi"
drawable.mkdir(parents=True, exist_ok=True)
old_webp = drawable / "ic_launcher.webp"
if old_webp.exists():
    old_webp.unlink()
# Render the vector master at 1024px. This removes the old PNG's excessive
# transparent inset and avoids enlarging a low-resolution 128px bitmap.
cairosvg.svg2png(bytestring=data, write_to=str(drawable / "ic_launcher.png"),
                 output_width=1024, output_height=1024)

manifests = list(APP.glob("**/AndroidManifest.xml"))
if not manifests:
    raise SystemExit("AndroidManifest.xml not found")

for manifest in manifests:
    # Preserve all original XML (including vendor/tool namespaces) and change only
    # the application icon attributes. This source manifest contains an unbound
    # optional prefix, so a generic XML parser cannot safely round-trip it.
    xml = manifest.read_text(encoding="utf-8")
    match = re.search(r"<application\b[^>]*>", xml, flags=re.DOTALL)
    if not match:
        raise SystemExit(f"AndroidManifest.xml has no application opening tag: {manifest}")
    tag = match.group(0)
    for attr in ("icon", "roundIcon"):
        pattern = rf'android:{attr}\s*=\s*["\'][^"\']*["\']'
        replacement = f'android:{attr}="@drawable/ic_launcher"'
        if re.search(pattern, tag):
            tag = re.sub(pattern, replacement, tag, count=1)
        else:
            tag = tag[:-1] + f' android:{attr}="@drawable/ic_launcher">'
    xml = xml[:match.start()] + tag + xml[match.end():]
    manifest.write_text(xml, encoding="utf-8")

print("LOCKED launcher icon installed; only application icon attributes were updated.")
