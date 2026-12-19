#!/usr/bin/env python3
"""Apply the approved Theme Studio profile to the home screen only; preserve camera actions."""
from pathlib import Path
import re

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
if not p.exists():
    raise SystemExit("Theme Studio home pilot: MainActivity.kt missing")
s = p.read_text(encoding="utf-8")

screen_anchor = '        val screen = FrameLayout(this).apply {\n            tag = "bulut-main-screen"'
if s.count(screen_anchor) != 1:
    raise SystemExit("Theme Studio home pilot: unique tagged home screen not found")
s = s.replace(screen_anchor, '        val activeHomeTheme = BulutThemeStore.active(this)\n' + screen_anchor, 1)

start = s.index(screen_anchor)
end = s.index("\n        }", start)
block = s[start:end]
block2, count = re.subn(r'\n\s*background = GradientDrawable\([\s\S]*', '\n            setBackgroundColor(BulutThemeColors.int(activeHomeTheme.background))', block, count=1)
if count != 1:
    raise SystemExit("Theme Studio home pilot: home canvas background anchor missing")
s = s[:start] + block2 + s[end:]

if s.count("setContentView(screen)") != 1:
    raise SystemExit("Theme Studio home pilot: expected one home setContentView(screen)")
s = s.replace("        setContentView(screen)", "        setContentView(screen)\n        BulutThemeComponents.applySystemBars(this, activeHomeTheme)", 1)

a = s.index("    private fun buildCameraCard(profile: CameraProfile): View {")
b = s.index("\n    private fun ", a + 10)
card = s[a:b]
card = card.replace(
    "        val density = resources.displayMetrics.density",
    "        val density = resources.displayMetrics.density\n        val theme = BulutThemeStore.active(this)",
    1
)
# The design-token pass runs before this script, so target the generated token names.
replacements = [
    ("setColor(BulutDesignTokens.COLOR_ON_SURFACE)", "setColor(BulutThemeColors.int(theme.surface))"),
    ("cornerRadius = BulutDesignTokens.DP_18 * density", "cornerRadius = theme.cardRadiusDp * density"),
    ("setStroke(dp(BulutDesignTokens.DP_1), BulutDesignTokens.COLOR_ON_SURFACE_VARIANT)",
     "setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.outline))"),
    ("setColor(BulutDesignTokens.COLOR_ON_SURFACE_VARIANT)", "setColor(BulutThemeColors.int(theme.surfaceAlt))"),
    ("setTextColor(BulutDesignTokens.COLOR_PRIMARY)", "setTextColor(BulutThemeColors.int(theme.accent))"),
    ("setTextColor(BulutDesignTokens.COLOR_ON_SURFACE)", "setTextColor(BulutThemeColors.int(theme.text))"),
    ("setTextColor(BulutDesignTokens.COLOR_ON_SURFACE_VARIANT)", "setTextColor(BulutThemeColors.int(theme.textSecondary))"),
]
for old, new in replacements:
    if old in card:
        card = card.replace(old, new, 1)
card = card.replace(
    "setColor(if (isConnected) BulutDesignTokens.COLOR_ONLINE else BulutDesignTokens.COLOR_PRIMARY)",
    "setColor(if (isConnected) BulutThemeColors.int(theme.success) else BulutThemeColors.int(theme.textSecondary))", 1
)
card = card.replace(
    "setTextColor(if (isConnected) BulutDesignTokens.COLOR_ONLINE else BulutDesignTokens.COLOR_PRIMARY)",
    "setTextColor(if (isConnected) BulutThemeColors.int(theme.success) else BulutThemeColors.int(theme.textSecondary))", 1
)
card = card.replace("textSize = BulutDesignTokens.TEXT_SIZE_14_SP",
                    "textSize = BulutDesignTokens.TEXT_SIZE_14_SP * theme.textScale", 1)
s = s[:a] + card + s[b:]

render_start = s.index("    private fun renderSavedCameras() {")
render_end = s.index("    private fun buildCameraCard(profile: CameraProfile): View {", render_start)
render = s[render_start:render_end]
if "profiles.chunked(2)" not in render:
    raise SystemExit("Theme Studio home pilot: camera grid chunk anchor missing")
render = render.replace(
    "        profiles.chunked(2).forEach { pair ->",
    "        val columns = BulutThemeStore.active(this).cameraGridColumns.coerceIn(1, 4)\n        profiles.chunked(columns).forEach { pair ->",
    1
)
render = render.replace(
    "            if (pair.size == 1) row.addView(View(this), LinearLayout.LayoutParams(0, dp(BulutDesignTokens.DP_154), 1f))",
    "            repeat((columns - pair.size).coerceAtLeast(0)) { row.addView(View(this), LinearLayout.LayoutParams(0, dp(BulutDesignTokens.DP_154), 1f)) }",
    1
)
s = s[:render_start] + render + s[render_end:]

p.write_text(s, encoding="utf-8")
print("Applied approved Theme Studio background, system bars, saved-camera card roles, and camera-grid columns to MainActivity only.")
print("Camera actions, repository operations, QR/P2P/DMSS/XMEye/RTSP, recording, and playback code were not edited.")
