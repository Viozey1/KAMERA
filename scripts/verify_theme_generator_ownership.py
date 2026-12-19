#!/usr/bin/env python3
"""Reject appearance-generating scripts outside the canonical BulutTheme owner."""
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parent
namespace = runpy.run_path(str(ROOT / "centralize_bulut_theme.py"))
pipeline = namespace.get("PIPELINE")
if not isinstance(pipeline, (tuple, list)) or not pipeline:
    raise SystemExit("THEME OWNERSHIP FAILED: cannot identify active theme pipeline.")

# Earlier workflow stages also generate screens before the final BulutTheme pass.
# Keep this list explicit so a new visual generator must be consciously registered.
FEATURE_GENERATORS = (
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
)
all_generators = tuple(dict.fromkeys((*FEATURE_GENERATORS, *pipeline)))

RULES = {
    "color": re.compile(r"Color\.(?:rgb|argb|parseColor)\s*\(|#[0-9A-Fa-f]{6,8}"),
    "typography": re.compile(r"(?:textSize\s*=\s*\d|setTextSize\s*\([^,]+,\s*\d|Typeface\.(?:DEFAULT|SANS_SERIF|SERIF|MONOSPACE))"),
    "shape": re.compile(r"(?:cornerRadius\s*=\s*\d|GradientDrawable\s*\(|setStroke\s*\(|shape\s*=\s*GradientDrawable)"),
    "elevation": re.compile(r"(?:elevation|translationZ)\s*=\s*\d+(?:\.\d+)?f?"),
    "spacing": re.compile(r"(?:dp|sp)\s*\(\s*\d+(?:\.\d+)?\s*\)|\d+(?:\.\d+)?\s*(?:dp|sp)\b"),
}
violations = []
for name in all_generators:
    path = ROOT / name
    if not path.is_file():
        violations.append(f"{name}: active generator missing")
        continue
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("#") or "re.compile(" in stripped:
            continue
        for category, pattern in RULES.items():
            if pattern.search(line):
                violations.append(f"{name}:{number}: independent {category} definition; move value into BulutTheme")
                break

print("Canonical appearance owner: BulutTheme.kt + res/values/bulut_theme.xml")
print("Active and feature generators checked: " + ", ".join(all_generators))
if violations:
    print("THEME OWNERSHIP FAILED: noncanonical appearance producers detected:")
    for item in violations:
        print(" - " + item)
    raise SystemExit(1)
print("THEME OWNERSHIP PASSED: no independent appearance producer in the active pipeline.")
