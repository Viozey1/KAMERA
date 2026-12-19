#!/usr/bin/env python3
"""Apply screenshot-inspired translucent glass styling to all native Button controls."""
from pathlib import Path
import re

path = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/BulutVisualSystem.kt")
if not path.exists():
    raise SystemExit("Global glass buttons: BulutVisualSystem.kt missing")
s = path.read_text(encoding="utf-8")
marker = "BULUT_GLOBAL_GLASS_BUTTONS_V2"
if marker not in s:
    # Use the real shared button styling branch; preserve its dispatch and click listeners.
    pattern = r'is Button -> \{.*?\n                \}'
    match = re.search(pattern, s, re.S)
    if not match:
        raise SystemExit("Global glass buttons: shared Button branch not found")
    replacement = """is Button -> {
                    view.setTextColor(android.graphics.Color.WHITE)
                    view.textSize = 14f * theme.textScale
                    view.typeface = android.graphics.Typeface.create(theme.fontFamily,
                        if (theme.fontWeight == "bold") android.graphics.Typeface.BOLD else android.graphics.Typeface.NORMAL)
                    view.background = GradientDrawable().apply {
                        shape = GradientDrawable.RECTANGLE
                        cornerRadius = px(20).toFloat()
                        setColor(android.graphics.Color.argb(38, 255, 255, 255))
                        setStroke(px(1), android.graphics.Color.argb(100, 255, 255, 255))
                    }
                    view.minHeight = px(theme.buttonHeightDp.coerceAtLeast(48))
                    view.setPadding(px(18), view.paddingTop, px(18), view.paddingBottom)
                    view.isAllCaps = false
                    view.stateListAnimator = null
                }"""
    s = s[:match.start()] + replacement + s[match.end():]
    s += "\n// " + marker + "\n"
    path.write_text(s, encoding="utf-8")
print("Applied translucent white glass styling to all native Button controls.")
print("Only visuals changed; click listeners and camera actions are preserved.")
