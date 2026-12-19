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

# Bind the home header, empty state, logo tile and floating add control to semantic roles.
visual_start = s.index("        val header = LinearLayout(this).apply {", s.index(screen_anchor))
visual_end = s.index("        val settingsPanel = LinearLayout(this).apply {", visual_start)
home_visual = s[visual_start:visual_end]
home_visual = home_visual.replace("setColor(BulutDesignTokens.COLOR_PRIMARY)", "setColor(BulutThemeColors.int(activeHomeTheme.primary))")
home_visual = home_visual.replace("setStroke((BulutDesignTokens.DP_1*density).toInt(), BulutDesignTokens.COLOR_PRIMARY)",
                                  "setStroke((BulutDesignTokens.DP_1*density).toInt(), BulutThemeColors.int(activeHomeTheme.primary))")
home_visual = home_visual.replace("setTextColor(BulutDesignTokens.COLOR_ON_SURFACE)",
                                  "setTextColor(BulutThemeColors.int(activeHomeTheme.text))")
home_visual = home_visual.replace("setTextColor(BulutDesignTokens.COLOR_ACCENT)",
                                  "setTextColor(BulutThemeColors.int(activeHomeTheme.accent))")
home_visual = home_visual.replace("setTextColor(BulutDesignTokens.COLOR_ON_SURFACE_VARIANT)",
                                  "setTextColor(BulutThemeColors.int(activeHomeTheme.textSecondary))")
home_visual = home_visual.replace(
    "intArrayOf(BulutDesignTokens.COLOR_ON_SURFACE_VARIANT, BulutDesignTokens.COLOR_ACCENT, BulutDesignTokens.COLOR_PRIMARY)",
    "intArrayOf(BulutThemeColors.int(activeHomeTheme.textSecondary), BulutThemeColors.int(activeHomeTheme.accent), BulutThemeColors.int(activeHomeTheme.primary))"
)
home_visual = home_visual.replace(
    "setStroke((BulutDesignTokens.DP_1*density).toInt().coerceAtLeast(1), BulutDesignTokens.COLOR_ON_SURFACE_VARIANT)",
    "setStroke((BulutDesignTokens.DP_1*density).toInt().coerceAtLeast(1), BulutThemeColors.int(activeHomeTheme.outline))"
)
home_visual = home_visual.replace(
    "intArrayOf(BulutDesignTokens.COLOR_SURFACE, BulutDesignTokens.COLOR_ONLINE)",
    "intArrayOf(BulutThemeColors.int(activeHomeTheme.primary), BulutThemeColors.int(activeHomeTheme.accent))"
)
s = s[:visual_start] + home_visual + s[visual_end:]

a = s.index("    private fun buildCameraCard(profile: CameraProfile): View {")
b = s.index("\n    private fun ", a + 10)
card = s[a:b]
card = card.replace(
    "        val density = resources.displayMetrics.density",
    "        val density = resources.displayMetrics.density\n        val theme = BulutThemeStore.active(this)",
    1
)
# The design-token pass runs before this script, so target the generated token names.
card = card.replace("setColor(BulutDesignTokens.COLOR_ON_SURFACE)", "setColor(BulutThemeColors.int(theme.surface))", 1)
card = card.replace("cornerRadius = BulutDesignTokens.DP_18 * density", "cornerRadius = theme.cardRadiusDp * density", 1)
card = card.replace(
    "setStroke(dp(BulutDesignTokens.DP_1), BulutDesignTokens.COLOR_ON_SURFACE_VARIANT)",
    "setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.outline))", 1
)
card = card.replace(
    "background = GradientDrawable().apply {\n                setColor(BulutThemeColors.int(theme.surface))\n                cornerRadius = theme.cardRadiusDp * density\n                setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.outline))\n            }",
    """background = GradientDrawable().apply {
                cornerRadius = theme.cardRadiusDp * density
                when (theme.cardStyle) {
                    "outlined" -> { setColor(BulutThemeColors.int(theme.background)); setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.outline)) }
                    "glass" -> { setColor(BulutThemeColors.int(theme.surface)); setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.outline)) }
                    "soft" -> setColor(BulutThemeColors.int(theme.surfaceAlt))
                    else -> setColor(BulutThemeColors.int(theme.surface))
                }
            }""", 1
)
card = card.replace("setColor(BulutDesignTokens.COLOR_ON_SURFACE_VARIANT)", "setColor(BulutThemeColors.int(theme.surfaceAlt))")
card = card.replace("setStroke(dp(BulutDesignTokens.DP_1), BulutDesignTokens.COLOR_ON_SURFACE_VARIANT)",
                    "setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.outline))")
card = card.replace("cornerRadius = BulutDesignTokens.DP_14 * density", "cornerRadius = (theme.cardRadiusDp / 1.5f) * density")
icon_before = """background = GradientDrawable().apply {
                setColor(BulutThemeColors.int(theme.surfaceAlt))
                cornerRadius = (theme.cardRadiusDp / 1.5f) * density
                setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.outline))
            }"""
icon_after = """background = GradientDrawable().apply {
                when (theme.iconStyle) {
                    "filled" -> { setColor(BulutThemeColors.int(theme.primary)); setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.primary)) }
                    "duotone" -> { setColor(BulutThemeColors.int(theme.surfaceAlt)); setStroke(dp(BulutDesignTokens.DP_2), BulutThemeColors.int(theme.accent)) }
                    "sharp" -> { setColor(BulutThemeColors.int(theme.surfaceAlt)); setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.outline)); cornerRadius = 0f }
                    "rounded" -> { setColor(BulutThemeColors.int(theme.surfaceAlt)); setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.outline)); cornerRadius = dp(BulutDesignTokens.DP_12).toFloat() }
                    else -> { setColor(BulutThemeColors.int(theme.surfaceAlt)); setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.outline)); cornerRadius = (theme.cardRadiusDp / 1.5f) * density }
                }
            }"""
if icon_before not in card:
    raise SystemExit("Theme Studio home pilot: icon style anchor missing")
card = card.replace(icon_before, icon_after, 1)
card = card.replace("cornerRadius = BulutDesignTokens.DP_7 * density", "cornerRadius = (theme.cardRadiusDp / 2f) * density")
card = card.replace("elevation = BulutDesignTokens.DP_2 * density",
                    "elevation = if (theme.cardStyle == \"elevated\") dp(BulutDesignTokens.DP_4).toFloat() else dp(BulutDesignTokens.DP_2).toFloat()", 1)
card = card.replace("setTextColor(BulutDesignTokens.COLOR_PRIMARY)", "setTextColor(BulutThemeColors.int(theme.accent))")
card = card.replace("setTextColor(BulutDesignTokens.COLOR_ON_SURFACE)", "setTextColor(BulutThemeColors.int(theme.text))")
card = card.replace("setTextColor(BulutDesignTokens.COLOR_ON_SURFACE_VARIANT)", "setTextColor(BulutThemeColors.int(theme.textSecondary))")
card = card.replace(
    "text = profile.name\n            textSize = BulutDesignTokens.TEXT_SIZE_14_SP\n            setTextColor(BulutThemeColors.int(theme.accent))",
    "text = profile.name\n            textSize = BulutDesignTokens.TEXT_SIZE_14_SP * theme.textScale\n            setTextColor(BulutThemeColors.int(theme.text))", 1
)
card = card.replace(
    "setColor(if (isConnected) BulutDesignTokens.COLOR_ONLINE else BulutDesignTokens.COLOR_PRIMARY)",
    "setColor(if (isConnected) BulutThemeColors.int(theme.success) else BulutThemeColors.int(theme.textSecondary))", 1
)
card = card.replace(
    "setTextColor(if (isConnected) BulutDesignTokens.COLOR_ONLINE else BulutDesignTokens.COLOR_PRIMARY)",
    "setTextColor(if (isConnected) BulutThemeColors.int(theme.success) else BulutThemeColors.int(theme.textSecondary))", 1
)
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

home_surface_anchor = "        root.setBackgroundColor(BulutDesignTokens.COLOR_TRANSPARENT)"
if s.count(home_surface_anchor) != 1:
    raise SystemExit("Theme Studio home pilot: unique home camera-section surface anchor missing")
s = s.replace(home_surface_anchor, '''        // Keep this one outer home surface transparent without changing its layout or children.
        root.tag = "no_theme_surface"
        root.background = android.graphics.drawable.ColorDrawable(android.graphics.Color.TRANSPARENT)
        root.backgroundTintList = null
        root.foreground = null
        root.elevation = 0f
        root.translationZ = 0f
        root.stateListAnimator = null
        root.clipToOutline = false
''', 1)

p.write_text(s, encoding="utf-8")
print("Applied approved Theme Studio background, system bars, saved-camera card roles, and camera-grid columns to MainActivity only.")
print("Camera actions, repository operations, QR/P2P/DMSS/XMEye/RTSP, recording, and playback code were not edited.")
