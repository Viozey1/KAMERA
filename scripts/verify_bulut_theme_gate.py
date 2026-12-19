#!/usr/bin/env python3
"""Final build gate: reject Android appearance definitions outside BulutTheme."""
from pathlib import Path
import re
import subprocess
import sys

ANDROID = Path("source/bulutkamera-work/app/src/main")
CENTRAL_XML = ANDROID / "res/values/bulut_theme.xml"

if not ANDROID.is_dir():
    raise SystemExit(f"Android source directory missing: {ANDROID}")
if not CENTRAL_XML.is_file():
    raise SystemExit(f"Central theme resource file missing: {CENTRAL_XML}")

# Keep the existing Kotlin/Java/XML literal audit as the first layer.
result = subprocess.run(
    [sys.executable, "scripts/audit_design_system.py", "--strict"],
    check=False,
)
if result.returncode:
    raise SystemExit("BULUTTHEME GATE FAILED: raw appearance literals detected.")

# Resource-level checks: non-central XML may use theme references, but may not
# declare a second palette/dimension/style source or embed literal appearance.
violations = []
hex_color = re.compile(r"#[0-9A-Fa-f]{3,8}(?![0-9A-Fa-f])")
dimension = re.compile(r'(?<![A-Za-z0-9_])\d+(?:\.\d+)?\s*(?:dp|sp)(?![A-Za-z])')
appearance_declaration = re.compile(
    r"<\s*(?:color|dimen|style|item)\b|<\s*style\b", re.IGNORECASE
)
for path in sorted((ANDROID / "res").rglob("*.xml")):
    if path.resolve() == CENTRAL_XML.resolve():
        continue
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        continue
    rel = path.relative_to(ANDROID).as_posix()
    for number, line in enumerate(source.splitlines(), 1):
        if hex_color.search(line):
            violations.append(f"{rel}:{number}: hard-coded hex color outside bulut_theme.xml")
        if dimension.search(line):
            violations.append(f"{rel}:{number}: hard-coded dp/sp dimension outside bulut_theme.xml")
        if path.parent.name.startswith("values") and appearance_declaration.search(line):
            if re.search(r"<\s*(?:color|dimen|style)\b", line, re.IGNORECASE):
                violations.append(f"{rel}:{number}: appearance resource declaration outside bulut_theme.xml")

if violations:
    print("BULUTTHEME GATE FAILED: appearance bypasses the central theme:")
    for item in violations:
        print(" - " + item)
    raise SystemExit(1)

print("BULUTTHEME GATE PASSED: no detected Android appearance definitions bypass BulutTheme.")
