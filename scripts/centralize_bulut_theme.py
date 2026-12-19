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
    print("\nBulutTheme finalization completed. Run audit_design_system.py and verify_reference_glass.py next.")

if __name__ == "__main__":
    main()
