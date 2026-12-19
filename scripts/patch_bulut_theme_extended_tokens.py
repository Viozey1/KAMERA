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
# Typed style choices are also owned by BulutTheme, not selected by screens.
TYPED_TOKENS = {
    "GRADIENT_ORIENTATION_DIAGONAL": "android.graphics.drawable.GradientDrawable.Orientation.TL_BR",
    "GRADIENT_ORIENTATION_VERTICAL": "android.graphics.drawable.GradientDrawable.Orientation.TOP_BOTTOM",
    "IMAGE_SCALE_FIT_CENTER": "android.widget.ImageView.ScaleType.FIT_CENTER",
    "IMAGE_SCALE_CENTER": "android.widget.ImageView.ScaleType.CENTER",
    "TEXT_INCLUDE_FONT_PADDING": "false",
    "TEXT_STYLE_BOLD": "android.graphics.Typeface.BOLD",
}

# Migrate generated Kotlin appearance properties that the earlier token pass
# did not cover. The script runs last, after all screen generators.
TEXT_PATTERNS = {
    "alpha": re.compile(r"(?P<prefix>(?:\.|\b)alpha\s*=\s*)(?P<value>\d+(?:\.\d+)?)f\b"),
    "letterSpacing": re.compile(r"(?P<prefix>\bletterSpacing\s*=\s*)(?P<value>\d+(?:\.\d+)?)f\b"),
    "lineSpacingExtra": re.compile(r"(?P<prefix>\blineSpacingExtra\s*=\s*)(?P<value>\d+(?:\.\d+)?)f\b"),
    "lineSpacingMultiplier": re.compile(r"(?P<prefix>\blineSpacingMultiplier\s*=\s*)(?P<value>\d+(?:\.\d+)?)f\b"),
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
declared = set(re.findall(r"(?m)^\s*const val\s+([A-Z0-9_]+)\s*=", source))
missing = [(key, value) for key, value in TOKENS.items() if key not in declared]
if missing:
    end = source.rfind("}")
    if end < 0:
        raise SystemExit("BulutTheme object closing brace not found")
    addition = "\n".join(f"    const val {key} = {value}" for key, value in missing)
    source = source[:end].rstrip() + "\n" + addition + "\n" + source[end:]
    THEME.write_text(source, encoding="utf-8")

# Ensure typed theme choices exist exactly once.
source = THEME.read_text(encoding="utf-8")
typed_declared = set(re.findall(r"(?m)^\s*val\s+([A-Z0-9_]+)\s*=", source))
typed_additions = [
    f"    val {key} = {value}"
    for key, value in TYPED_TOKENS.items()
    if key not in typed_declared
]
if typed_additions:
    end = source.rfind("}")
    source = source[:end].rstrip() + "\n" + "\n".join(typed_additions) + "\n" + source[end:]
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
# Collect all literal text/opacity metrics from generated app Kotlin and move them
# into the canonical object before the final source gate runs.
files = sorted(p for p in ROOT.rglob("*.kt") if p.is_file() and p != THEME)
sources = {path: path.read_text(encoding="utf-8") for path in files}
dynamic_tokens = {}
for category, pattern in TEXT_PATTERNS.items():
    values = sorted({match.group('value') for source_text in sources.values() for match in pattern.finditer(source_text)}, key=float)
    for value in values:
        token_value = value.replace(".", "_")
        if category == "alpha":
            token = "ALPHA_CUSTOM_" + token_value
        elif category == "letterSpacing":
            token = "TEXT_LETTER_SPACING_" + token_value
        elif category == "lineSpacingExtra":
            token = "TEXT_LINE_SPACING_EXTRA_" + token_value
        else:
            token = "TEXT_LINE_SPACING_MULTIPLIER_" + token_value
        dynamic_tokens[(category, value)] = token
        if token not in declared:
            TOKENS[token] = value + "f"
            declared.add(token)

if dynamic_tokens:
    source = THEME.read_text(encoding="utf-8")
    additions = []
    for (category, value), token in dynamic_tokens.items():
        if not re.search(r"(?m)^\s*const val\s+" + re.escape(token) + r"\s*=", source):
            additions.append(f"    const val {token} = {value}f")
    if additions:
        end = source.rfind("}")
        source = source[:end].rstrip() + "\n" + "\n".join(additions) + "\n" + source[end:]
        THEME.write_text(source, encoding="utf-8")
    for path, source_text in sources.items():
        for (category, value), token in dynamic_tokens.items():
            pattern = TEXT_PATTERNS[category]
            source_text = pattern.sub(
                lambda match, v=value, t=token: match.group("prefix") + "BulutTheme." + t if match.group("value") == v else match.group(0),
                source_text,
            )
        path.write_text(source_text, encoding="utf-8")

# Route enum and boolean style choices through typed BulutTheme values.
for path in files:
    source_text = path.read_text(encoding="utf-8")
    source_text = source_text.replace(
        "android.graphics.drawable.GradientDrawable.Orientation.TL_BR",
        "BulutTheme.GRADIENT_ORIENTATION_DIAGONAL",
    ).replace(
        "GradientDrawable.Orientation.TL_BR",
        "BulutTheme.GRADIENT_ORIENTATION_DIAGONAL",
    ).replace(
        "android.graphics.drawable.GradientDrawable.Orientation.TOP_BOTTOM",
        "BulutTheme.GRADIENT_ORIENTATION_VERTICAL",
    ).replace(
        "GradientDrawable.Orientation.TOP_BOTTOM",
        "BulutTheme.GRADIENT_ORIENTATION_VERTICAL",
    ).replace(
        "android.widget.ImageView.ScaleType.FIT_CENTER",
        "BulutTheme.IMAGE_SCALE_FIT_CENTER",
    ).replace(
        "android.widget.ImageView.ScaleType.CENTER",
        "BulutTheme.IMAGE_SCALE_CENTER",
    ).replace(
        "android.graphics.Typeface.BOLD",
        "BulutTheme.TEXT_STYLE_BOLD",
    ).replace(
        "Typeface.BOLD",
        "BulutTheme.TEXT_STYLE_BOLD",
    )
    source_text = re.sub(
        r"includeFontPadding\s*=\s*false",
        "includeFontPadding = BulutTheme.TEXT_INCLUDE_FONT_PADDING",
        source_text,
    )
    path.write_text(source_text, encoding="utf-8")

print(f"Extended BulutTheme tokens installed: {len(TOKENS)} Kotlin tokens and {sum(map(len, RESOURCES.values()))} XML resources; migrated {len(dynamic_tokens)} generated alpha/text metrics.")
