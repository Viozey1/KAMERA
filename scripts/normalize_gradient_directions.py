#!/usr/bin/env python3
"""Normalize every Android GradientDrawable direction to the home-screen diagonal."""
from pathlib import Path
import re

ROOT = Path("source/bulutkamera-work/app/src/main/java")
if not ROOT.exists():
    raise SystemExit("Gradient direction pass: generated Kotlin source directory missing")

pattern = re.compile(r"GradientDrawable\.Orientation\.(TOP_BOTTOM|BOTTOM_TOP|LEFT_RIGHT|RIGHT_LEFT|TL_BR|TR_BL|BL_TR|BR_TL)")
changed = 0
seen = 0
for path in ROOT.rglob("*.kt"):
    source = path.read_text(encoding="utf-8")
    seen += len(pattern.findall(source))
    updated, count = pattern.subn("GradientDrawable.Orientation.TL_BR", source)
    if count:
        path.write_text(updated, encoding="utf-8")
        changed += count

if seen == 0:
    raise SystemExit("Gradient direction pass: no explicit GradientDrawable orientations found")
print(f"Normalized {changed} gradient declarations across {seen} detected declarations to TL_BR.")
print("Reference direction: home screen, top-left to bottom-right. Camera stream rendering is not modified.")
