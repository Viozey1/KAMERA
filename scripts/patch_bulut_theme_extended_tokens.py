#!/usr/bin/env python3
"""Install extended appearance tokens in the one canonical BulutTheme owner."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path("source/bulutkamera-work/app/src/main")
THEME = ROOT / "java/com/bulut/kamera/BulutTheme.kt"
VALUES = ROOT / "res/values/bulut_theme.xml"
RES = ROOT / "res"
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
# Shape and button-height dimensions are sourced from the same manifest section.
for dimension in ("bulut_ref_item_radius", "bulut_ref_button_min_height", "bulut_ref_button_padding_h"):
    if dimension in THEME_SPEC.get("base_dimensions", {}):
        RESOURCES.setdefault("dimen", {})[dimension] = THEME_SPEC["base_dimensions"][dimension]

source = THEME.read_text(encoding="utf-8")
# Repair legacy generators that wrote literal backslash-n sequences before
# Kotlin token declarations. Do not alter intentional escapes in other strings.
source = source.replace(r"\n    const val ", "\n    const val ")
# Older generators appended the two literal characters "\n" to some
# constant declarations. Repair declarations line-by-line; avoid regex
# character-class escaping ambiguities and preserve real line endings.
repaired_lines = []
for line in source.splitlines(keepends=True):
    if re.match(r'^[ \t]*const[ \t]+val[ \t]+', line):
        ending = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
        body = line[:-len(ending)] if ending else line
        if body.endswith("\\n"):
            body = body[:-2]
        line = body + ending
    repaired_lines.append(line)
source = "".join(repaired_lines)

# Fail closed if any canonical constant still contains a literal escaped newline.
bad_escaped_lines = [
    number for number, line in enumerate(source.splitlines(), 1)
    if re.match(r'^[ \t]*const[ \t]+val[ \t]+', line)
    and line.rstrip("\r\n").endswith("\\n")
]
if bad_escaped_lines:
    raise SystemExit(
        "BulutTheme token generator left literal backslash-n in constant declarations: "
        + ", ".join(map(str, bad_escaped_lines))
    )
for key, value in TOKENS.items():
    declaration = re.compile(
        r"(?m)^[ \t]*(?:const[ \t]+)?val[ \t]+" + re.escape(key) + r"[ \t]*=.*(?:\n|$)"
    )
    matches = list(declaration.finditer(source))
    canonical = f"    const val {key} = {value}\n"
    if matches:
        # Replace the first declaration, then remove any duplicate declarations.
        first = matches[0]
        source = source[:first.start()] + canonical + source[first.end():]
        seen = False
        occurrences = list(declaration.finditer(source))
        if len(occurrences) > 1:
            rebuilt = []
            cursor = 0
            for index, match in enumerate(occurrences):
                rebuilt.append(source[cursor:match.start()])
                rebuilt.append(canonical if index == 0 else "")
                cursor = match.end()
            rebuilt.append(source[cursor:])
            source = "".join(rebuilt)
    else:
        end = source.rfind("}")
        if end < 0:
            raise SystemExit("BulutTheme object closing brace not found")
        source = source[:end].rstrip() + "\n" + canonical + source[end:]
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

# Enforce the one approved pill silhouette for every shared button renderer.
theme_source = THEME.read_text(encoding="utf-8")
def replace_renderer_radius(source_text, signature, old, new):
    start = source_text.find(signature)
    if start < 0:
        raise SystemExit(f"BulutTheme pill migration: renderer missing: {signature}")
    end = source_text.find("\n    }", start)
    if end < 0:
        raise SystemExit(f"BulutTheme pill migration: renderer block end missing: {signature}")
    block = source_text[start:end]
    if new in block:
        return source_text
    if old not in block:
        raise SystemExit(f"BulutTheme pill migration: expected radius not found in {signature}")
    block = block.replace(old, new, 1)
    return source_text[:start] + block + source_text[end:]
# One global corner rule: every canonical radius token resolves to exactly 25dp.
# This intentionally overrides old 7/12/14/18/28/999dp geometry without touching
# spacing, typography, video sizing, playback, or camera transport.
radius_tokens = re.compile(r"(?m)^(\s*const val RADIUS_\d+_DP\s*=\s*)[^\n]+$")
theme_source, radius_count = radius_tokens.subn(r"\g<1>25f", theme_source)
if "const val RADIUS_25_DP = 25f" not in theme_source:
    raise SystemExit("BulutTheme global radius token RADIUS_25_DP was not generated")
# Canonical button renderers explicitly name the shared 25dp token.
for signature in ("fun styleButton(button: Button)", "fun styleActionText(action: TextView)"):
    start = theme_source.find(signature)
    end = theme_source.find("\n    }", start)
    if start < 0 or end < 0:
        raise SystemExit("BulutTheme 25dp migration: renderer block missing: " + signature)
    block = theme_source[start:end]
    block = re.sub(r"cornerRadius\s*=\s*[^\n]+", "cornerRadius = BulutTheme.RADIUS_25_DP", block)
    theme_source = theme_source[:start] + block + theme_source[end:]
THEME.write_text(theme_source, encoding="utf-8")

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

# Apply the same 25dp radius to every Android shape and Material text-input corner.
# Keep all appearance ownership in BulutTheme's generated resource file.
for xml_path in sorted(RES.rglob("*.xml")):
    if xml_path == VALUES:
        continue
    try:
        xml_tree = ET.parse(xml_path)
    except ET.ParseError:
        continue
    changed = False
    for node in xml_tree.iter():
        if node.tag == "corners" and "{http://schemas.android.com/apk/res/android}radius" in node.attrib:
            node.set("{http://schemas.android.com/apk/res/android}radius", "@dimen/bulut_ref_item_radius")
            changed = True
        for attr in ("boxCornerRadiusTopStart", "boxCornerRadiusTopEnd",
                     "boxCornerRadiusBottomStart", "boxCornerRadiusBottomEnd"):
            key = "{" + "http://schemas.android.com/apk/res-auto" + "}" + attr
            if key in node.attrib:
                node.set(key, "@dimen/bulut_ref_item_radius")
                changed = True
    if changed:
        ET.indent(xml_tree, space="    ")
        xml_tree.write(xml_path, encoding="utf-8", xml_declaration=True)
# Collect all literal text/opacity metrics from generated app Kotlin and move them
# into the canonical object before the final source gate runs.
files = sorted(p for p in ROOT.rglob("*.kt") if p.is_file() and p != THEME)
sources = {path: path.read_text(encoding="utf-8") for path in files}
dynamic_tokens = {}
metric_aliases = THEME_SPEC.get("metric_token_aliases", {})
metric_errors = []
for category, pattern in TEXT_PATTERNS.items():
    values = sorted({match.group('value') for source_text in sources.values() for match in pattern.finditer(source_text)}, key=float)
    aliases = metric_aliases.get(category, {})
    for value in values:
        token = aliases.get(value)
        if not token:
            for path, source_text in sources.items():
                for line_number, line in enumerate(source_text.splitlines(), 1):
                    if any(match.group("value") == value for match in pattern.finditer(line)):
                        metric_errors.append(f"{path.relative_to(ROOT)}:{line_number}: {category}={value} is not an approved BulutTheme manifest value")
            continue
        dynamic_tokens[(category, value)] = token

if metric_errors:
    raise SystemExit("BulutTheme selected-metric policy rejected unapproved appearance values:\n" + "\n".join(metric_errors))

if dynamic_tokens:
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
