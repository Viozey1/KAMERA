#!/usr/bin/env python3
"""CI gate for the reference blue-glass look + theme file freeze.

Usage:
  python3 scripts/verify_reference_glass.py              # generated-source gate + freeze check
  python3 scripts/verify_reference_glass.py --freeze     # freeze check only (works without generated sources)
  python3 scripts/verify_reference_glass.py --update-lock  # deliberate human action: re-record theme file hashes

Gate (runs on the generated Android sources after every patch):
  * reference resources, BulutDialog, alertDialogTheme, popup menu and snackbar styles are wired
  * BulutReferenceGlass.kt exists and the IP/P2P add sheets use it
  * NEW raw Dialog(...), PopupWindow(...), BottomSheetDialog(...), MaterialAlertDialogBuilder(...),
    Date/TimePickerDialog(...) or an AlertDialog.Builder with a style other than R.style.BulutDialog
    fail the build. Build new popups with BulutReferenceGlass.newSheet(...) instead. A file that
    must keep a deliberate exception carries the comment BULUT_REFERENCE_GLASS_OK.

Freeze: the theme scripts are recorded in scripts/theme_freeze.lock.json. Any later change fails
the build until a person runs --update-lock and commits the new lock.
"""
from pathlib import Path
import hashlib
import json
import re
import sys

SCRIPTS = Path("scripts")
LOCK = SCRIPTS / "theme_freeze.lock.json"
ROOT = Path("source/bulutkamera-work/app/src/main")
KT = ROOT / "java/com/bulut/kamera"
RES = ROOT / "res"
OK_MARK = "BULUT_REFERENCE_GLASS_OK"

# Baseline of raw constructs that exist today (reference popup + IP and P2P add sheets).
RAW_DIALOG_BASELINE = {"MainActivity.kt": 3}
FORBIDDEN = {
    "PopupWindow": r"(?<![A-Za-z])PopupWindow\(",
    "BottomSheetDialog": r"BottomSheetDialog\(",
    "MaterialAlertDialogBuilder": r"MaterialAlertDialogBuilder\(",
    "DatePickerDialog": r"(?<![A-Za-z])DatePickerDialog\(",
    "TimePickerDialog": r"(?<![A-Za-z])TimePickerDialog\(",
}
RAW_DIALOG = re.compile(r"(?<![A-Za-z])Dialog\(")
BUILDER = re.compile(r"AlertDialog\.Builder\(([^()]*(?:\([^()]*\))?[^()]*)\)")


def frozen_files():
    patterns = ["patch_design_system.py", "patch_approved_light_ui.py",
                "audit_design_system.py", "patch_reference_glass_everywhere.py",
                "verify_reference_glass.py"]
    found = set()
    for pattern in patterns:
        found.update(p for p in SCRIPTS.glob(pattern) if p.is_file())
    return sorted(found)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze_check() -> list:
    errors = []
    if not LOCK.exists():
        return ["scripts/theme_freeze.lock.json is missing; run: python3 scripts/verify_reference_glass.py --update-lock"]
    recorded = json.loads(LOCK.read_text(encoding="utf-8")).get("files", {})
    current = {str(p): digest(p) for p in frozen_files()}
    for name, h in current.items():
        if name not in recorded:
            errors.append(f"new theme file not in freeze lock: {name}")
        elif recorded[name] != h:
            errors.append(f"theme file changed after freeze: {name}")
    for name in recorded:
        if name not in current:
            errors.append(f"frozen theme file removed: {name}")
    return errors


def gate_check() -> list:
    errors = []
    must_exist = [
        RES / "values/bulut_reference_glass.xml", RES / "drawable/bulut_ref_panel_bg.xml",
        RES / "drawable/bulut_ref_dialog_bg.xml", RES / "drawable/bulut_ref_item_bg.xml",
        RES / "drawable/bulut_ref_popup_bg.xml", RES / "drawable/bulut_ref_snackbar_bg.xml",
        KT / "BulutTheme.kt",
    ]
    for path in must_exist:
        if not path.exists():
            errors.append(f"missing reference file: {path}")
    if errors:
        return errors

    wiring = {
        RES / "values/bulut_dialog.xml": ["@drawable/bulut_ref_dialog_bg", "@drawable/bulut_ref_item_bg"],
        RES / "values/themes.xml": ['name="android:alertDialogTheme">@style/BulutDialog'],
        RES / "values/styles.xml": ["@drawable/bulut_ref_popup_bg", "@drawable/bulut_ref_snackbar_bg"],
    }
    for path, needles in wiring.items():
        text = path.read_text(encoding="utf-8")
        for needle in needles:
            if needle not in text:
                errors.append(f"{path.name}: reference wiring missing: {needle}")

    for kt in sorted(KT.rglob("*.kt")):
        text = kt.read_text(encoding="utf-8")
        if OK_MARK in text or kt.name == "BulutReferenceGlass.kt":
            continue  # the helper itself is the one place allowed to create the Dialog
        rel = kt.name
        raw = len(RAW_DIALOG.findall(text))
        allowed = RAW_DIALOG_BASELINE.get(rel, 0)
        if raw > allowed:
            errors.append(f"{rel}: {raw - allowed} new raw Dialog(...); use BulutReferenceGlass.newSheet(...)")
        for label, pattern in FORBIDDEN.items():
            if re.search(pattern, text):
                errors.append(f"{rel}: {label} is not allowed; use BulutReferenceGlass or add {OK_MARK}")
        for match in BUILDER.finditer(text):
            args = match.group(1)
            if "," in args and "R.style.BulutDialog" not in args:
                errors.append(f"{rel}: AlertDialog.Builder with a style other than R.style.BulutDialog")

    main = (KT / "MainActivity.kt").read_text(encoding="utf-8")
    if "BulutReferenceGlass.panelDrawable(" not in main:
        errors.append("MainActivity: IP/P2P add sheets do not use BulutReferenceGlass.panelDrawable")
    if re.search(r"intArrayOf\(BulutTheme\.COLOR_ON_SURFACE_VARIANT,\s*BulutTheme\.COLOR_ON_SURFACE_VARIANT", main):
        errors.append("MainActivity: a light solid popup panel is still present")
    return errors


def main(argv) -> int:
    if "--update-lock" in argv:
        files = {str(p): digest(p) for p in frozen_files()}
        LOCK.write_text(json.dumps({"note": "Theme files are frozen. Re-record only on purpose.",
                                    "files": files}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Recorded {len(files)} frozen theme files in {LOCK}")
        return 0
    errors = freeze_check()
    if "--freeze" not in argv:
        if not ROOT.exists():
            errors.append("generated Android sources not found; run the patch pipeline first or use --freeze")
        else:
            errors += gate_check()
    if errors:
        print("Reference glass verification FAILED:")
        for e in errors:
            print(" - " + e)
        return 1
    for legacy in ("BulutVisualSystem.kt", "BulutReferenceGlass.kt"):
        if (KT / legacy).exists():
            errors.append(f"duplicate theme source remains: {legacy}")
    if (KT / "BulutDesignTokens.kt").exists():
        errors.append("legacy BulutDesignTokens.kt must not exist; use BulutTheme.kt")
        print("Reference glass verification FAILED: " + "; ".join(errors))
        return 1
    print("Reference glass verification passed: single BulutTheme.kt source and reference popups.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
