#!/usr/bin/env python3
"""Apply the approved two-item bottom navigation labels after UI generation."""
from pathlib import Path
p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = p.read_text(encoding="utf-8")
old = 'homeNav=navItem("⌂","Ev",true)'
new = 'homeNav=navItem("⌂","Ana Sayfa",true)'
if old not in s:
    if new in s:
        print("Home navigation label already correct.")
    else:
        raise SystemExit("Expected home navigation label anchor not found; refusing a blind edit.")
else:
    s = s.replace(old, new, 1)
    p.write_text(s, encoding="utf-8")
    print("Bottom navigation label corrected: Ev -> Ana Sayfa; two-tab structure and floating + remain unchanged.")
