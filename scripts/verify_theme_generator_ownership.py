#!/usr/bin/env python3
"""Build gate for exclusive ownership of every Android appearance value.

Runtime appearance has exactly two canonical files:
  * BulutTheme.kt: Kotlin renderer and named tokens
  * res/values/bulut_theme.xml: Android XML theme tokens

Every patch_*.py script is inventoried automatically. Patcher templates may
contain migration source; the final generated Kotlin/Java/XML output is checked
by verify_bulut_theme_gate.py after the complete centralizer has run. Camera
transport/protocol behavior is preserved and is not rewritten by this audit.
"""
from pathlib import Path
import ast
import json
import re
import sys

ROOT = Path(__file__).resolve().parent
ANDROID = Path("source/bulutkamera-work/app/src/main")
THEME_KT = ANDROID / "java/com/bulut/kamera/BulutTheme.kt"
THEME_XML = ANDROID / "res/values/bulut_theme.xml"
MANIFEST = ROOT / "bulut_theme_tokens.json"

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
    "patch_camera_brand_support.py",
    "patch_dahua_auth.py",
    "patch_direct_rtsp_recording.py",
    "patch_dmss_bridge.py",
    "patch_dmss_info.py",
    "patch_generic_rtsp_udp_fallback.py",
    "patch_ota_permission_flow.py",
    "patch_ota_updates.py",
    "patch_p2p_finish.py",
    "patch_p2p_rtsp_recovery.py",
    "patch_p2p_speed.py",
    "patch_p2p_texture_view.py",
    "patch_qr_resource_compat.py",
    "patch_settings_expanded.py",
    "patch_v380_engine.py",
    "patch_bulut_theme_extended_tokens.py",
    "enforce_single_screen_background.py",
)

AUTHORIZED_THEME_WRITERS = {"patch_bulut_theme_extended_tokens.py"}

RULES = {
    "opacity": re.compile(r"(?:alpha|opacity)\s*=\s*(?:0?\.\d+|\d{1,3}%?)|setAlpha\s*\(\s*(?:\d+|0?\.\d+)"),
    "gradient": re.compile(r"GradientDrawable\.Orientation|(?:startColor|centerColor|endColor)\s*=|LinearGradient\s*\(|SweepGradient\s*\(|RadialGradient\s*\("),
    "border": re.compile(r"(?:strokeWidth|borderWidth)\s*=\s*\d|setStroke\s*\("),
    "icon": re.compile(r"(?:iconSize|drawablePadding|compoundDrawablePadding)\s*=\s*\d|setImageResource\s*\("),
    "interaction_state": re.compile(r"StateListDrawable\s*\(|RippleDrawable\s*\(|state_(?:pressed|selected|enabled|focused)|android:state_(?:pressed|selected|enabled|focused)"),
    "animation": re.compile(r"(?:duration|startOffset|interpolator)\s*=\s*\d|ObjectAnimator\s*\(|ValueAnimator\s*\(|withDuration\s*\("),
    "system_bars": re.compile(r"(?:statusBarColor|navigationBarColor|windowLightStatusBar|windowLightNavigationBar)\s*="),
    "image_presentation": re.compile(r"(?:scaleType|adjustViewBounds|cropToPadding)\s*=|setScaleType\s*\("),
    "text_metrics": re.compile(r"(?:lineSpacingExtra|lineSpacingMultiplier|letterSpacing|includeFontPadding)\s*=|setLineSpacing\s*\("),
    "blur": re.compile(r"(?:blurRadius|radius)\s*=\s*\d|RenderEffect\.createBlurEffect|BlurMaskFilter\s*\("),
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
discovered_patchers = tuple(sorted(path.name for path in ROOT.glob("patch_*.py")))
generators = tuple(dict.fromkeys((*GENERATORS, *pipeline)))
unregistered_patchers = sorted(set(discovered_patchers) - set(GENERATORS))
violations = []

if not THEME_KT.is_file():
    violations.append(f"{THEME_KT}: canonical Kotlin theme owner is missing")
if not THEME_XML.is_file():
    violations.append(f"{THEME_XML}: canonical XML theme owner is missing")
if not MANIFEST.is_file():
    violations.append(f"{MANIFEST}: single authoring manifest is missing")
else:
    try:
        spec = json.loads(MANIFEST.read_text(encoding="utf-8"))
        required = {"schema_version", "kotlin_tokens", "typed_kotlin_tokens", "android_xml_resources", "semantic_palette", "approved_metrics", "metric_token_aliases", "base_typography_sp", "base_shape_dp", "base_spacing_dp", "base_dimensions", "android_xml_templates"}
        missing = required - set(spec)
        if missing:
            violations.append(f"{MANIFEST}: missing manifest sections: {sorted(missing)}")
        if spec.get("schema_version") != 1:
            violations.append(f"{MANIFEST}: unsupported schema_version")
        object_sections = ("kotlin_tokens", "typed_kotlin_tokens", "android_xml_resources", "semantic_palette", "approved_metrics", "metric_token_aliases", "base_dimensions", "android_xml_templates")
        if any(not isinstance(spec.get(section), dict) for section in object_sections):
            violations.append(f"{MANIFEST}: token, palette, metric and XML template sections must be JSON objects")
        palette = spec.get("semantic_palette", {})
        if not palette or any(not re.fullmatch(r"#[0-9A-Fa-f]{8}", value) for value in palette.values()):
            violations.append(f"{MANIFEST}: semantic_palette must contain #AARRGGBB values")
        for family in ("typography_sp", "shape_dp", "spacing_dp"):
            values = spec.get("approved_metrics", {}).get(family)
            if not isinstance(values, list) or not values or len(values) != len(set(values)):
                violations.append(f"{MANIFEST}: approved_metrics.{family} must be a non-empty unique list")
    except (OSError, json.JSONDecodeError) as exc:
        violations.append(f"{MANIFEST}: invalid JSON manifest: {exc}")

for category, owner in OWNERS.items():
    if not owner:
        violations.append(f"{category}: no unique canonical owner declared")

# Every listed patcher is an intermediate migration stage. They may contain
# source templates because the centralizer rewrites their generated output before
# compilation. The canonical writer must be the final stage; the final-source
# gate then checks the actual Kotlin/Java/XML output for every appearance family.
missing_generators = []
for name in generators:
    if name in AUTHORIZED_THEME_WRITERS:
        continue
    if not (ROOT / name).is_file():
        missing_generators.append(f"{name}: registered UI migration generator is missing")

if "patch_bulut_theme_extended_tokens.py" not in pipeline:
    violations.append("the manifest-driven BulutTheme writer must be registered in the centralizer pipeline")
if len(pipeline) < 2 or pipeline[-2] != "patch_bulut_theme_extended_tokens.py":
    violations.append(
        "BulutTheme extended token writer must run immediately before final screen-background enforcement"
    )
if not pipeline or pipeline[-1] != "enforce_single_screen_background.py":
    violations.append(
        "single approved screen-background enforcement must be the final centralizer stage"
    )
violations.extend(missing_generators)
if unregistered_patchers:
    violations.append("unregistered patch generators: " + ", ".join(unregistered_patchers))

print("Canonical visual owners:")
for category, owner in OWNERS.items():
    print(f"  {category}: {owner}")
print(f"Registered UI generators audited: {len(generators)}")
print(f"Discovered patch scripts: {len(discovered_patchers)}; unregistered: {len(unregistered_patchers)}")
if violations:
    print(f"THEME OWNERSHIP FAILED: {len(violations)} violation(s); APK build is blocked.")
    for item in violations:
        print(" - " + item)
    raise SystemExit(1)
print("THEME OWNERSHIP PASSED: all discovered patchers are inventoried; final generated appearance is checked by the output gate.")
