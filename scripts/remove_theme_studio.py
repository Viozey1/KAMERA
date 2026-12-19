#!/usr/bin/env python3
"""Remove the retired Theme Studio implementation from the extracted Android app.

This runs immediately after source archive extraction. It deliberately preserves
BulutTheme.kt and the shared theme resources; only Theme Studio classes/resources
and manifest registrations are candidates for deletion.
"""
from pathlib import Path
import re
import sys

ROOT = Path("source/bulutkamera-work/app/src/main")
if not ROOT.is_dir():
    raise SystemExit(f"Theme Studio cleanup: Android source directory missing: {ROOT}")

studio_name = re.compile(r"(?:bulut)?theme[_-]?studio|themeStudio|ThemeStudio", re.I)
removed = []

# Delete dedicated Theme Studio source and resource files by filename.
for path in sorted(ROOT.rglob("*")):
    if not path.is_file():
        continue
    if studio_name.search(path.stem):
        path.unlink()
        removed.append(str(path))

# Remove explicit ThemeStudioActivity registrations from Android manifests.
for manifest in ROOT.rglob("AndroidManifest.xml"):
    source = manifest.read_text(encoding="utf-8")
    updated = re.sub(
        r"\s*<activity\b(?=[^>]*(?:ThemeStudioActivity|BulutThemeStudio))[^>]*(?:/>|>.*?</activity>)",
        "",
        source,
        flags=re.S,
    )
    if updated != source:
        manifest.write_text(updated, encoding="utf-8")
        removed.append(str(manifest) + " [activity registration]")

# Do not silently ship a dangling Studio launcher or a second theme owner.
# Report exact remaining source references so the build stops before Kotlin compilation.
remaining = []
for path in ROOT.rglob("*"):
    if not path.is_file() or path.suffix.lower() not in {
        ".kt", ".java", ".xml", ".gradle", ".kts"
    }:
        continue
    try:
        source = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        continue
    for number, line in enumerate(source.splitlines(), 1):
        if studio_name.search(line):
            remaining.append(f"{path}:{number}: {line.strip()}")

if remaining:
    print("Theme Studio cleanup found references that need a targeted removal:")
    print("\n".join(remaining[:100]))
    raise SystemExit(1)

print("Theme Studio implementation check passed.")
print(f"Removed dedicated Studio files/registrations: {len(removed)}")
for item in removed:
    print(" - " + item)
print("Canonical BulutTheme source and shared theme resources were preserved.")
