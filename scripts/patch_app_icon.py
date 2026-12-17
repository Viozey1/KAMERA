from pathlib import Path
import re
import shutil

app = Path("source/bulutkamera-work/app/src/main")
if not app.is_dir():
    raise SystemExit(f"Android app source not found: {app}")

source_icon = Path("assets/bulut_kamera_app_icon.png")
if not source_icon.is_file():
    raise SystemExit(f"Launcher PNG not found: {source_icon}")

target_dir = app / "res" / "drawable-nodpi"
target_dir.mkdir(parents=True, exist_ok=True)
shutil.copyfile(source_icon, target_dir / "ic_launcher.png")

manifests = list(app.glob("**/AndroidManifest.xml"))
if not manifests:
    raise SystemExit("AndroidManifest.xml not found")

for manifest in manifests:
    xml = manifest.read_text(encoding="utf-8")
    app_start = xml.find("<application")
    app_end = xml.find(">", app_start)
    if app_start < 0 or app_end < 0:
        continue
    tag = xml[app_start:app_end + 1]
    for attr in ("icon", "roundIcon"):
        pattern = rf'android:{attr}="[^"]*"'
        replacement = f'android:{attr}="@drawable/ic_launcher"'
        if re.search(pattern, tag):
            tag = re.sub(pattern, replacement, tag, count=1)
        else:
            tag = tag[:-1] + f' android:{attr}="@drawable/ic_launcher">'
    xml = xml[:app_start] + tag + xml[app_end + 1:]
    manifest.write_text(xml, encoding="utf-8")

print("Bulut Kamera launcher icon installed in drawable-nodpi and manifest.")
