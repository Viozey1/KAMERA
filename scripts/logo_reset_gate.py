#!/usr/bin/env python3
"""Fail the build if legacy launcher/splash resource wiring remains."""
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PATTERN = re.compile(
    r'@mipmap/ic_launcher|@drawable/(?:bulut_splash_logo|ic_cloud_camera_(?:mark|outline))|'
    r'R\.drawable\.(?:bulut_splash_logo|ic_cloud_camera_(?:mark|outline))|'
    r'android:(?:icon|roundIcon)\s*=|Theme\.Bulut\.App|'
    r'fun\s+showSplash\s*\(|scripts/apply_logo\.py|'
    r'ic_launcher(?:_round|_foreground|_background)?\.(?:png|xml)',
    re.IGNORECASE,
)
TEXT_SUFFIXES = {".py", ".kt", ".java", ".xml", ".gradle", ".kts", ".yml", ".yaml", ".json", ".properties", ".sh", ".pro"}
EXCLUDED = {"scripts/logo_reset_gate.py"}

tracked = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True).stdout.decode("utf-8", "replace").split("\0")
hits = []
for rel in filter(None, tracked):
    if rel in EXCLUDED:
        continue
    path = ROOT / rel
    if PATTERN.search(rel):
        hits.append((rel, "PATH", "legacy launcher/splash resource filename"))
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
    print("LEGACY LAUNCHER GATE: FAILED")
    for rel, number, content in hits:
        print(f"{rel}:{number}: {content}")
    print(f"TOTAL HITS: {len(hits)}")
    sys.exit(1)
print("LEGACY LAUNCHER GATE: PASSED")
