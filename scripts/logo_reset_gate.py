#!/usr/bin/env python3
"""Temporary audit gate: fail and enumerate every tracked logo/launcher implementation hit."""
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PATTERN = re.compile(
    r"logo|ic_launcher|bulut_splash|ic_cloud_camera|bulut_kamera_app_icon|"
    r"android:icon|roundIcon|mipmap-anydpi-v26",
    re.IGNORECASE,
)
TEXT_SUFFIXES = {
    ".py", ".kt", ".java", ".xml", ".gradle", ".kts", ".yml", ".yaml",
    ".json", ".properties", ".sh", ".pro",
}
EXCLUDED = {
    "scripts/logo_reset_gate.py",
    "logo/logo.jpg",       # Preserve the user's original image as the source for the fresh implementation.
    "logo/README.txt",
}

tracked = subprocess.run(
    ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True
).stdout.decode("utf-8", "replace").split("\0")

hits = []
for rel in filter(None, tracked):
    if rel in EXCLUDED:
        continue
    path = ROOT / rel
    # Binary/generated resource files are detected by their path, not decoded as text.
    if PATTERN.search(rel):
        hits.append((rel, "PATH", "logo/launcher-related filename"))
    if path.suffix.lower() not in TEXT_SUFFIXES or not path.is_file():
        continue
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (UnicodeError, OSError):
        continue
    for number, line in enumerate(lines, 1):
        if PATTERN.search(line):
            hits.append((rel, number, line.strip()))

if hits:
    print("LOGO RESET GATE: FAILED — legacy logo/launcher implementation found.")
    print("The original source image logo/logo.jpg is intentionally preserved.")
    print("Remove or replace each implementation hit before reopening the gate.")
    for rel, number, content in hits:
        print(f"{rel}:{number}: {content}")
    print(f"TOTAL HITS: {len(hits)}")
    sys.exit(1)

print("LOGO RESET GATE: PASSED — no tracked logo/launcher implementation found.")
