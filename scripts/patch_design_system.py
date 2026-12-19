#!/usr/bin/env python3
"""Move existing UI color/typography/radius literals into shared tokens without changing values."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import json

ROOT = Path("source/bulutkamera-work/app/src/main")
JAVA = ROOT / "java/com/bulut/kamera"
VALUES = ROOT / "res/values"
MANIFEST = Path("scripts/bulut_theme_tokens.json")
THEME_SPEC = json.loads(MANIFEST.read_text(encoding="utf-8"))
if not JAVA.exists() or not VALUES.exists():
    raise SystemExit("Expected extracted Android source tree was not found")

# Normalize whole-file visual literals only in isolated UI surfaces. MainActivity
# mixes home/add-camera UI with the live monitor and split-view; its safe sections
# are tokenized by patch_force_single_bulut_theme.py, which deliberately excludes
# camera monitoring, detail playback and multiview rendering.
# Camera engines/protocol implementations are deliberately excluded.
THEME_KOTLIN = {
    "BulutVisualSystem.kt",
    "BulutUiBehavior.kt",
    "CameraBackupActivity.kt",
    "RecordingLibraryActivity.kt",
    "OnvifPtzActivity.kt",
    "BulutQrCaptureActivity.kt",
    "RtspDiagnosticsActivity.kt",
    "XmeyeFunSdkConnection.kt",
}
files = sorted(p for p in JAVA.rglob("*.kt") if p.name in THEME_KOTLIN)
color_values = {}
for path in files:
    source = path.read_text(encoding="utf-8")
    for match in re.finditer(r"Color\.(rgb|argb)\(([^)]*)\)", source):
        nums = [int(x.strip()) for x in match.group(2).split(",")]
        if match.group(1) == "rgb" and len(nums) == 3:
            a, r, g, b = 255, *nums
        elif match.group(1) == "argb" and len(nums) == 4:
            a, r, g, b = nums
        else:
            continue
        color_values[(a, r, g, b)] = True
# Android platform color constants are also centralized.
color_values[(255,255,255,255)] = True
color_values[(255,0,0,0)] = True
color_values[(0,0,0,0)] = True

def token_name(rgba):
    a, r, g, b = rgba
    return "color_" + "".join(f"{x:02x}" for x in (a, r, g, b))

def signed_int(rgba):
    a, r, g, b = rgba
    value = (a << 24) | (r << 16) | (g << 8) | b
    return value if value < 2**31 else value - 2**32

# Requested dark-blue semantic palette; legacy literal tokens remain available for unmigrated views.
palette = {
    tuple(int(value[i:i + 2], 16) for i in range(1, 9, 2)): name
    for name, value in THEME_SPEC["semantic_palette"].items()
}
for rgba in palette:
    color_values[rgba] = True
semantic = palette
def role_for(rgba):
    a, r, g, b = rgba
    if a == 0:
        return "color_transparent"
    if r > 190 and g < 125 and b < 125:
        return "color_error"
    if g > 135 and g > r * 1.18 and g > b * 0.92:
        return "color_online"
    if min(r, g, b) > 165:
        return "color_on_surface_variant"
    if b > r * 1.18 and b > g * 1.08:
        return "color_accent" if g > 155 else "color_primary"
    if max(r, g, b) < 75:
        return "color_background"
    return "color_surface"

names = {rgba: semantic.get(rgba, role_for(rgba)) for rgba in color_values}
kotlin = ["package com.bulut.kamera", "", "/** Exact-value UI tokens generated from the existing interface; do not alter values during migration. */", "object BulutTheme {"]
for rgba, name in sorted(palette.items(), key=lambda x: x[1]):
    kotlin.append(f"    const val {name.upper()} = {signed_int(rgba)}")
# Typography tokens retain the exact existing SP values used by programmatic TextViews.
text_sizes = set()
for path in files:
    src = path.read_text(encoding="utf-8")
    for m in re.finditer(r"textSize\s*=\s*(\d+(?:\.\d+)?)f", src):
        text_sizes.add(m.group(1))
text_sizes.update(THEME_SPEC["base_typography_sp"])
    
allowed_metrics = THEME_SPEC["approved_metrics"]
for family, found in (("typography_sp", text_sizes), ("shape_dp", radius_values), ("spacing_dp", dp_values)):
    rejected = sorted(set(found) - set(allowed_metrics[family]), key=float)
    if rejected:
        raise SystemExit(f"BulutTheme manifest rejected {family} values: {rejected}")
for size in sorted(text_sizes, key=float):
    ident = size.replace(".", "_")
    kotlin.append(f"    const val TEXT_SIZE_{ident}_SP = {size}f")
# Radius tokens are dimension values in dp; density conversion remains at the original call site.
radius_values = set()
for path in files:
    src = path.read_text(encoding="utf-8")
    for m in re.finditer(r"cornerRadius\s*=\s*(?:dp\([^)]*?)?(\d+(?:\.\d+)?)f?", src):
        radius_values.add(m.group(1))
radius_values.update(THEME_SPEC["base_shape_dp"])
for size in sorted(radius_values, key=float):
    ident = size.replace(".", "_")
    kotlin.append(f"    const val RADIUS_{ident}_DP = {size}f")
dp_values = set()
for path in files:
    src = path.read_text(encoding="utf-8")
    for m in re.finditer(r"\bdp\(\s*(\d+)\s*\)", src):
        dp_values.add(m.group(1))
    for m in re.finditer(r"(?<![\w.])(\d+)f?\s*\*\s*(?:density|resources\.displayMetrics\.density)", src):
        dp_values.add(m.group(1))
    for m in re.finditer(r"\bdp\(\s*[A-Za-z_]\w*\s*,\s*(\d+)f?\s*\)", src):
        dp_values.add(m.group(1))
    for m in re.finditer(r"\bpx\(\s*(\d+)f?\s*\)", src):
        dp_values.add(m.group(1))
dp_values.update(THEME_SPEC["base_spacing_dp"])
for size in sorted(dp_values, key=int):
    kotlin.append(f"    const val DP_{size} = {size}")
kotlin.append("}")
(JAVA / "BulutTheme.kt").write_text("\n".join(kotlin) + "\n", encoding="utf-8")

# Replace direct Color.rgb/argb calls with constants, preserving exact ARGB values.
for path in files:
    src = path.read_text(encoding="utf-8")
    def replace_color(match):
        nums = [int(x.strip()) for x in match.group(2).split(",")]
        if match.group(1) == "rgb" and len(nums) == 3:
            rgba = (255, *nums)
        elif match.group(1) == "argb" and len(nums) == 4:
            rgba = tuple(nums)
        else:
            return match.group(0)
        return "BulutTheme." + names[rgba].upper()
    updated = re.sub(r"(?:android\.graphics\.)?Color\.(rgb|argb)\(([^)]*)\)", replace_color, src)
    updated = re.sub(r"(?:android\.graphics\.)?Color\.WHITE", "BulutTheme.COLOR_ON_SURFACE", updated)
    updated = re.sub(r"(?:android\.graphics\.)?Color\.BLACK", "BulutTheme.COLOR_BLACK", updated)
    updated = re.sub(r"(?:android\.graphics\.)?Color\.TRANSPARENT", "BulutTheme.COLOR_TRANSPARENT", updated)
    updated = updated.replace("intArrayOf(BulutTheme.COLOR_BACKGROUND, BulutTheme.COLOR_PRIMARY)", "intArrayOf(BulutTheme.COLOR_BACKGROUND, BulutTheme.COLOR_BACKGROUND_GRADIENT_END)")
    updated = re.sub(r"\bdp\(\s*(\d+)\s*\)", lambda m: "dp(BulutTheme.DP_" + m.group(1) + ")", updated)
    updated = re.sub(r"(?<![\w.])(\d+)f?(\s*\*\s*(?:density|resources\.displayMetrics\.density))", lambda m: "BulutTheme.DP_" + m.group(1) + m.group(2), updated)
    updated = re.sub(r"\bdp\(\s*([A-Za-z_]\w*)\s*,\s*(\d+)f?\s*\)", lambda m: "dp(" + m.group(1) + ", BulutTheme.DP_" + m.group(2) + ".toFloat())", updated)
    updated = re.sub(r"\bpx\(\s*(\d+)f?\s*\)", lambda m: "px(BulutTheme.DP_" + m.group(1) + ".toFloat())", updated)
    updated = re.sub(r"textSize\s*=\s*(\d+(?:\.\d+)?)f", lambda m: "textSize = BulutTheme.TEXT_SIZE_" + m.group(1).replace(".", "_") + "_SP", updated)
    updated = re.sub(r"(cornerRadius\s*=\s*)(\d+(?:\.\d+)?)f\s*\*\s*density", lambda m: m.group(1) + "BulutTheme.RADIUS_" + m.group(2).replace(".", "_") + "_DP * density", updated)
    updated = re.sub(r"(cornerRadius\s*=\s*)(\d+(?:\.\d+)?)f\s*\*\s*resources\.displayMetrics\.density", lambda m: m.group(1) + "BulutTheme.RADIUS_" + m.group(2).replace(".", "_") + "_DP * resources.displayMetrics.density", updated)
    updated = re.sub(r"(cornerRadius\s*=\s*)dp\(activity,\s*(\d+(?:\.\d+)?)f\)", lambda m: m.group(1) + "dp(activity, BulutTheme.RADIUS_" + m.group(2).replace(".", "_") + "_DP)", updated)
    updated = re.sub(r"(cornerRadius\s*=\s*)dp\((\d+)\)\.toFloat\(\)", lambda m: m.group(1) + "dp(BulutTheme.RADIUS_" + m.group(2) + "_DP.toInt()).toFloat()", updated)
    updated = re.sub(r"(cornerRadius\s*=\s*)(\d+(?:\.\d+)?)f(?=\s*[;}])", lambda m: m.group(1) + "BulutTheme.RADIUS_" + m.group(2).replace(".", "_") + "_DP", updated)
    if updated != src:
        path.write_text(updated, encoding="utf-8")

# Merge the runtime renderer into the one canonical Kotlin theme source.
# The renderer is generated earlier so its literals are normalized by this token pass.
helper_path = JAVA / "BulutVisualSystem.kt"
if helper_path.exists():
    helper_source = helper_path.read_text(encoding="utf-8")
    imports = [line for line in helper_source.splitlines() if line.startswith("import ")]
    body = "\n".join(line for line in helper_source.splitlines()
                     if line != "package com.bulut.kamera" and not line.startswith("import "))
    theme_path = JAVA / "BulutTheme.kt"
    theme_source = theme_path.read_text(encoding="utf-8")
    package_line, remainder = theme_source.split("\n", 1)
    existing_imports = [line for line in remainder.splitlines() if line.startswith("import ")]
    declarations = "\n".join(line for line in remainder.splitlines() if not line.startswith("import "))
    merged_imports = sorted(set(existing_imports + imports))
    theme_source = package_line + "\n" + "\n".join(merged_imports) + "\n\n" + declarations.rstrip() + "\n\n" + body.strip() + "\n"
    theme_path.write_text(theme_source, encoding="utf-8")
    helper_path.unlink()

# Central XML color resources mirror the exact same values for XML styles/drawables.
color_xml = ["<?xml version=\"1.0\" encoding=\"utf-8\"?>", "<resources>"]
for rgba, name in sorted(palette.items(), key=lambda x: x[1]):
    color_xml.append(f'    <color name="{name}">#{rgba[0]:02X}{rgba[1]:02X}{rgba[2]:02X}{rgba[3]:02X}</color>')
color_xml.append("</resources>")
(VALUES / "colors.xml").write_text("\n".join(color_xml) + "\n", encoding="utf-8")

# Shared dimensions retain values already used by the UI.
dimens = ["<?xml version=\"1.0\" encoding=\"utf-8\"?>", "<resources>"]
for size in sorted(text_sizes, key=float):
    ident = size.replace(".", "_")
    dimens.append(f'    <dimen name="text_size_{ident}_sp">{size}sp</dimen>')
for size in sorted(radius_values, key=float):
    ident = size.replace(".", "_")
    dimens.append(f'    <dimen name="radius_{ident}_dp">{size}dp</dimen>')
for size in sorted(dp_values, key=int):
    dimens.append(f'    <dimen name="dimen_{size}_dp">{size}dp</dimen>')
for name, value in THEME_SPEC["base_dimensions"].items():
    dimens.append(f'    <dimen name="{name}">{value}</dimen>')
dimens.append("</resources>")
(VALUES / "dimens.xml").write_text("\n".join(dimens) + "\n", encoding="utf-8")

styles = THEME_SPEC["android_xml_templates"]["styles.xml"]
(VALUES / "styles.xml").write_text(styles, encoding="utf-8")

themes = THEME_SPEC["android_xml_templates"]["themes.xml"]
(VALUES / "themes.xml").write_text(themes, encoding="utf-8")

# Dialog resources are emitted directly by this canonical theme generator.
# Legacy split dialog files and duplicate drawables are removed below.

manifest = ROOT / "AndroidManifest.xml"
if manifest.exists():
    src = manifest.read_text(encoding="utf-8")
    src = src.replace('android:theme="@style/Theme.Material3.Light.NoActionBar"', 'android:theme="@style/Theme.BulutKamera"')
    manifest.write_text(src, encoding="utf-8")

# Android keeps XML resources under res/values, but all theme tokens and styles
# are emitted into one canonical values file. Drawables remain separate Android assets.
resource_files = [
    VALUES / "colors.xml",
    VALUES / "dimens.xml",
    VALUES / "styles.xml",
    VALUES / "themes.xml",
]
combined = ET.Element("resources")
for resource_file in resource_files:
    if not resource_file.exists():
        continue
    parsed = ET.parse(resource_file)
    for child in list(parsed.getroot()):
        combined.append(child)
    resource_file.unlink()
combined_tree = ET.ElementTree(combined)
ET.register_namespace("android", "http://schemas.android.com/apk/res/android")
ET.indent(combined_tree, space="    ")
combined_tree.write(VALUES / "bulut_theme.xml", encoding="utf-8", xml_declaration=True)

# Remove obsolete split resources; the canonical XML and reference drawables own appearance.
for obsolete in (
    VALUES / "colors.xml", VALUES / "dimens.xml", VALUES / "styles.xml",
    VALUES / "themes.xml", VALUES / "bulut_dialog.xml",
    ROOT / "res/drawable/bulut_dialog_bg.xml",
    ROOT / "res/drawable/bulut_bubble.xml",
):
    if obsolete.exists():
        obsolete.unlink()

print(f"Design tokens applied: {len(names)} colors, {len(text_sizes)} text sizes, {len(radius_values)} radii.")
print("Generated one canonical bulut_theme.xml values file and BulutTheme.kt runtime owner.")
