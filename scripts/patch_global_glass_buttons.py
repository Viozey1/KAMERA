#!/usr/bin/env python3
"""Apply the approved translucent white glass treatment to native action buttons app-wide."""
from pathlib import Path

visual = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/BulutVisualSystem.kt")
if not visual.exists():
    raise SystemExit("Global glass buttons: BulutVisualSystem.kt missing")
s = visual.read_text(encoding="utf-8")
marker = "BULUT_GLOBAL_GLASS_BUTTONS_V1"
if marker not in s:
    start = s.find("            fun buttonShape(): GradientDrawable = GradientDrawable().apply {")
    if start < 0:
        raise SystemExit("Global glass buttons: shared buttonShape() not found")
    end = s.find("\n            when (view) {", start)
    if end < 0:
        raise SystemExit("Global glass buttons: styleTree view dispatch boundary missing")
    replacement = """            fun buttonShape(): GradientDrawable = GradientDrawable().apply {
                shape = GradientDrawable.RECTANGLE
                cornerRadius = px(20).toFloat()
                setColor(android.graphics.Color.argb(38, 255, 255, 255))
                setStroke(px(1), android.graphics.Color.argb(100, 255, 255, 255))
            }"""
    s = s[:start] + replacement + s[end:]
    old = """                is Button -> {
                    view.setTextColor(BulutThemeColors.int(if (theme.buttonStyle == "outline") theme.primary else theme.text))
                    view.textSize = 14f * theme.textScale
                    view.typeface = android.graphics.Typeface.create(theme.fontFamily,
                        if (theme.fontWeight == "bold") android.graphics.Typeface.BOLD else android.graphics.Typeface.NORMAL)
                    view.background = buttonShape()
                    view.minHeight = px(theme.buttonHeightDp)
                    view.isAllCaps = false
                    view.stateListAnimator = null
                }"""
    new = """                is Button -> {
                    view.setTextColor(android.graphics.Color.WHITE)
                    view.textSize = theme.buttonTextSizeSp * theme.textScale
                    view.typeface = android.graphics.Typeface.create(theme.fontFamily,
                        if (theme.fontWeight == "bold") android.graphics.Typeface.BOLD else android.graphics.Typeface.NORMAL)
                    view.background = buttonShape()
                    view.minHeight = px(theme.buttonHeightDp.coerceAtLeast(48))
                    view.setPadding(px(18), view.paddingTop, px(18), view.paddingBottom)
                    view.isAllCaps = false
                    view.stateListAnimator = null
                }"""
    if old not in s:
        raise SystemExit("Global glass buttons: Button styling branch did not match")
    s = s.replace(old, new, 1)
    s += "\n// " + marker + "\n"
    visual.write_text(s, encoding="utf-8")

print("Applied translucent white glass buttons with white borders and rounded corners to every Activity view tree.")
print("Button click listeners, navigation actions, camera controls and camera engines are unchanged.")
