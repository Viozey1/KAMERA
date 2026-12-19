#!/usr/bin/env python3
"""Fail before source mutation when a visual patch producer is unregistered or altered."""
from pathlib import Path
import hashlib
import json
import re
import sys

ROOT = Path("scripts")
LOCK = ROOT / "theme_freeze.lock.json"
VISUAL_NAME = re.compile(
    r"patch_.*(?:ui|theme|design|preview|screen|button|dialog|background|style|visual|home|splash|icon|navigation|glass|approved).*\.py$",
    re.IGNORECASE,
)

if not LOCK.is_file():
    raise SystemExit("EARLY THEME GATE FAILED: theme_freeze.lock.json is missing")
lock = json.loads(LOCK.read_text(encoding="utf-8"))
frozen = lock.get("files", {})
errors = []

# Every registered theme producer must still match the reviewed SHA-1.
for relative, expected in sorted(frozen.items()):
    path = Path(relative)
    if not path.is_file():
        errors.append(f"{relative}: registered producer file is missing")
        continue
    data = path.read_bytes()
    # theme_freeze.lock.json stores Git blob SHA-1 values, not raw-file SHA-1.
    actual = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\\0" + data).hexdigest()
    if actual != expected:
        errors.append(f"{relative}: producer changed (expected {expected}, got {actual})")

# A newly added appearance patch cannot silently enter the build without review.
candidates = sorted(
    p for p in ROOT.glob("patch_*.py")
    if VISUAL_NAME.fullmatch(p.name)
)
for path in candidates:
    relative = path.as_posix()
    if relative not in frozen:
        errors.append(f"{relative}: visual patch is not registered in theme_freeze.lock.json")

if errors:
    print("EARLY BULUTTHEME PRODUCER GATE FAILED:")
    for error in errors:
        print(" - " + error)
    raise SystemExit(1)

print(
    f"EARLY BULUTTHEME PRODUCER GATE PASSED: "
    f"{len(frozen)} frozen scripts verified; {len(candidates)} visual patch producers registered."
)
