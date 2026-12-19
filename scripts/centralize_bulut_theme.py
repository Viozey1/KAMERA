#!/usr/bin/env python3
"""Finalize all generated Android appearance through the single BulutTheme source.

Feature generators may assemble screens before this finalizer, but raw visual
values must end up in BulutTheme.kt or res/values/bulut_theme.xml. Protected
camera transport, playback behavior and PlayerView sizing logic are preserved.
"""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PIPELINE = (
    "patch_modern_ui.py",
    "patch_approved_light_ui.py",
    "patch_design_system.py",
    "patch_reference_glass_everywhere.py",
    "consolidate_bulut_theme.py",
    "patch_separate_theme_layers.py",
    "patch_force_single_bulut_theme.py",
    "patch_camera_flow_theme.py",
    "patch_bulut_theme_extended_tokens.py",
)

def main() -> None:
    for name in PIPELINE:
        script = ROOT / name
        if not script.is_file():
            raise SystemExit(f"BulutTheme pipeline is incomplete: missing {script}")
        print(f"\n=== BulutTheme finalizer: {name} ===", flush=True)
        subprocess.run([sys.executable, str(script)], check=True, cwd=Path.cwd())

    # Last-resort normalization after EVERY appearance generator has run.
    # Some legacy generators append the literal two-character suffix \\n to
    # Kotlin const declarations. Repair the final canonical output here so no
    # later pipeline stage can reintroduce it before compilation.
    theme = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/BulutTheme.kt")
    if not theme.is_file():
        raise SystemExit(f"Canonical BulutTheme Kotlin file is missing: {theme}")
    import re
    source = theme.read_text(encoding="utf-8")
    repaired = []
    for line in source.splitlines(keepends=True):
        if re.match(r"^[ \\t]*const[ \\t]+val[ \\t]+", line):
            ending = "\\r\\n" if line.endswith("\\r\\n") else "\\n" if line.endswith("\\n") else ""
            body = line[:-len(ending)] if ending else line
            if body.endswith("\\\\n"):
                body = body[:-2]
            line = body + ending
        repaired.append(line)
    source = "".join(repaired)
    bad = [n for n, line in enumerate(source.splitlines(), 1)
           if re.match(r"^[ \\t]*const[ \\t]+val[ \\t]+", line)
           and line.rstrip("\\r\\n").endswith("\\\\n")]
    if bad:
        raise SystemExit("Final BulutTheme normalization failed; literal \\\\n remains on lines: " + ", ".join(map(str, bad)))
    theme.write_text(source, encoding="utf-8")
    print("Final BulutTheme Kotlin newline normalization passed.", flush=True)
    print("\\nBulutTheme finalization completed. Run audit_design_system.py and verify_reference_glass.py next.")

if __name__ == "__main__":
    main()
