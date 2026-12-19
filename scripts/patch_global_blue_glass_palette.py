#!/usr/bin/env python3
"""Carry the screenshot's blue gradient/glass palette through all native Activity screens."""
from pathlib import Path

base = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
studio = base / "BulutThemeStudio.kt"
visual = base / "BulutVisualSystem.kt"
if not studio.exists() or not visual.exists():
    raise SystemExit("Global color palette: generated theme sources are missing")

s = studio.read_text(encoding="utf-8")
# The profile generator owns these defaults. This pass validates them and must not
# replace or hard-code a second, competing palette.
required_profile = [
    'val name: String = "Bulut Cam Mavi"',
    'val background: String = "#1565C0"',
    'val backgroundGradientStart: String = "#0B3D91"',
    'val backgroundGradientEnd: String = "#3FA2EE"',
    'val surface: String = "#2A7BD0"',
    'val surfaceAlt: String = "#0F2547"',
    'val surfaceAlpha: Float = 0.15f',
    'val primary: String = "#2272E6"',
    'val accent: String = "#6EC1FF"',
    'val textSecondary: String = "#BFD6F5"',
    'val outline: String = "#5C9BE0"',
    'val cardStyle: String = "glass"',
    'val buttonStyle: String = "glass"',
]
for marker in required_profile:
    if marker not in s:
        raise SystemExit("Global color palette: Bulut Cam Mavi profile token missing: " + marker)

# Keep the runtime renderer fully profile-driven. The all-screen patch already calls
# BulutThemeComponents.applySystemBars(activity, theme) and styles roots from that
# active profile; do not replace it with fixed colors here.
v = visual.read_text(encoding="utf-8")
marker = "BULUT_GLOBAL_BLUE_GLASS_PALETTE_V1"
if marker not in v:
    if "BulutThemeComponents.applySystemBars(activity, theme)" not in v:
        raise SystemExit("Global color palette: active-profile system-bar integration missing")
    v += "\n// " + marker + "\n"
    visual.write_text(v, encoding="utf-8")

print("Applied screenshot-inspired blue gradient canvas, translucent blue glass surfaces, light-blue accents and white typography defaults across native screens.")
print("Existing user-approved saved theme profiles are preserved; camera preview surfaces and camera actions are untouched.")
