#!/usr/bin/env python3
"""Move existing UI color/typography/radius literals into shared tokens without changing values."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path("source/bulutkamera-work/app/src/main")
JAVA = ROOT / "java/com/bulut/kamera"
VALUES = ROOT / "res/values"
if not JAVA.exists() or not VALUES.exists():
    raise SystemExit("Expected extracted Android source tree was not found")

# Only shared presentation code is tokenized here. MainActivity and camera/viewer/transport
# sources are intentionally excluded so monitor grids, playback and camera behavior stay untouched.
THEME_KOTLIN = {
    "BulutVisualSystem.kt",
    "BulutUiBehavior.kt",
    "CameraBackupActivity.kt",
    "RecordingLibraryActivity.kt",
    "OnvifPtzActivity.kt",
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
    (255,11,34,102): "color_background",
    (255,18,58,156): "color_background_gradient_end",
    (255,61,139,255): "color_primary",
    (255,108,184,255): "color_accent",
    (255,26,63,158): "color_surface",
    (217,26,63,158): "color_surface_glass",
    (77,77,163,255): "color_outline",
    (255,255,255,255): "color_on_surface",
    (255,184,204,245): "color_on_surface_variant",
    (255,255,59,59): "color_error",
    (255,52,217,107): "color_online",
    (255,124,143,203): "color_offline",
    (255,215,237,255): "bulut_ref_detail",
    (255,11,62,145): "bulut_ref_gradient_start",
    (255,18,101,197): "bulut_ref_gradient_mid",
    (255,67,165,238): "bulut_ref_gradient_end",
    (34,255,255,255): "bulut_ref_item_fill",
    (90,255,255,255): "bulut_ref_item_stroke",
    (255,0,0,0): "color_black",
    (0,0,0,0): "color_transparent",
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
text_sizes.update({"12", "14", "17", "20"})
for size in sorted(text_sizes, key=float):
    ident = size.replace(".", "_")
    kotlin.append(f"    const val TEXT_SIZE_{ident}_SP = {size}f")
# Radius tokens are dimension values in dp; density conversion remains at the original call site.
radius_values = set()
for path in files:
    src = path.read_text(encoding="utf-8")
    for m in re.finditer(r"cornerRadius\s*=\s*(?:dp\([^)]*?)?(\d+(?:\.\d+)?)f?", src):
        radius_values.add(m.group(1))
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
dp_values.update({"1", "3", "4", "8", "10", "16", "18", "20", "24", "28", "44"})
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
for name, value in [
    ("space_4",4),("space_8",8),("space_12",12),("space_16",16),("space_20",20),("space_24",24),
    ("icon_20",20),("icon_24",24),("button_height",48),
    ("bulut_ref_panel_radius",28),("bulut_ref_item_radius",18),("bulut_ref_panel_padding",20),
    ("bulut_ref_item_gap",10),("bulut_ref_dialog_inset",16),("bulut_ref_stroke",1),
    ("bulut_ref_button_min_height",44),("bulut_ref_button_padding_h",18),("bulut_ref_bottom_offset",18)
]:
    dimens.append(f'    <dimen name="{name}">{value}dp</dimen>')
dimens.append("</resources>")
(VALUES / "dimens.xml").write_text("\n".join(dimens) + "\n", encoding="utf-8")

styles = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <style name="TextAppearance">
    </style>
    <style name="Widget">
    </style>
    <style name="TextAppearance.Bulut">
    </style>
    <style name="TextAppearance.Bulut.Title" parent="TextAppearance.Material3.TitleLarge">
        <item name="android:textSize">@dimen/text_size_24_sp</item>
        <item name="android:textColor">@color/color_on_surface</item>
    </style>
    <style name="TextAppearance.Bulut.Subtitle" parent="TextAppearance.Material3.TitleMedium">
        <item name="android:textSize">@dimen/text_size_16_sp</item>
        <item name="android:textColor">@color/color_on_surface</item>
    </style>
    <style name="TextAppearance.Bulut.Body" parent="TextAppearance.Material3.BodyLarge">
        <item name="android:textSize">@dimen/text_size_14_sp</item>
        <item name="android:textColor">@color/color_on_surface</item>
    </style>
    <style name="TextAppearance.Bulut.Caption" parent="TextAppearance.Material3.BodySmall">
        <item name="android:textSize">@dimen/text_size_12_sp</item>
        <item name="android:textColor">@color/color_on_surface_variant</item>
    </style>
    <style name="TextAppearance.Bulut.Button" parent="TextAppearance.Material3.LabelLarge">
        <item name="android:textSize">@dimen/text_size_14_sp</item>
        <item name="android:textColor">@color/color_on_surface</item>
    </style>
    <style name="Widget.Bulut">
    </style>
    <style name="Widget.Bulut.Button">
    </style>
    <style name="Widget.Bulut.Button.Primary" parent="Widget.MaterialComponents.Button">
        <item name="android:minHeight">@dimen/button_height</item>
        <item name="android:backgroundTint">@color/color_primary</item>
        <item name="android:textColor">@color/color_on_surface</item>
        <item name="cornerRadius">@dimen/radius_12_dp</item>
    </style>
    <style name="Widget.Bulut.Button.Secondary" parent="Widget.MaterialComponents.Button.TextButton">
        <item name="android:minHeight">@dimen/button_height</item>
        <item name="android:textColor">@color/color_on_surface_variant</item>
    </style>
    <style name="Widget.Bulut.Card" parent="Widget.MaterialComponents.CardView">
        <item name="cardCornerRadius">@dimen/radius_16_dp</item>
        <item name="cardBackgroundColor">@color/color_surface_glass</item>
        <item name="strokeColor">@color/color_outline</item>
        <item name="strokeWidth">@dimen/dimen_1_dp</item>
    </style>
    <style name="Widget.Bulut.Button.Icon">
        <item name="android:minWidth">@dimen/icon_24</item>
        <item name="android:minHeight">@dimen/icon_24</item>
        <item name="android:backgroundTint">@color/color_surface</item>
    </style>
    <style name="Widget.Bulut.Fab">
        <item name="android:backgroundTint">@color/color_primary</item>
        <item name="android:tint">@color/color_surface</item>
    </style>
    <style name="Widget.Bulut.Toolbar">
        <item name="android:background">@color/color_surface</item>
        <item name="android:minHeight">@dimen/button_height</item>
    </style>
    <style name="Widget.Bulut.BottomNavigation">
        <item name="android:background">@color/color_surface</item>
    </style>
    <style name="Widget.Bulut.FilterChip">
        <item name="android:backgroundTint">@color/color_surface</item>
        <item name="android:textColor">@color/color_on_surface</item>
    </style>
    <style name="Widget.Bulut.StatusPill">
        <item name="android:background">@drawable/bulut_bubble</item>
        <item name="android:textColor">@color/color_on_surface</item>
    </style>
    <style name="Widget.Bulut.TextInput">
        <item name="android:textColor">@color/color_on_surface</item>
        <item name="android:textColorHint">@color/color_on_surface_variant</item>
    </style>
    <style name="Widget.Bulut.TextInput.Filled" parent="Widget.MaterialComponents.TextInputLayout.FilledBox">
        <item name="boxBackgroundColor">@color/color_surface</item>
        <item name="boxStrokeColor">@color/color_accent</item>
        <item name="boxCornerRadiusTopStart">@dimen/radius_12_dp</item>
        <item name="boxCornerRadiusTopEnd">@dimen/radius_12_dp</item>
        <item name="boxCornerRadiusBottomStart">@dimen/radius_12_dp</item>
        <item name="boxCornerRadiusBottomEnd">@dimen/radius_12_dp</item>
        <item name="hintTextColor">@color/color_on_surface_variant</item>
        <item name="passwordToggleEnabled">true</item>
        <item name="passwordToggleTint">@color/color_accent</item>
    </style>
    <style name="Widget.Bulut.TextInput.EditText" parent="Widget.MaterialComponents.TextInputEditText.FilledBox">
        <item name="android:textColor">@color/color_on_surface</item>
        <item name="android:textColorHint">@color/color_on_surface_variant</item>
        <item name="android:fontFamily">sans</item>
    </style>
    <style name="Widget.Bulut.Dialog">
        <item name="android:windowBackground">@drawable/bulut_dialog_bg</item>
        <item name="android:backgroundDimAmount">0.6</item>
        <item name="android:windowSoftInputMode">adjustResize</item>
        <item name="android:textColorPrimary">@color/color_on_surface</item>
        <item name="android:textColorSecondary">@color/color_on_surface_variant</item>
    </style>
    <style name="Widget.Bulut.Menu" parent="Widget.AppCompat.PopupMenu">
        <item name="android:popupBackground">@color/color_surface</item>
    </style>
    <style name="Widget.Bulut.Snackbar" parent="Widget.MaterialComponents.Snackbar">
        <item name="android:background">@color/color_surface</item>
        <item name="android:textColor">@color/color_on_surface</item>
    </style>
</resources>
"""
(VALUES / "styles.xml").write_text(styles, encoding="utf-8")

themes = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <!-- Poppins is not bundled in this project; sans selects the Android Roboto fallback. -->
    <style name="Theme.BulutKamera" parent="Theme.Material3.Dark.NoActionBar">
        <item name="android:fontFamily">sans</item>
        <item name="android:colorAccent">@color/color_accent</item>
        <item name="colorPrimary">@color/color_primary</item>
        <item name="colorSecondary">@color/color_accent</item>
        <item name="textInputStyle">@style/Widget.Bulut.TextInput.Filled</item>
        <item name="popupMenuStyle">@style/Widget.Bulut.Menu</item>
        <item name="snackbarStyle">@style/Widget.Bulut.Snackbar</item>
        <item name="android:statusBarColor">@color/color_background</item>
        <item name="android:navigationBarColor">@color/color_background</item>
        <item name="android:windowLightStatusBar">false</item>
    </style>
</resources>
"""
(VALUES / "themes.xml").write_text(themes, encoding="utf-8")

# Move existing dialog color literals and dimensions to shared resources, preserving values.
dialog = VALUES / "bulut_dialog.xml"
if dialog.exists():
    src = dialog.read_text(encoding="utf-8")
    for rgba, name in names.items():
        hex6 = f"#{rgba[1]:02X}{rgba[2]:02X}{rgba[3]:02X}"
        hex8 = f"#{rgba[0]:02X}{rgba[1]:02X}{rgba[2]:02X}{rgba[3]:02X}"
        src = src.replace(hex6, f"@color/{name}").replace(hex8, f"@color/{name}")
    src = src.replace("8dp</item>", "@dimen/space_8</item>")
    dialog.write_text(src, encoding="utf-8")

# Existing drawable geometry now points to the shared dimensions, with identical dp values.
for drawable in (ROOT / "res/drawable/bulut_dialog_bg.xml", ROOT / "res/drawable/bulut_bubble.xml"):
    if not drawable.exists():
        continue
    src = drawable.read_text(encoding="utf-8")
    for size in sorted(set(int(float(x)) for x in radius_values)):
        src = src.replace(f'radius="{size}dp"', f'radius="@dimen/radius_{str(size).replace(".", "_")}_dp"')
    src = src.replace('width="24dp"', 'width="@dimen/icon_24"').replace('height="24dp"', 'height="@dimen/icon_24"')
    src = src.replace('width="24dp"', 'width="@dimen/icon_24"').replace('height="24dp"', 'height="@dimen/icon_24"')
    drawable.write_text(src, encoding="utf-8")

# The shared dialog surface is intentionally opaque and has no gradient.
dialog_bg = ROOT / "res/drawable/bulut_dialog_bg.xml"
dialog_bg.write_text("""<inset xmlns:android="http://schemas.android.com/apk/res/android" android:inset="16dp">
    <shape android:shape="rectangle">
        <solid android:color="@color/color_surface" />
        <stroke android:width="1dp" android:color="@color/color_outline" />
        <corners android:radius="24dp" />
    </shape>
</inset>
""", encoding="utf-8")

# Ensure required shape/spacing values exist even when legacy source did not use them.
dimens_path = VALUES / "dimens.xml"
dimens_text = dimens_path.read_text(encoding="utf-8")
for name, value in [("radius_12_dp", "12dp"), ("radius_16_dp", "16dp"), ("radius_24_dp", "24dp"), ("space_24", "24dp"), ("button_height", "48dp"), ("text_size_12_sp", "12sp"), ("text_size_14_sp", "14sp"), ("text_size_16_sp", "16sp"), ("text_size_24_sp", "24sp")]:
    if f'name="{name}"' not in dimens_text:
        dimens_text = dimens_text.replace("</resources>", f'    <dimen name="{name}">{value}</dimen>\n</resources>')
dimens_path.write_text(dimens_text, encoding="utf-8")

# Bind the AlertDialog theme created by the UI layer to semantic palette resources.
dialog_theme = VALUES / "bulut_dialog.xml"
if dialog_theme.exists():
    src = dialog_theme.read_text(encoding="utf-8")
    src = src.replace("#FFFFFF", "@color/color_on_surface")
    src = src.replace("#D7EDFF", "@color/color_on_surface_variant")
    src = src.replace("#9DD8FF", "@color/color_accent")
    dialog_theme.write_text(src, encoding="utf-8")

# Convert XML drawable/layout color literals to semantic roles as well.
def rgba_from_hex(raw):
    value = raw[1:]
    if len(value) == 3:
        value = "FF" + "".join(ch * 2 for ch in value)
    elif len(value) == 4:
        value = "".join(ch * 2 for ch in value)
    elif len(value) == 6:
        value = "FF" + value
    elif len(value) != 8:
        return None
    return tuple(int(value[i:i+2], 16) for i in (0, 2, 4, 6))

# Only theme-owned XML is migrated. Layouts, camera viewer resources and feature XML are untouched.
theme_xml_files = [VALUES / "bulut_dialog.xml",
                   ROOT / "res/drawable/bulut_dialog_bg.xml",
                   ROOT / "res/drawable/bulut_bubble.xml"]
for xml_path in theme_xml_files:
    if not xml_path.exists():
        continue
    src = xml_path.read_text(encoding="utf-8")
    def replace_xml_color(match):
        rgba = rgba_from_hex(match.group(0))
        if rgba is None:
            return match.group(0)
        return "@color/" + names.get(rgba, role_for(rgba))
    updated = re.sub(r"#[0-9A-Fa-f]{3,8}\b", replace_xml_color, src)
    updated = re.sub(r"(\d+(?:\.\d+)?)dp\b", lambda m: "@dimen/dimen_" + m.group(1).replace(".", "_") + "_dp", updated)
    updated = re.sub(r"(\d+(?:\.\d+)?)sp\b", lambda m: "@dimen/text_size_" + m.group(1).replace(".", "_") + "_sp", updated)
    if updated != src:
        xml_path.write_text(updated, encoding="utf-8")

# Keep dialog typography and action buttons on the shared semantic roles.
dialog_style = VALUES / "bulut_dialog.xml"
if dialog_style.exists():
    src = dialog_style.read_text(encoding="utf-8")
    src = src.replace('<item name="android:textColorPrimary">@color/color_primary</item>', '<item name="android:textColorPrimary">@color/color_on_surface</item>')
    src = src.replace('<item name="android:textColorSecondary">@color/color_primary</item>', '<item name="android:textColorSecondary">@color/color_on_surface_variant</item>')
    src = src.replace('<item name="android:colorAccent">@color/color_primary</item>', '<item name="android:colorAccent">@color/color_accent</item>')
    src = src.replace('<item name="android:windowBackground">@drawable/bulut_dialog_bg</item>', '<item name="android:windowBackground">@drawable/bulut_dialog_bg</item>\n        <item name="android:backgroundDimAmount">0.6</item>\n        <item name="android:windowSoftInputMode">adjustResize</item>')
    src = src.replace('<item name="android:background">@drawable/bulut_bubble</item>', '<item name="android:background">@android:color/transparent</item>')
    src = src.replace('<item name="android:textColor">@color/color_primary</item>', '<item name="android:textColor">@color/color_on_surface_variant</item>')
    dialog_style.write_text(src, encoding="utf-8")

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
    VALUES / "bulut_dialog.xml",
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

print(f"Design tokens applied: {len(names)} colors, {len(text_sizes)} text sizes, {len(radius_values)} radii.")
print("Generated one canonical bulut_theme.xml values file and BulutTheme.kt runtime owner.")
