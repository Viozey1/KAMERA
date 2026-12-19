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

# All canonical values are authored in bulut_theme_tokens.json.
import json

MANIFEST = Path("scripts/bulut_theme_tokens.json")
if not MANIFEST.is_file():
    raise SystemExit(f"BulutTheme manifest is missing: {MANIFEST}")
THEME_SPEC = json.loads(MANIFEST.read_text(encoding="utf-8"))
TOKENS = THEME_SPEC["kotlin_tokens"]
TYPED_TOKENS = THEME_SPEC["typed_kotlin_tokens"]

# Migrate generated Kotlin appearance properties that the earlier token pass
# did not cover. The script runs last, after all screen generators.
TEXT_PATTERNS = {
    "alpha": re.compile(r"(?P<prefix>(?:\.|\b)alpha\s*=\s*)(?P<value>\d+(?:\.\d+)?)f\b"),
    "letterSpacing": re.compile(r"(?P<prefix>\bletterSpacing\s*=\s*)(?P<value>\d+(?:\.\d+)?)f\b"),
    "lineSpacingExtra": re.compile(r"(?P<prefix>\blineSpacingExtra\s*=\s*)(?P<value>\d+(?:\.\d+)?)f\b"),
    "lineSpacingMultiplier": re.compile(r"(?P<prefix>\blineSpacingMultiplier\s*=\s*)(?P<value>\d+(?:\.\d+)?)f\b"),
}

RESOURCES = THEME_SPEC["android_xml_resources"]

source = THEME.read_text(encoding="utf-8")
declared = set(re.findall(r"(?m)^\s*const val\s+([A-Z0-9_]+)\s*=", source))
for key, value in TOKENS.items():
    declaration = re.compile(r"(?m)^(\s*const val\s+" + re.escape(key) + r"\s*=\s*).*$")
    if declaration.search(source):
        source = declaration.sub(lambda match, v=value: match.group(1) + v, source)
    else:
        end = source.rfind("}")
        if end < 0:
            raise SystemExit("BulutTheme object closing brace not found")
        source = source[:end].rstrip() + f"\n    const val {key} = {value}\n" + source[end:]
THEME.write_text(source, encoding="utf-8")

# Typed choices are synchronized from the same manifest as well.
source = THEME.read_text(encoding="utf-8")
for key, value in TYPED_TOKENS.items():
    declaration = re.compile(r"(?m)^(\s*val\s+" + re.escape(key) + r"\s*=\s*).*$")
    if declaration.search(source):
        source = declaration.sub(lambda match, v=value: match.group(1) + v, source)
    else:
        end = source.rfind("}")
        if end < 0:
            raise SystemExit("BulutTheme object closing brace not found")
        source = source[:end].rstrip() + f"\n    val {key} = {value}\n" + source[end:]
THEME.write_text(source, encoding="utf-8")

tree = ET.parse(VALUES)
root = tree.getroot()
for tag, entries in RESOURCES.items():
    for name, value in entries.items():
        matches = [node for node in root if node.tag == tag and node.attrib.get("name") == name]
        if len(matches) > 1:
            raise SystemExit(f"Duplicate BulutTheme XML resource: {tag}/{name}")
        if matches:
            matches[0].text = value
        else:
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
