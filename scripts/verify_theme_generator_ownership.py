#!/usr/bin/env python3
"""Build gate for exclusive ownership of every Android appearance value.

Runtime appearance has exactly two canonical files:
  * BulutTheme.kt: Kotlin renderer and named tokens
  * res/values/bulut_theme.xml: Android XML theme tokens

Every screen/feature patcher is treated as a migration-only generator. If it
contains a concrete color, font, size, shape, elevation, or spacing value, the
build stops and reports the script and line. Camera transport/protocol code is
not scanned unless it is registered here as a UI generator.
"""
from pathlib import Path
import ast
import re
import sys

ROOT = Path(__file__).resolve().parent
ANDROID = Path("source/bulutkamera-work/app/src/main")
THEME_KT = ANDROID / "java/com/bulut/kamera/BulutTheme.kt"
THEME_XML = ANDROID / "res/values/bulut_theme.xml"

# One declared owner per visual-value family. These are runtime owners, not
# patch scripts: all patch scripts must consume these files rather than define
# a competing palette, type scale, shape system, or spacing scale.
OWNERS = {
    "color": "BulutTheme.kt + bulut_theme.xml",
    "typography": "BulutTheme.kt",
    "font_family": "BulutTheme.kt",
    "shape": "BulutTheme.kt",
    "elevation": "BulutTheme.kt",
    "spacing": "BulutTheme.kt",
    "component_style": "BulutTheme.kt",
    "opacity": "BulutTheme.kt + bulut_theme.xml",
    "gradient": "BulutTheme.kt + bulut_theme.xml",
    "border": "BulutTheme.kt + bulut_theme.xml",
    "icon": "BulutTheme.kt + bulut_theme.xml",
    "interaction_state": "BulutTheme.kt + bulut_theme.xml",
    "animation": "BulutTheme.kt + bulut_theme.xml",
    "system_bars": "BulutTheme.kt + bulut_theme.xml",
    "image_presentation": "BulutTheme.kt",
    "text_metrics": "BulutTheme.kt",
    "blur": "BulutTheme.kt + bulut_theme.xml",
}

# All known scripts that can create or rewrite Android UI. This list is
# deliberately explicit and is extended whenever a new UI generator is added.
GENERATORS = (
    "patch_modern_ui.py",
    "patch_approved_light_ui.py",
    "patch_design_system.py",
    "patch_reference_glass_everywhere.py",
    "consolidate_bulut_theme.py",
    "patch_separate_theme_layers.py",
    "patch_force_single_bulut_theme.py",
    "patch_camera_flow_theme.py",
    "patch_home_preview_design.py",
    "patch_preview_camera_ui.py",
    "patch_preview_exact_parity.py",
    "patch_ui_polish.py",
    "patch_dmss_profile_and_form_buttons.py",
    "patch_landscape_fullscreen.py",
    "patch_user_corrections.py",
    "patch_camera_viewer_sizing.py",
    "patch_camera_player_fill.py",
    "patch_channel_fullscreen.py",
    "patch_camera_detail_navigation.py",
    "patch_settings_version_label.py",
    "patch_remote_ui.py",
    "patch_camera_backup.py",
    "patch_multibrand.py",
    "patch_requested_features.py",
    "patch_auto_channels.py",
    "patch_p2p_profiles.py",
    "patch_screen_recording.py",
    "patch_ptz_control_modes.py",
    "patch_p2p_diagnostics.py",
    "patch_generic_rtsp_diagnostics.py",
    "patch_camera_snapshot.py",
    "patch_motion_detection.py",
    "patch_onvif_ptz.py",
    "patch_onvif_presets.py",
    "patch_qr_gallery_picker.py",
    "patch_qr_auto_add.py",
    "patch_qr_universal_formats.py",
    "patch_xmeye_funsdk_qr.py",
    "patch_bulut_theme_extended_tokens.py",
)

AUTHORIZED_THEME_WRITERS = {"patch_bulut_theme_extended_tokens.py"}

RULES = {
    "opacity": re.compile(r"(?:alpha|opacity)\\s*=\\s*(?:0?\\.\\d+|\\d{1,3}%?)|setAlpha\\s*\\(\\s*(?:\\d+|0?\\.\\d+)"),
    "gradient": re.compile(r"GradientDrawable\\.Orientation|(?:startColor|centerColor|endColor)\\s*=|LinearGradient\\s*\\(|SweepGradient\\s*\\(|RadialGradient\\s*\\("),
    "border": re.compile(r"(?:strokeWidth|borderWidth)\\s*=\\s*\\d|setStroke\\s*\\("),
    "icon": re.compile(r"(?:iconSize|drawablePadding|compoundDrawablePadding)\\s*=\\s*\\d|setImageResource\\s*\\("),
    "interaction_state": re.compile(r"StateListDrawable\\s*\\(|RippleDrawable\\s*\\(|state_(?:pressed|selected|enabled|focused)|android:state_(?:pressed|selected|enabled|focused)"),
    "animation": re.compile(r"(?:duration|startOffset|interpolator)\\s*=\\s*\\d|ObjectAnimator\\s*\\(|ValueAnimator\\s*\\(|withDuration\\s*\\("),
    "system_bars": re.compile(r"(?:statusBarColor|navigationBarColor|windowLightStatusBar|windowLightNavigationBar)\\s*="),
    "image_presentation": re.compile(r"(?:scaleType|adjustViewBounds|cropToPadding)\\s*=|setScaleType\\s*\\("),
    "text_metrics": re.compile(r"(?:lineSpacingExtra|lineSpacingMultiplier|letterSpacing|includeFontPadding)\\s*=|setLineSpacing\\s*\\("),
    "blur": re.compile(r"(?:blurRadius|radius)\\s*=\\s*\\d|RenderEffect\\.createBlurEffect|BlurMaskFilter\\s*\\("),
    "color": re.compile(
        r"Color\.(?:rgb|argb|parseColor)\s*\(|"
        r"#[0-9A-Fa-f]{6,8}(?![0-9A-Fa-f])|"
        r"(?:setBackgroundColor|setTextColor)\s*\(\s*(?:-?\d|Color\.)"
    ),
    "typography": re.compile(
        r"textSize\s*=\s*\d|setTextSize\s*\([^,]+,\s*\d|"
        r"letterSpacing\s*=\s*\d|textStyle\s*=\s*"
    ),
    "font_family": re.compile(
        r"Typeface\.(?:DEFAULT|DEFAULT_BOLD|SANS_SERIF|SERIF|MONOSPACE)|"
        r"fontFamily\s*=|setTypeface\s*\("
    ),
    "shape": re.compile(
        r"cornerRadius\s*=\s*\d|GradientDrawable\s*\(|"
        r"setCornerRadius\s*\(|setStroke\s*\(|"
        r"shape\s*=\s*GradientDrawable"
    ),
    "elevation": re.compile(r"(?:elevation|translationZ)\s*=\s*\d+(?:\.\d+)?f?"),
    "spacing": re.compile(
        r"(?:dp|sp)\s*\(\s*\d+(?:\.\d+)?\s*\)|"
        r"\d+(?:\.\d+)?\s*(?:dp|sp)\b|"
        r"\d+\s*\*\s*(?:density|resources\.displayMetrics\.density)"
    ),
    "component_style": re.compile(
        r"GradientDrawable\.Orientation|RippleDrawable\s*\(|"
        r"MaterialShapeDrawable\s*\(|StateListDrawable\s*\("
    ),
}

def active_pipeline():
    path = ROOT / "centralize_bulut_theme.py"
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError) as exc:
        raise SystemExit(f"THEME OWNERSHIP FAILED: cannot parse centralizer: {exc}")
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "PIPELINE"
            for target in node.targets
        ):
            try:
                values = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                break
            if isinstance(values, (tuple, list)) and values:
                return tuple(values)
    raise SystemExit("THEME OWNERSHIP FAILED: active centralizer pipeline is missing.")

pipeline = active_pipeline()
generators = tuple(dict.fromkeys((*GENERATORS, *pipeline)))
violations = []

if not THEME_KT.is_file():
    violations.append(f"{THEME_KT}: canonical Kotlin theme owner is missing")
if not THEME_XML.is_file():
    violations.append(f"{THEME_XML}: canonical XML theme owner is missing")

for category, owner in OWNERS.items():
    if not owner:
        violations.append(f"{category}: no unique canonical owner declared")

for name in generators:
    if name in AUTHORIZED_THEME_WRITERS:
        continue
    path = ROOT / name
    if not path.is_file():
        violations.append(f"{name}: registered UI generator is missing")
        continue
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        violations.append(f"{name}: cannot audit generator: {exc}")
        continue
    for number, line in enumerate(lines, 1):
        stripped = line.strip()
        # Ignore comments and regex declarations; do NOT ignore generated Kotlin
        # template lines, where concrete appearance values are actual output.
        if stripped.startswith("#") or "re.compile(" in stripped:
            continue
        for category, pattern in RULES.items():
            if pattern.search(line):
                violations.append(
                    f"{name}:{number}: independent {category} producer; "
                    f"the sole owner is {OWNERS[category]}"
                )

print("Canonical visual owners:")
for category, owner in OWNERS.items():
    print(f"  {category}: {owner}")
print(f"Registered UI generators audited: {len(generators)}")
if violations:
    print(f"THEME OWNERSHIP FAILED: {len(violations)} violation(s); APK build is blocked.")
    for item in violations:
        print(" - " + item)
    raise SystemExit(1)
print("THEME OWNERSHIP PASSED: no registered generator defines independent appearance values.")
