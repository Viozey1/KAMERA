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
replacements = [
    ("setColor(Color.WHITE)", "setColor(BulutThemeColors.int(theme.surface))"),
    ("cornerRadius = 18f * density", "cornerRadius = theme.cardRadiusDp * density"),
    ("setStroke(dp(1), Color.rgb(195, 218, 241))", "setStroke(dp(1), BulutThemeColors.int(theme.outline))"),
    ("setColor(Color.rgb(231, 243, 255))", "setColor(BulutThemeColors.int(theme.surfaceAlt))"),
    ("setTextColor(Color.rgb(22, 119, 223))", "setTextColor(BulutThemeColors.int(theme.accent))"),
    ("setTextColor(Color.rgb(18, 54, 92))", "setTextColor(BulutThemeColors.int(theme.text))"),
    ("setTextColor(Color.rgb(91, 116, 145))", "setTextColor(BulutThemeColors.int(theme.textSecondary))"),
    ("setColor(Color.rgb(231, 243, 255))", "setColor(BulutThemeColors.int(theme.surfaceAlt))"),
]
for old, new in replacements:
    if old in card:
        card = card.replace(old, new, 1)
card = card.replace("Color.rgb(28, 177, 119)", "BulutThemeColors.int(theme.success)", 1)
card = card.replace("Color.rgb(20, 137, 92)", "BulutThemeColors.int(theme.success)", 1)
card = card.replace("Color.rgb(103, 125, 150)", "BulutThemeColors.int(theme.textSecondary)", 1)
card = card.replace("textSize = 14f", "textSize = 14f * theme.textScale", 1)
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
    "            if (pair.size == 1) row.addView(View(this), LinearLayout.LayoutParams(0, dp(154), 1f))",
    "            repeat((columns - pair.size).coerceAtLeast(0)) { row.addView(View(this), LinearLayout.LayoutParams(0, dp(154), 1f)) }",
    1
)
s = s[:render_start] + render + s[render_end:]

p.write_text(s, encoding="utf-8")
print("Applied approved Theme Studio background, system bars, saved-camera card roles, and camera-grid columns to MainActivity only.")
print("Camera actions, repository operations, QR/P2P/DMSS/XMEye/RTSP, recording, and playback code were not edited.")
