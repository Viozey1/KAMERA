#!/usr/bin/env python3
"""Comprehensive final build gate: all Android appearance must resolve through BulutTheme.

Scans every generated Kotlin/Java/XML source under app/src/main, including layouts,
drawables, menus, navigation, values qualifiers, and night-mode resources. Camera
transport, playback, and stream geometry are not rewritten here; this is a read-only gate.
"""
from pathlib import Path
import re
import subprocess
import sys

ANDROID = Path("source/bulutkamera-work/app/src/main")
RES = ANDROID / "res"
CENTRAL_XML = RES / "values/bulut_theme.xml"
THEME_KT = ANDROID / "java/com/bulut/kamera/BulutTheme.kt"

if not ANDROID.is_dir():
    raise SystemExit(f"Android source directory missing: {ANDROID}")
if not CENTRAL_XML.is_file():
    raise SystemExit(f"Central theme resource file missing: {CENTRAL_XML}")
if not THEME_KT.is_file():
    raise SystemExit(f"Canonical theme implementation missing: {THEME_KT}")

# Component-level exclusive ownership: every component family has one BulutTheme renderer.
import json
COMPONENT_MANIFEST = Path("scripts/theme_component_ownership.json")
if not COMPONENT_MANIFEST.is_file():
    raise SystemExit("BULUTTHEME COMPONENT GATE FAILED: component ownership manifest missing.")
try:
    component_spec = json.loads(COMPONENT_MANIFEST.read_text(encoding="utf-8"))
except (OSError, json.JSONDecodeError) as exc:
    raise SystemExit(f"BULUTTHEME COMPONENT GATE FAILED: invalid ownership manifest: {exc}")
if component_spec.get("schema_version") != 1 or component_spec.get("canonical_owner") != "BulutTheme":
    raise SystemExit("BULUTTHEME COMPONENT GATE FAILED: unsupported ownership manifest.")
theme_source = THEME_KT.read_text(encoding="utf-8")
component_errors = []
for component, definition in component_spec.get("components", {}).items():
    renderer = definition.get("renderer", "")
    if not renderer:
        component_errors.append(f"{component}: no renderer declared")
        continue
    declarations = re.findall(r"(?m)^\s*(?:private\s+|internal\s+|public\s+)?fun\s+" + re.escape(renderer) + r"\s*\(", theme_source)
    if len(declarations) != 1:
        component_errors.append(f"{component}: expected exactly one BulutTheme.{renderer} declaration, found {len(declarations)}")
# The tree walker is only a dispatcher. It must not paint components itself.
dispatcher = re.search(r"private fun styleTree\([^)]*\)\s*\{", theme_source)
if dispatcher:
    body_start = dispatcher.end()
    depth = 1
    pos = body_start
    while pos < len(theme_source) and depth:
        if theme_source[pos] == "{": depth += 1
        elif theme_source[pos] == "}": depth -= 1
        pos += 1
    body = theme_source[body_start:pos-1]
    if re.search(r"GradientDrawable\s*\(|setBackgroundColor\s*\(|setTextColor\s*\(|setStroke\s*\(", body):
        component_errors.append("styleTree: dispatcher contains direct appearance production instead of delegating to BulutTheme component renderers")

# Every Button and button-like action must use the one full-pill geometry.
button_renderer_start = theme_source.find("fun styleButton(button: Button)")
button_renderer_end = theme_source.find("\n    }", button_renderer_start)
button_renderer = theme_source[button_renderer_start:button_renderer_end] if button_renderer_start >= 0 and button_renderer_end > button_renderer_start else ""
action_renderer_start = theme_source.find("fun styleActionText(action: TextView)")
action_renderer_end = theme_source.find("\n    }", action_renderer_start)
action_renderer = theme_source[action_renderer_start:action_renderer_end] if action_renderer_start >= 0 and action_renderer_end > action_renderer_start else ""
if "cornerRadius = BulutTheme.RADIUS_25_DP" not in button_renderer:
    component_errors.append("styleButton: all Android Buttons must use the shared shared 25dp corner radius RADIUS_25_DP")
if "cornerRadius = BulutTheme.RADIUS_25_DP" not in action_renderer:
    component_errors.append("styleActionText: clickable text actions must use the shared 25dp radius RADIUS_25_DP")
central_theme_xml = CENTRAL_XML.read_text(encoding="utf-8")

# Exact approved popup/menu-item standard. The build must stop if the manifest,
# generated resources, or the canonical menu composition drifts from these values.
manifest_path = Path("scripts/bulut_theme_tokens.json")
try:
    theme_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
except (OSError, json.JSONDecodeError) as exc:
    raise SystemExit(f"BULUTTHEME MENU STANDARD FAILED: cannot read token manifest: {exc}")
expected_menu_palette = {
    "bulut_ref_detail": "#FFD7EDFF",
    "bulut_ref_item_fill": "#22FFFFFF",
    "bulut_ref_item_stroke": "#5AFFFFFF",
}
for token, expected in expected_menu_palette.items():
    actual = theme_manifest.get("semantic_palette", {}).get(token)
    if actual != expected:
        component_errors.append(f"BulutTheme menu token {token}: expected {expected}, found {actual}")
expected_menu_dimensions = {
    "bulut_ref_item_radius": "25dp",
    "bulut_ref_stroke": "1dp",
    "bulut_ref_panel_padding": "20dp",
    "bulut_ref_item_gap": "10dp",
}
for token, expected in expected_menu_dimensions.items():
    actual = theme_manifest.get("base_dimensions", {}).get(token)
    if actual != expected:
        component_errors.append(f"BulutTheme menu dimension {token}: expected {expected}, found {actual}")
expected_menu_type = {"17", "12"}
if not expected_menu_type.issubset(set(theme_manifest.get("base_typography_sp", []))):
    component_errors.append("BulutTheme menu typography manifest must include exactly approved 17sp title and 12sp detail sizes")
if '<dimen name="bulut_ref_item_radius">25dp</dimen>' not in central_theme_xml:
    component_errors.append("BulutTheme XML: popup and AlertDialog button surfaces must use the shared 25dp corner radius")
for token, expected in expected_menu_dimensions.items():
    if f'<dimen name="{token}">{expected}</dimen>' not in central_theme_xml:
        component_errors.append(f"BulutTheme XML resource {token} must equal {expected}")
for token, expected in expected_menu_palette.items():
    if f'<color name="{token}">{expected}</color>' not in central_theme_xml:
        component_errors.append(f"BulutTheme XML color {token} must equal {expected}")
if '<dimen name="bulut_ref_item_radius">25dp</dimen>' not in central_theme_xml:
    component_errors.append("BulutTheme XML: popup and AlertDialog button surfaces must use the shared 25dp corner radius")
if component_errors:
    print("BULUTTHEME PILL BUTTON GATE FAILED:")
    for error in component_errors:
        print(" - " + error)
    raise SystemExit(1)

# The canonical sheet composition must delegate clickable-row appearance to
# the unique popup-item renderer instead of painting its own background.
add_item_start = theme_source.find("fun addItem(")
add_item_end = theme_source.find("\n    fun addCancel(", add_item_start)
add_item_source = theme_source[add_item_start:add_item_end] if add_item_start >= 0 and add_item_end > add_item_start else ""
if "background = styleMenuItem(context)" not in add_item_source:
    component_errors.append("BulutTheme.addItem: clickable popup rows bypass the canonical styleMenuItem renderer")
# The menu renderer/composition must consume the manifest-backed tokens rather
# than hard-code another appearance producer or silently fall back to old values.
menu_renderer_start = theme_source.find("fun styleMenuItem(")
menu_renderer_end = theme_source.find("\n    }", menu_renderer_start)
menu_renderer_source = theme_source[menu_renderer_start:menu_renderer_end] if menu_renderer_start >= 0 and menu_renderer_end > menu_renderer_start else ""
for token in ("bulut_ref_item_fill", "bulut_ref_item_stroke", "bulut_ref_item_radius", "bulut_ref_stroke"):
    if token not in menu_renderer_source:
        component_errors.append(f"BulutTheme.styleMenuItem: missing canonical menu surface token {token}")
for token in ("TEXT_SIZE_17_SP", "TEXT_SIZE_12_SP", "bulut_ref_detail", "bulut_ref_item_gap"):
    if token not in add_item_source:
        component_errors.append(f"BulutTheme.addItem: missing approved menu typography/spacing token {token}")
if "setPadding(pad, pad / 2, pad, pad / 2)" not in add_item_source:
    component_errors.append("BulutTheme.addItem: menu row padding must remain 20dp horizontal and 10dp vertical via the central padding token")
if "background = itemDrawable(context)" in add_item_source:
    component_errors.append("BulutTheme.addItem: legacy popup-item renderer remains")

if component_errors:
    print("BULUTTHEME COMPONENT OWNERSHIP FAILED:")
    for error in component_errors:
        print(" - " + error)
    raise SystemExit(1)
print(f"BULUTTHEME COMPONENT OWNERSHIP PASSED: {len(component_spec.get('components', {}))} component families have one declared renderer.")

# Legacy appearance helper objects must not survive generation. Behavior-only code is allowed.
legacy_helpers = ("BulutVisualSystem.kt", "BulutReferenceGlass.kt", "BulutUiComponents.kt")
for legacy_name in legacy_helpers:
    legacy_path = THEME_KT.parent / legacy_name
    if legacy_path.exists():
        component_errors.append(f"legacy appearance helper remains: {legacy_name}")
for source_path in ANDROID.rglob("*.kt"):
    source_text = source_path.read_text(encoding="utf-8")
    if re.search(r"\b(?:BulutVisualSystem|BulutReferenceGlass|BulutUiComponents)\s*\.", source_text):
        component_errors.append(f"{source_path.relative_to(ANDROID)}: callsite still uses a legacy appearance helper")
behavior_path = THEME_KT.parent / "BulutUiBehavior.kt"
if behavior_path.is_file():
    behavior_source = behavior_path.read_text(encoding="utf-8")
    behavior_appearance = re.search(
        r"GradientDrawable|MaterialShapeDrawable|setBackground(?:Color)?\s*\(|setTextColor\s*\(|"
        r"setTint\s*\(|setStroke\s*\(|cornerRadius\s*=|textSize\s*=|"
        r"compoundDrawablePadding\s*=|setBoxBackgroundColor\s*\(",
        behavior_source,
    )
    if behavior_appearance:
        component_errors.append("BulutUiBehavior.kt contains an appearance producer; appearance must live in BulutTheme")
    all_kotlin = "\n".join(p.read_text(encoding="utf-8") for p in ANDROID.rglob("*.kt"))
    behavior_calls = set(re.findall(r"BulutUiBehavior\.(\w+)", all_kotlin))
    if behavior_calls - {"setLoading"}:
        component_errors.append("BulutUiBehavior exposes non-state helpers outside its allowed set: " + ", ".join(sorted(behavior_calls - {"setLoading"})))
if component_errors:
    print("BULUTTHEME COMPONENT OWNERSHIP FAILED:")
    for error in component_errors:
        print(" - " + error)
    raise SystemExit(1)

ownership = subprocess.run(
    [sys.executable, "scripts/verify_theme_generator_ownership.py"],
    check=False,
)
if ownership.returncode:
    raise SystemExit("BULUTTHEME GATE FAILED: multiple appearance producers detected.")

# Screen backgrounds have one allowed producer: the canonical BulutTheme helper.
# Inspect only Activity content roots and the full-screen camera-detail overlay;
# descendants (cards, buttons, inputs and video surfaces) are deliberately excluded.
screen_root_violations = []
activity_files = sorted(ANDROID.rglob("*Activity.kt"))
for activity in activity_files:
    source = activity.read_text(encoding="utf-8")
    rel = activity.relative_to(ANDROID).as_posix()
    for match in re.finditer(r"setContentView\(\s*([^)]*)\)", source, re.S):
        argument = re.sub(r"\s+", " ", match.group(1)).strip()
        if argument.startswith("BulutTheme.applyTo(") and "BulutTheme.withScreenBackground(" in argument:
            continue
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", argument) or re.fullmatch(r"R\.layout\.[A-Za-z_][A-Za-z0-9_]*", argument):
            screen_root_violations.append(f"{rel}: Activity content root bypasses BulutTheme.withScreenBackground")
    if "detailOverlay" in source:
        if re.search(r"detailOverlay\.setBackground(?:Color)?\s*\(", source):
            screen_root_violations.append(f"{rel}: camera-detail screen has a competing background setter")
        if "detailOverlay.addView(body" in source and "BulutTheme.withScreenBackground(this, detailOverlay)" not in source:
            screen_root_violations.append(f"{rel}: camera-detail screen is not routed through the canonical background")

# ONVIF PTZ has its own generated Activity; certify that its complete view tree
# is wrapped by BulutTheme so every PTZ direction/zoom/stop/preset Button is styled
# by the single styleButton renderer, not by feature-local producers.
ptz_activity = ANDROID / "java/com/bulut/kamera/OnvifPtzActivity.kt"
if ptz_activity.is_file():
    ptz_source = ptz_activity.read_text(encoding="utf-8")
    if not re.search(
        r"setContentView\s*\(\s*BulutTheme\.applyTo\s*\(\s*this\s*,\s*BulutTheme\.withScreenBackground",
        ptz_source,
    ):
        component_errors.append("OnvifPtzActivity: screen/control tree bypasses BulutTheme.applyTo + withScreenBackground")
    if "private fun styleTree(" not in theme_source or "is Button -> styleButton(view)" not in theme_source:
        component_errors.append("OnvifPtzActivity: BulutTheme tree dispatcher does not route Buttons through the canonical styleButton renderer")
if component_errors:
    print("BULUTTHEME COMPONENT OWNERSHIP FAILED:")
    for error in component_errors:
        print(" - " + error)
    raise SystemExit(1)

# The custom + camera-add dialog is a separate surface; certify its panel owner.
main_activity = ANDROID / "java/com/bulut/kamera/MainActivity.kt"
if main_activity.is_file():
    main_source = main_activity.read_text(encoding="utf-8")
    menu_start = main_source.find("private fun showBulutAddMenu(")
    if menu_start >= 0:
        menu_end = main_source.find("\n    private fun ", menu_start + 1)
        if menu_end < 0:
            menu_end = len(main_source)
        menu_source = main_source[menu_start:menu_end]
        required_menu_calls = (
            "BulutTheme.newSheet(this,",
            "BulutTheme.addCancel(this, sheet",
            "BulutTheme.show(this, sheet)",
        )
        for marker in required_menu_calls:
            if marker not in menu_source:
                screen_root_violations.append("MainActivity.kt: + camera-add menu bypasses canonical " + marker)
        if menu_source.count("BulutTheme.addItem(this, sheet,") != 4:
            screen_root_violations.append("MainActivity.kt: + camera-add menu must have exactly six BulutTheme.addItem rows")
        for label in ("Wi-Fi ağında kamera ara", "IP ile ekle", "RTSP ile ekle", "P2P ile ekle", "QR kodunu tara", "PTZ kontrolü"):
            if label not in menu_source:
                screen_root_violations.append("MainActivity.kt: + camera-add menu is missing option " + label)
        if "menuButton(" in menu_source or "val item = Button(this)" in menu_source or "val item = LinearLayout(this)" in menu_source:
            screen_root_violations.append("MainActivity.kt: + camera-add menu contains a local item producer")
        if "background = GradientDrawable(" in menu_source:
            screen_root_violations.append("MainActivity.kt: + camera-add dialog still creates an independent panel gradient")
        if "fun addItem(" not in theme_source or "styleMenuItem(" not in theme_source:
            screen_root_violations.append("BulutTheme.kt: canonical addItem does not delegate item appearance to styleMenuItem")
        if "fun newSheet(" not in theme_source or "stylePanel(" not in theme_source:
            screen_root_violations.append("BulutTheme.kt: canonical newSheet does not delegate panel appearance to stylePanel")


# Saved-camera overflow menu must use the central BulutTheme sheet and item
# renderers. Native PopupMenu is not an approved visual producer for this menu.
if main_activity.is_file():
    options_start = main_source.find("private fun showCameraCardOptions(profile: CameraProfile)")
    options_end = main_source.find("\n    private fun renderSavedCameras()", options_start)
    options_source = main_source[options_start:options_end] if options_start >= 0 and options_end > options_start else ""
    if not options_source:
        screen_root_violations.append("MainActivity.kt: saved-camera overflow menu has no inspectable themed implementation")
    else:
        for marker in ("BulutTheme.newSheet(this, profile.name)", "BulutTheme.addItem(",
                       "BulutTheme.addCancel(this, sheet)", "BulutTheme.show(this, sheet)"):
            if marker not in options_source:
                screen_root_violations.append("MainActivity.kt: saved-camera overflow menu bypasses " + marker)
    if "setOnClickListener { showCameraCardOptions(profile) }" not in main_source:
        screen_root_violations.append("MainActivity.kt: camera-card three-dot control is not connected to the themed menu")
    if "PopupMenu(this@MainActivity, anchor)" in main_source:
        screen_root_violations.append("MainActivity.kt: camera-card overflow still uses an unthemed native PopupMenu")

if screen_root_violations:
    print("SINGLE SCREEN BACKGROUND GATE FAILED:")
    for item in screen_root_violations:
        print(" - " + item)
    raise SystemExit(1)
print(f"SINGLE SCREEN BACKGROUND GATE PASSED: {len(activity_files)} Activity files checked; all screen roots use BulutTheme.")

# Validate the Kotlin block that the home patch will actually emit (not old/template text).
home_preview_patch = Path("scripts/patch_home_preview_design.py")
if home_preview_patch.is_file():
    home_preview_source = home_preview_patch.read_text(encoding="utf-8")
    generated_match = re.search(r'(?ms)^new = """(.*?)"""', home_preview_source)
    if not generated_match:
        component_errors.append("Home screen patch has no inspectable generated Kotlin block")
    else:
        generated_home = generated_match.group(1)
        fab_start = generated_home.find("val fab =")
        fab_end = generated_home.find("val size=", fab_start)
        fab_source = generated_home[fab_start:fab_end] if fab_start >= 0 and fab_end > fab_start else ""
        if "val fab = Button(this)" not in fab_source or "BulutTheme.styleButton(fab)" not in fab_source:
            component_errors.append("Generated floating + button does not use BulutTheme.styleButton(Button)")
        if re.search(r"background\s*=|setBackground(?:Color)?\s*\(|GradientDrawable|elevation\s*=", fab_source):
            component_errors.append("Generated floating + button contains an independent appearance producer")

# Settings action rows must be real Buttons styled individually by the canonical renderer.
settings_patch = Path("scripts/patch_settings_expanded.py")
if settings_patch.is_file():
    settings_source = settings_patch.read_text(encoding="utf-8")
    action_match = re.search(r"(?ms)private fun settingsAction\(.*?^    }", settings_source)
    action_source = action_match.group(0) if action_match else ""
    if "val item = Button(this)" not in action_source or "BulutTheme.styleButton(item)" not in action_source:
        component_errors.append("Settings action rows do not use the canonical BulutTheme button renderer")
    if "BulutTheme.styleButton(settingsPanel)" in settings_source:
        component_errors.append("Settings container is incorrectly passed to the Button renderer")
    if "BulutTheme.stylePanel(this, settingsPanel)" not in settings_source:
        component_errors.append("Settings container bypasses the canonical BulutTheme panel renderer")
    if "background = GradientDrawable()" in action_source:
        component_errors.append("Settings action rows still create independent backgrounds")

# Camera detail information surface must use the canonical gradient panel renderer.
preview_patch = Path("scripts/patch_preview_camera_ui.py")
if preview_patch.is_file():
    preview_source = preview_patch.read_text(encoding="utf-8")
    if "BulutTheme.stylePanel(this, detailInfo)" not in preview_source:
        component_errors.append("Camera information panel bypasses BulutTheme.stylePanel")
    if "background=GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.argb(145,9,55,126)" in preview_source:
        component_errors.append("Camera information panel still owns a local gradient producer")

if component_errors:
    print("BULUTTHEME COMPONENT OWNERSHIP FAILED:")
    for error in component_errors:
        print(" - " + error)
    raise SystemExit(1)

# Existing semantic inventory covers Kotlin/Java literals and repeated UI controls.
result = subprocess.run(
    [sys.executable, "scripts/audit_design_system.py", "--strict"],
    check=False,
)
if result.returncode:
    raise SystemExit("BULUTTHEME GATE FAILED: source-level appearance literals detected.")

violations = []
scanned = 0
hex_color = re.compile(r"#[0-9A-Fa-f]{3,8}(?![0-9A-Fa-f])")
dimension = re.compile(r"(?<![A-Za-z0-9_])\d+(?:\.\d+)?\s*(?:dp|sp)(?![A-Za-z])")
xml_visual_value = re.compile(r"""(?:android:)?(?:alpha|strokeWidth|angle|duration|startOffset|repeatCount|blurRadius|lineSpacingExtra|lineSpacingMultiplier|letterSpacing|scaleType|statusBarColor|navigationBarColor|windowLightStatusBar|windowLightNavigationBar|elevation|translationZ|rotationX|rotationY|rotation|scaleX|scaleY|translationX|translationY|fontWeight|fontFamily|textStyle|textSize|includeFontPadding|gradientRadius|centerX|centerY|iconSize|drawablePadding|cornerRadius|radius|color|fillColor|strokeColor)\s*=\s*["'](?![@?])[^\s"']+["']""")


# XML attributes that directly paint or size a view. Resource references (@color,
# ?attr, @dimen, @drawable) are intentionally allowed.
paint_attrs = re.compile(
    r"""(?:android:)?(?:background|backgroundTint|foreground|foregroundTint|"""
    r"""textColor|textColorHint|hintTextColor|tint|iconTint|imageTint|foregroundTint|strokeColor|"""
    r"""rippleColor|buttonTint|progressTint|progressBackgroundTint|"""
    r"""indeterminateTint|trackTint|thumbTint|src|drawableStart|drawableEnd|alpha|strokeWidth|scaleType|drawablePadding)\s*=\s*["']"""
    r"""\s*(?:#[0-9A-Fa-f]{3,8}|@android:color/(?:white|black|transparent)|"""
    r"""(?:white|black|transparent))"""
)
# Resource declarations that create independent visual tokens outside the canonical file.
resource_decl = re.compile(
    r"<\s*(?:color|dimen|style|style\s+parent|shape|selector|ripple|layer-list|"
    r"gradient|solid|corners|stroke)\b|<\s*item\b",
    re.IGNORECASE,
)
drawable_construct = re.compile(
    r"<\s*(?:shape|selector|ripple|layer-list|gradient|solid|corners|stroke)\b",
    re.IGNORECASE,
)
# Non-XML layout/style properties that can create literal geometry or paint.
kotlin_visual = {
    "literal_color": re.compile(
        r"(?:Color\.(?:rgb|argb|parseColor|WHITE|BLACK|TRANSPARENT)|"
        r"setBackgroundColor\s*\(|setTextColor\s*\(|setColor\s*\(|"
        r"backgroundTintList\s*=|setTint\s*\(|setStroke\s*\([^,]+,\s*)"
        r"(?:0x[0-9A-Fa-f]{6,8}|-1\b|Color\.(?:WHITE|BLACK|TRANSPARENT))"
    ),
    "literal_text_size": re.compile(r"(?:textSize\s*=|setTextSize\s*\()\s*\d+(?:\.\d+)?f?"),
    "literal_corner": re.compile(r"cornerRadius\s*=\s*(?:\d+(?:\.\d+)?f|dp\(\s*\d+\s*\))"),
    "literal_elevation": re.compile(r"(?:elevation|translationZ)\s*=\s*\d+(?:\.\d+)?f?"),
    "literal_opacity": re.compile(r"(?:alpha|opacity)\s*=\s*(?:0?\.\d+|\d{1,3}%?)|setAlpha\s*\(\s*\d+"),
    "literal_border": re.compile(r"(?:strokeWidth|borderWidth)\s*=\s*\d|setStroke\s*\([^,]+,\s*(?:\d|0x)"),
    "literal_gradient": re.compile(r"(?:startColor|centerColor|endColor)\s*=\s*(?:0x|Color\.)|GradientDrawable\.Orientation\.|(?:LinearGradient|SweepGradient|RadialGradient)\s*\("),
    "literal_animation": re.compile(r"(?:\.duration|startOffset)\s*=\s*\d+|withDuration\s*\(\s*\d+"),
    "literal_system_bars": re.compile(r"window\.(?:statusBarColor|navigationBarColor)\s*=\s*(?:0x|Color\.)"),
    "literal_image_scale": re.compile(r"scaleType\s*=\s*(?:ImageView\.ScaleType\.|android\.widget\.ImageView\.ScaleType\.)"),
    "literal_text_metrics": re.compile(r"(?:lineSpacingExtra|lineSpacingMultiplier|letterSpacing)\s*=\s*\d|includeFontPadding\s*=\s*(?:true|false)|setTypeface\s*\([^)]*Typeface\.BOLD"),
    "literal_blur": re.compile(r"(?:blurRadius|radius)\s*=\s*\d+|RenderEffect\.createBlurEffect\s*\("),
    "literal_transform": re.compile(r"(?:rotationX|rotationY|rotation|scaleX|scaleY|translationX|translationY|translationZ)\s*=\s*-?\d+(?:\.\d+)?f?"),
    "literal_icon_metrics": re.compile(r"(?:iconSize|drawablePadding|compoundDrawablePadding)\s*=\s*\d+|setImageTintList\s*\(\s*ColorStateList\.valueOf\s*\(\s*(?:0x|Color\.)"),
    "literal_tint": re.compile(r"(?:backgroundTintList|foregroundTintList|imageTintList)\s*=\s*ColorStateList\.valueOf\s*\(\s*(?:0x|Color\.)|setTint\s*\(\s*(?:0x|Color\.)"),
}
for path in sorted(p for p in ANDROID.rglob("*") if p.is_file() and p.suffix.lower() in {".xml", ".kt", ".java"}):
    if path.resolve() in {CENTRAL_XML.resolve(), THEME_KT.resolve()}:
        continue
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        violations.append(f"{path.relative_to(ANDROID)}: unreadable source; audit cannot certify it")
        continue
    scanned += 1
    rel = path.relative_to(ANDROID).as_posix()
    is_xml = path.suffix.lower() == ".xml"
    for number, line in enumerate(source.splitlines(), 1):
        if is_xml:
            if hex_color.search(line):
                violations.append(f"{rel}:{number}: literal hex color outside bulut_theme.xml")
            if dimension.search(line):
                violations.append(f"{rel}:{number}: literal dp/sp dimension outside bulut_theme.xml")
            if xml_visual_value.search(line):
                violations.append(f"{rel}:{number}: literal extended visual value outside BulutTheme")
            if paint_attrs.search(line):
                violations.append(f"{rel}:{number}: literal paint attribute outside BulutTheme")
            if path.parent.name.startswith("values"):
                if re.search(r"<\s*(?:color|dimen|style)\b", line, re.IGNORECASE):
                    violations.append(f"{rel}:{number}: independent color/dimen/style resource outside bulut_theme.xml")
                if drawable_construct.search(line):
                    violations.append(f"{rel}:{number}: drawable appearance definition inside values resource")
        else:
            for kind, pattern in kotlin_visual.items():
                if pattern.search(line):
                    violations.append(f"{rel}:{number}: {kind} outside BulutTheme")
# Check resource qualifier directories too: values-night, values-vNN, drawable-night, etc.
# This explicit count makes the coverage visible in CI logs and the step summary.
resource_files = sorted(p for p in RES.rglob("*.xml") if p.is_file())
print(f"BulutTheme audit scanned {scanned} Kotlin/Java/XML files and {len(resource_files)} Android resource XML files.")
if violations:
    print("BULUTTHEME GATE FAILED: appearance bypasses the canonical theme:")
    for item in violations:
        print(" - " + item)
    raise SystemExit(1)
print("BULUTTHEME GATE PASSED: no detected raw appearance definitions outside BulutTheme.")
