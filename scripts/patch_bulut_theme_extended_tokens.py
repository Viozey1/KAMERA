#!/usr/bin/env python3
"""Install extended appearance tokens in the one canonical BulutTheme owner."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path("source/bulutkamera-work/app/src/main")
THEME = ROOT / "java/com/bulut/kamera/BulutTheme.kt"
VALUES = ROOT / "res/values/bulut_theme.xml"
if not THEME.is_file() or not VALUES.is_file():
    raise SystemExit("Extended BulutTheme tokens: canonical Kotlin/XML theme files are missing")

TOKENS = {
    "ALPHA_DISABLED": "0.38f",
    "ALPHA_PRESSED": "0.12f",
    "ALPHA_OVERLAY": "0.16f",
    "ALPHA_GLASS_HIGHLIGHT": "0.22f",
    "GRADIENT_ANGLE_PRIMARY": "315",
    "GRADIENT_ANGLE_VERTICAL": "270",
    "BORDER_WIDTH_THIN_DP": "1f",
    "BORDER_WIDTH_MEDIUM_DP": "2f",
    "ICON_SIZE_SMALL_DP": "18",
    "ICON_SIZE_MEDIUM_DP": "24",
    "ICON_SIZE_LARGE_DP": "32",
    "ANIMATION_FAST_MS": "120L",
    "ANIMATION_STANDARD_MS": "220L",
    "ANIMATION_SLOW_MS": "320L",
    "GLASS_BLUR_RADIUS_DP": "18f",
    "TEXT_LINE_SPACING_EXTRA_SP": "2f",
    "TEXT_LETTER_SPACING_BODY": "0.01f",
}
RESOURCES = {
    "dimen": {
        "bulut_border_width_thin": "1dp",
        "bulut_border_width_medium": "2dp",
        "bulut_icon_size_small": "18dp",
        "bulut_icon_size_medium": "24dp",
        "bulut_icon_size_large": "32dp",
        "bulut_glass_blur_radius": "18dp",
        "bulut_text_line_spacing_extra": "2sp",
    },
    "integer": {
        "bulut_gradient_angle_primary": "315",
        "bulut_gradient_angle_vertical": "270",
        "bulut_animation_fast_ms": "120",
        "bulut_animation_standard_ms": "220",
        "bulut_animation_slow_ms": "320",
    },
    "fraction": {
        "bulut_alpha_disabled": "38%",
        "bulut_alpha_pressed": "12%",
        "bulut_alpha_overlay": "16%",
        "bulut_alpha_glass_highlight": "22%",
    },
}

source = THEME.read_text(encoding="utf-8")
declared = set(re.findall(r"(?m)^\\s*const val\\s+([A-Z0-9_]+)\\s*=", source))
missing = [(key, value) for key, value in TOKENS.items() if key not in declared]
if missing:
    end = source.rfind("}")
    if end < 0:
        raise SystemExit("BulutTheme object closing brace not found")
    addition = "\\n".join(f"    const val {key} = {value}" for key, value in missing)
    source = source[:end].rstrip() + "\\n" + addition + "\\n" + source[end:]
    THEME.write_text(source, encoding="utf-8")

tree = ET.parse(VALUES)
root = tree.getroot()
existing = {(node.tag, node.attrib.get("name")) for node in root}
for tag, entries in RESOURCES.items():
    for name, value in entries.items():
        if (tag, name) not in existing:
            ET.SubElement(root, tag, {"name": name}).text = value
ET.indent(tree, space="    ")
tree.write(VALUES, encoding="utf-8", xml_declaration=True)
print(f"Extended BulutTheme tokens installed: {len(TOKENS)} Kotlin tokens and {sum(map(len, RESOURCES.values()))} XML resources.")
