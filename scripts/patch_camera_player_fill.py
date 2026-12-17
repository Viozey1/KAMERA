#!/usr/bin/env python3
from pathlib import Path

main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = main.read_text(encoding="utf-8")
MARKER = "CAMERA_PLAYER_FILL_MODE_V1"

if MARKER in s:
    print("Camera PlayerView FILL mode already applied.")
    raise SystemExit(0)

old = "androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FIT"
count = s.count(old)
if count < 2:
    raise SystemExit(
        f"Expected at least 2 FIT PlayerView settings, found {count}; refusing partial patch."
    )

s = s.replace(old, "androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FILL")
s += "\n// " + MARKER + "\n"
main.write_text(s, encoding="utf-8")
print(f"Set {count} camera PlayerView resize settings to FILL (no letterboxing).")
