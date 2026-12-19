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
existing = set(re.findall(r"\bconst val\s+([A-Z0-9_]+)\s*=", theme))

# PTZ presentation dimensions are named values rather than inline dp() calls.
# Keep their exact values while routing ownership through BulutTheme.
ptz_dimension_tokens = {"DP_60": 60, "RADIUS_14_DP": 14, "DP_220": 220}
theme_changed = False
for token, value in ptz_dimension_tokens.items():
    if token not in existing:
        insert_at = theme.rfind("}")
        if insert_at < 0:
            raise SystemExit("BulutTheme object closing brace not found")
        theme = theme[:insert_at] + f"    const val {token} = {value}\n" + theme[insert_at:]
        existing.add(token)
        theme_changed = True
color_values = set()
sources = {}
for name in TARGETS:
    path = PKG / name
    if not path.exists():
        continue
    src = path.read_text(encoding="utf-8")
    sources[path] = src
    for m in re.finditer(r"\b0x([0-9a-fA-F]{8})\b", src):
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
if new_consts or theme_changed:
    end = theme.rfind("}")
    if end < 0:
        raise SystemExit("BulutTheme object closing brace not found")
    theme = theme[:end] + "\n" + "\n".join(new_consts) + "\n" + theme[end:]
    THEME.write_text(theme, encoding="utf-8")

for path, src in sources.items():
    def replace_argb(match):
        value = int(match.group(1), 16)
        return "BulutTheme." + tokens[value]
    src = re.sub(r"\b0x([0-9a-fA-F]{8})\b", replace_argb, src)
    src = re.sub(r"(setTextColor\s*\()\s*-1\s*(\))",
                 r"\1BulutTheme.COLOR_WHITE\2", src)
    if path.name == "OnvifPtzActivity.kt":
        src = src.replace("val controlSize = 60", "val controlSize = BulutTheme.DP_60")
        src = src.replace("val controlRadius = 14", "val controlRadius = BulutTheme.RADIUS_14_DP")
        src = src.replace("fun joystick(size:Int=220)", "fun joystick(size:Int=BulutTheme.DP_220)")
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
    if re.search(r"\b0x[0-9a-fA-F]{8}\b|setTextColor\s*\(\s*-1\s*\)", text):
        raise SystemExit(f"{path.name}: raw ARGB/text-color literal remains")
# Prune runtime tokens that no generated Kotlin screen or renderer consumes.
# XML-only values remain in bulut_theme.xml and do not need duplicate Kotlin constants.
theme = THEME.read_text(encoding="utf-8")
declaration = re.compile(r"(?m)^    const val ([A-Z0-9_]+)\s*=.*\n")
declared = list(declaration.finditer(theme))
without_constants = declaration.sub("", theme)
other_kotlin = "\n".join(
    p.read_text(encoding="utf-8")
    for p in PKG.rglob("*.kt")
    if p != THEME
)
unused = []
for match in declared:
    token = match.group(1)
    if not re.search(r"\b" + re.escape(token) + r"\b", without_constants) and not re.search(
        r"\bBulutTheme\." + re.escape(token) + r"\b", other_kotlin
    ):
        unused.append(token)
if unused:
    unused_set = set(unused)
    theme = declaration.sub(
        lambda m: "" if m.group(1) in unused_set else m.group(0), theme
    )
    THEME.write_text(theme, encoding="utf-8")

# Remove XML palette/dimension entries with no live Kotlin or XML consumers.
# The central resource file keeps only values actually used by renderers/styles.
resource_tree = ET.parse(VALUES)
resource_root = resource_tree.getroot()
resource_sources = "\n".join(
    p.read_text(encoding="utf-8")
    for p in ROOT.rglob("*")
    if p.is_file() and p.suffix in {".kt", ".xml"}
)
removed_resources = 0
for kind in ("color", "dimen"):
    for node in list(resource_root):
        if node.tag != kind:
            continue
        name = node.attrib.get("name", "")
        reference = re.compile(
            r"(?:@" + kind + r"/" + re.escape(name) + r"\b|R\." + kind + r"\." + re.escape(name) + r"\b)"
        )
        if not reference.search(resource_sources):
            resource_root.remove(node)
            removed_resources += 1
ET.indent(resource_tree, space="    ")
resource_tree.write(VALUES, encoding="utf-8", xml_declaration=True)

print(f"PTZ/recording visual migration complete: {len(sources)} UI files; {len(new_consts)} theme tokens added; {len(unused)} unused Kotlin tokens and {removed_resources} unused XML values pruned.")
