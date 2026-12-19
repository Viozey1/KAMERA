#!/usr/bin/env python3
"""Carry the screenshot's blue gradient/glass palette through all native Activity screens."""
from pathlib import Path

base = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
studio = base / "BulutThemeStudio.kt"
visual = base / "BulutVisualSystem.kt"
if not studio.exists() or not visual.exists():
    raise SystemExit("Global color palette: generated theme sources are missing")

s = studio.read_text(encoding="utf-8")
repls = {
    'val background: String = "#0B2266"': 'val background: String = "#1558A6"',
    'val surface: String = "#1A3F9E"': 'val surface: String = "#407FC6E8"',
    'val surfaceAlt: String = "#102B72"': 'val surfaceAlt: String = "#3068B8E8"',
    'val primary: String = "#3D8BFF"': 'val primary: String = "#287DE0"',
    'val accent: String = "#6CB8FF"': 'val accent: String = "#91D6FF"',
    'val textSecondary: String = "#B8CCF5"': 'val textSecondary: String = "#D8ECFF"',
    'val outline: String = "#4D4DA3"': 'val outline: String = "#80BDEBFF"',
    'val cardStyle: String = "solid"': 'val cardStyle: String = "glass"',
    'val buttonStyle: String = "rounded"': 'val buttonStyle: String = "glass"',
}
for old,new in repls.items():
    if old in s:
        s=s.replace(old,new,1)
    elif new not in s:
        raise SystemExit("Global color palette: profile default anchor missing: "+old)

# Existing saved profiles are left intact: the user's approved choices must not be overwritten.
studio.write_text(s,encoding="utf-8")

# Keep the runtime renderer fully profile-driven. The all-screen patch already calls
# BulutThemeComponents.applySystemBars(activity, theme) and styles roots from that
# active profile; do not replace it with fixed colors here.
v = visual.read_text(encoding="utf-8")
marker = "BULUT_GLOBAL_BLUE_GLASS_PALETTE_V1"
if marker not in v:
    if "BulutThemeComponents.applySystemBars(activity, theme)" not in v:
        raise SystemExit("Global color palette: active-profile system-bar integration missing")
    v += "\\n// " + marker + "\\n"
    visual.write_text(v, encoding="utf-8")

print("Applied screenshot-inspired blue gradient canvas, translucent blue glass surfaces, light-blue accents and white typography defaults across native screens.")
print("Existing user-approved saved theme profiles are preserved; camera preview surfaces and camera actions are untouched.")
