#!/usr/bin/env python3
"""Verify static original JPEG; never generate or rewrite resources."""
import argparse
from pathlib import Path
from zipfile import ZipFile
ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "logo/logo.jpg"
RES = ROOT / "source/bulutkamera-work/app/src/main/res"
p = argparse.ArgumentParser()
p.add_argument("--phase", choices=["source", "apk"], required=True)
p.add_argument("--apk", type=Path)
a = p.parse_args()
original = SOURCE.read_bytes()
assert (RES / "drawable-nodpi/logo_inapp.jpg").read_bytes() == original, "Original JPEG mismatch"
assert not (ROOT / "scripts/generate_logo_assets.py").exists(), "Legacy generator exists"
for f in RES.rglob("*.png"):
    assert not f.stem.startswith(("logo_", "ic_launcher")), f"Legacy logo PNG: {f}"
if a.phase == "apk":
    with ZipFile(a.apk) as z:
        assert any(n.startswith("res/") and n.endswith(".jpg") and z.read(n) == original for n in z.namelist()), "Original JPEG missing from APK"
print("Static original JPEG verified")
