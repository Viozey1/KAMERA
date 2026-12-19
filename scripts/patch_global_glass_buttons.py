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
    # The all-screen generator already applies the active profile to Button controls.
    # Do not replace it with hard-coded white/alpha/radius values in this late workflow step.
    if "view.background = buttonShape()" not in s or "when (theme.buttonStyle)" not in s:
        raise SystemExit("Global glass buttons: profile-driven shared Button renderer missing")
    s += "\n// " + marker + "\n"
    path.write_text(s, encoding="utf-8")
print("Verified profile-driven translucent glass Button styling; no fixed palette overrides applied.")
print("Only visuals changed; click listeners and camera actions are preserved.")
