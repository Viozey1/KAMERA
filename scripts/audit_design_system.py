#!/usr/bin/env python3
"""Inventory Android UI literals and repeated components without modifying app sources."""
from pathlib import Path
import re
import json
import os

ROOT = Path("source/bulutkamera-work/app/src/main")
if not ROOT.exists():
    raise SystemExit(f"Android source root not found: {ROOT}")

patterns = {
    "hex_colors": re.compile(r"#[0-9A-Fa-f]{3,8}\b"),
    "Color.rgb/argb/parseColor": re.compile(r"Color\.(?:rgb|argb|parseColor)\s*\([^\n)]*"),
    "dp_dimensions": re.compile(r"(?<![\w.])\d+(?:\.\d+)?\s*dp\b|\bdp\(\s*\d+(?:\.\d+)?\s*\)|\bdp\(\s*[A-Za-z_]\w*\s*,\s*\d+(?:\.\d+)?f?\s*\)|\bpx\(\s*\d+(?:\.\d+)?f?\s*\)|\b\d+(?:\.\d+)?f?\s*\*\s*(?:density|resources\.displayMetrics\.density)"),
    "sp_dimensions": re.compile(r"(?<![\w.])\d+(?:\.\d+)?\s*sp\b"),
    "corner_radius": re.compile(r"""cornerRadius\s*=\s*(?:dp\(\s*(?:[A-Za-z_]\w*\s*,\s*)?\d+(?:\.\d+)?f?\s*\)|\d+(?:\.\d+)?f?)|radius\s*=\s*["']\d+(?:\.\d+)?dp["']"""),
    "text_size": re.compile(r"textSize\s*=\s*\d+(?:\.\d+)?f?|setTextSize\([^)]*\b\d+(?:\.\d+)?f?\b"),
    "typeface_font": re.compile(r"(?:fontFamily|Typeface\.(?:create|DEFAULT))[^\n]*"),
    "raw_pixel_dimensions": re.compile(r"(?:setPadding|setMargins)\([^)]*(?:\(|,)\s*[1-9]\d*(?=\s*(?:,|\)))|(?:LinearLayout|FrameLayout)\.LayoutParams\(\s*0\s*,\s*[1-9]\d*(?=\s*(?:,|\)))"),
}
component_terms = {
    "button": re.compile(r"\b(?:Button|MaterialButton|AppCompatButton)\b"),
    "card": re.compile(r"\b(?:CardView|MaterialCardView)\b"),
    "list_item": re.compile(r"\b(?:RecyclerView|ListView|ListItem)\b"),
    "toolbar": re.compile(r"\b(?:Toolbar|MaterialToolbar)\b"),
    "bottom_navigation": re.compile(r"\b(?:BottomNavigationView|NavigationBarView)\b"),
    "chip": re.compile(r"\b(?:Chip|ChipGroup)\b"),
    "text_input": re.compile(r"\b(?:TextInputLayout|TextInputEditText|EditText)\b"),
    "dialog": re.compile(r"\b(?:AlertDialog|Dialog|BottomSheetDialog|ProgressDialog)\b"),
    "popup_menu": re.compile(r"\bPopupMenu\b"),
    "popup_window": re.compile(r"\bPopupWindow\b"),
    "central_popup_factory": re.compile(r"BulutThemeComponents\.(?:dialog|popupItem|menuItem|styleDialog|stylePopupMenu)\s*\("),
}
records = []
counts = {k: 0 for k in patterns}
components = {k: [] for k in component_terms}
files = sorted(p for p in ROOT.rglob("*") if p.is_file() and p.suffix.lower() in {".xml", ".kt", ".java"})
for path in files:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError):
        continue
    rel = path.relative_to(ROOT).as_posix()
    if rel in {"res/values/colors.xml", "res/values/dimens.xml", "res/values/styles.xml", "res/values/themes.xml"}:
        continue
    for number, line in enumerate(lines, 1):
        for kind, pattern in patterns.items():
            for match in pattern.finditer(line):
                counts[kind] += 1
                records.append({"file": rel, "line": number, "kind": kind, "value": match.group(0).strip()[:180]})
        for kind, pattern in component_terms.items():
            if pattern.search(line):
                components[kind].append(f"{rel}:{number}: {line.strip()[:180]}")

# Popup coverage is a build contract: every generated dialog/menu must enter the shared factories.
popup_coverage = {"dialog_sites": [], "popup_menu_sites": [], "uncovered": []}
for path in files:
    if path.suffix.lower() not in {".kt", ".java"}:
        continue
    try:
        source = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        continue
    rel = path.relative_to(ROOT).as_posix()
    if path.name == "BulutThemeStudio.kt":
        continue  # This file implements the central factory; it is not a legacy popup caller.
    has_dialog = bool(re.search(r"\bAlertDialog\.Builder\s*\(|(?<![A-Za-z])(?:Dialog|ProgressDialog)\s*\(", source))
    has_popup_menu = bool(re.search(r"\bPopupMenu\s*\(", source))
    if has_dialog:
        popup_coverage["dialog_sites"].append(rel)
        if "BulutThemeComponents.styleDialog" not in source and "BulutThemeComponents.dialog(" not in source:
            popup_coverage["uncovered"].append({"file": rel, "kind": "dialog"})
    if has_popup_menu:
        popup_coverage["popup_menu_sites"].append(rel)
        if "BulutThemeComponents.stylePopupMenu" not in source:
            popup_coverage["uncovered"].append({"file": rel, "kind": "PopupMenu"})
audit_output = os.environ.get("AUDIT_OUTPUT_DIR", "inspect/design-system-audit")
is_baseline_audit = audit_output.rstrip("/").endswith("baseline")
if popup_coverage["uncovered"] and not is_baseline_audit:
    raise SystemExit("Unstyled popup/dialog production points remain: " + json.dumps(popup_coverage["uncovered"], ensure_ascii=False))

out = Path(audit_output)
out.mkdir(parents=True, exist_ok=True)
(out / "inventory.json").write_text(json.dumps({"files_scanned": len(files), "counts": counts, "literals": records, "components": components, "popup_coverage": popup_coverage}, ensure_ascii=False, indent=2), encoding="utf-8")
md = ["# Android UI design-system audit", "", f"- Scanned source files: **{len(files)}**", "- This is a read-only inventory; no Android source file is modified.", "", "## Literal inventory"]
md += ["", "## Shared popup coverage", f"- Dialog source files: **{len(popup_coverage['dialog_sites'])}**", f"- PopupMenu source files: **{len(popup_coverage['popup_menu_sites'])}**", f"- Uncovered popup sources: **{len(popup_coverage['uncovered'])}**"]
md += [f"- Dialog: `{x}`" for x in popup_coverage["dialog_sites"]]
md += [f"- PopupMenu: `{x}`" for x in popup_coverage["popup_menu_sites"]]
for kind, count in counts.items():
    md += [f"### {kind} ({count})"]
    matches = [r for r in records if r["kind"] == kind]
    md += [f"- `{r['file']}:{r['line']}` — `{r['value']}`" for r in matches[:500]]
    if len(matches) > 500:
        md.append(f"- ... {len(matches)-500} additional matches; see inventory.json")
md += ["", "## Reusable component occurrences"]
for kind, occurrences in components.items():
    md += [f"### {kind} ({len(occurrences)})"]
    md += [f"- {x}" for x in occurrences[:300]]
    if len(occurrences) > 300:
        md.append(f"- ... {len(occurrences)-300} additional matches; see inventory.json")
(out / "inventory.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print(f"Design-system audit complete: {len(files)} source files; {sum(counts.values())} literal matches.")
print("Reports: inspect/design-system-audit/inventory.md and inventory.json")
