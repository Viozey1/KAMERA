#!/usr/bin/env python3
"""Route the ONVIF PTZ screen and all its controls through the canonical BulutTheme tree."""
from pathlib import Path
import re

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/OnvifPtzActivity.kt")
if not p.is_file():
    raise SystemExit("ONVIF PTZ theme wiring: OnvifPtzActivity.kt not found")
s = p.read_text(encoding="utf-8")

# The Activity previously supplied a competing solid root background. Remove
# it so the shared screen-background renderer owns the whole PTZ screen.
s, removed = re.subn(
    r"(?m)^\s*setBackgroundColor\([^\n]*\)\s*\n",
    "",
    s,
)
if removed > 1:
    raise SystemExit(f"ONVIF PTZ theme wiring: found {removed} root background setters; refusing ambiguous edit.")

old = "setContentView(ScrollView(this).apply { addView(root) })"
new = "setContentView(BulutTheme.applyTo(this, BulutTheme.withScreenBackground(this, ScrollView(this).apply { addView(root) })))"
if old in s:
    s = s.replace(old, new, 1)
elif new not in s:
    raise SystemExit("ONVIF PTZ theme wiring: expected content root anchor not found.")

if "BulutTheme.applyTo(this, BulutTheme.withScreenBackground(this" not in s:
    raise SystemExit("ONVIF PTZ theme wiring: screen is not wrapped by the canonical theme.")
p.write_text(s, encoding="utf-8")
print("ONVIF PTZ screen and every nested Button/EditText/TextView now pass through BulutTheme.styleTree.")
