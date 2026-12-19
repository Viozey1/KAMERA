#!/usr/bin/env python3
"""Finish centralizing PTZ/recording appearance after the shared theme pass.

Only presentation literals are migrated. PTZ movement, touch handling, camera
transport, recording, playback, and file operations are intentionally untouched.
"""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path("source/bulutkamera-work/app/src/main")
PKG = ROOT / "java/com/bulut/kamera"
THEME = PKG / "BulutTheme.kt"
VALUES = ROOT / "res/values/bulut_theme.xml"
TARGETS = ("OnvifPtzActivity.kt", "RecordingLibraryActivity.kt")

if not THEME.exists() or not VALUES.exists():
    raise SystemExit("BulutTheme.kt and bulut_theme.xml must exist before PTZ/recording migration")

theme = THEME.read_text(encoding="utf-8")
existing = set(re.findall(r"\\bconst val\\s+([A-Z0-9_]+)\\s*=", theme))
color_values = set()
sources = {}
for name in TARGETS:
    path = PKG / name
    if not path.exists():
        continue
    src = path.read_text(encoding="utf-8")
    sources[path] = src
    for m in re.finditer(r"\\b0x([0-9a-fA-F]{8})\\b", src):
        color_values.add(int(m.group(1), 16))

tokens = {}
new_consts = []
for value in sorted(color_values):
    signed = value if value < 2**31 else value - 2**32
    token = "COLOR_CUSTOM_" + f"{value:08X}"
    tokens[value] = token
    if token not in existing:
        new_consts.append(f"    const val {token} = {signed}")

if "COLOR_WHITE" not in existing:
    new_consts.append("    const val COLOR_WHITE = -1")
if new_consts:
    end = theme.rfind("}")
    if end < 0:
        raise SystemExit("BulutTheme object closing brace not found")
    theme = theme[:end] + "\\n" + "\\n".join(new_consts) + "\\n" + theme[end:]
    THEME.write_text(theme, encoding="utf-8")

for path, src in sources.items():
    def replace_argb(match):
        value = int(match.group(1), 16)
        return "BulutTheme." + tokens[value]
    src = re.sub(r"\\b0x([0-9a-fA-F]{8})\\b", replace_argb, src)
    src = re.sub(r"(setTextColor\\s*\\()\\s*-1\\s*(\\))",
                 r"\\1BulutTheme.COLOR_WHITE\\2", src)
    path.write_text(src, encoding="utf-8")

tree = ET.parse(VALUES)
xml_root = tree.getroot()
known = {node.attrib.get("name") for node in xml_root}
for value, token in tokens.items():
    name = token.lower()
    if name not in known:
        ET.SubElement(xml_root, "color", {"name": name}).text = f"#{value:08X}"
if "color_white" not in known:
    ET.SubElement(xml_root, "color", {"name": "color_white"}).text = "#FFFFFFFF"
ET.indent(tree, space="    ")
tree.write(VALUES, encoding="utf-8", xml_declaration=True)

# Hard gate for the two migrated UI surfaces.
for path in sources:
    text = path.read_text(encoding="utf-8")
    if re.search(r"\\b0x[0-9a-fA-F]{8}\\b|setTextColor\\s*\\(\\s*-1\\s*\\)", text):
        raise SystemExit(f"{path.name}: raw ARGB/text-color literal remains")
print(f"PTZ/recording visual migration complete: {len(sources)} UI files; {len(new_consts)} theme tokens added.")
