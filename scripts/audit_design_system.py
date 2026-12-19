#!/usr/bin/env python3
"""Inventory Android UI literals and repeated components without modifying app sources."""
from pathlib import Path
import re
import json
import os
import sys

ROOT = Path("source/bulutkamera-work/app/src/main")
if not ROOT.exists():
    raise SystemExit(f"Android source root not found: {ROOT}")

patterns = {
    "hex_colors": re.compile(r"#[0-9A-Fa-f]{3,8}\b"),
    "Color.rgb/argb/parseColor": re.compile(r"Color\.(?:rgb|argb|parseColor)\s*\([^\n)]*"),
    "platform_color_constants": re.compile(r"(?:android\.graphics\.)?Color\.(?:WHITE|BLACK|TRANSPARENT)\b"),
    "integer_color_literals": re.compile(r"(?:setColor|setTextColor|setBackgroundColor)\s*\(\s*-?\d+\s*\)"),
    "hex_integer_colors": re.compile(r"(?:setColor|setTextColor|setBackgroundColor|backgroundTintList|paint\.color|\.color)\s*(?:=|\()\s*(?:ColorStateList\.valueOf\()?\s*0x[0-9A-Fa-f]{6,8}\b"),
    "stroke_hex_colors": re.compile(r"setStroke\s*\([^,]+,\s*0x[0-9A-Fa-f]{6,8}\b"),
    "integer_text_colors": re.compile(r"setTextColor\s*\(\s*-1\s*\)"),
    "paint_text_size": re.compile(r"(?:paint\.)?textSize\s*=\s*\d+(?:\.\d+)?f?\b"),
    "text_size_calls": re.compile(r"setTextSize\s*\([^)]*\b\d+(?:\.\d+)?f?\b"),
    "dp_dimensions": re.compile(r"(?<![\w.])\d+(?:\.\d+)?\s*dp\b|\bdp\(\s*\d+(?:\.\d+)?\s*\)|\bdp\(\s*[A-Za-z_]\w*\s*,\s*\d+(?:\.\d+)?f?\s*\)|\bpx\(\s*\d+(?:\.\d+)?f?\s*\)|\b\d+(?:\.\d+)?f?\s*\*\s*(?:density|resources\.displayMetrics\.density)"),
    "sp_dimensions": re.compile(r"(?<![\w.])\d+(?:\.\d+)?\s*sp\b"),
    "corner_radius": re.compile(r"""cornerRadius\s*=\s*(?:dp\(\s*(?:[A-Za-z_]\w*\s*,\s*)?\d+(?:\.\d+)?f?\s*\)|\d+(?:\.\d+)?f?)|radius\s*=\s*["']\d+(?:\.\d+)?dp["']"""),
    "text_size": re.compile(r"textSize\s*=\s*\d+(?:\.\d+)?f?|setTextSize\([^)]*\b\d+(?:\.\d+)?f?\b"),
    "typeface_font": re.compile(r"(?:fontFamily|Typeface\.(?:create|DEFAULT))[^\n]*"),
    "raw_pixel_dimensions": re.compile(r"(?:setPadding|setMargins)\([^)]*(?:\(|,)\s*[1-9]\d*(?=\s*(?:,|\)))|(?:LinearLayout|FrameLayout)\.LayoutParams\(\s*0\s*,\s*[1-9]\d*(?=\s*(?:,|\)))"),
}
# Extended appearance families, reported independently by visual subsystem.
extended_patterns = {
    "opacity_alpha": re.compile(r"(?:\.alpha|\balpha|opacity)\s*=\s*(?:0?\.\d+|1(?:\.0+)?|\d{1,3}%)|setAlpha\s*\(\s*\d+"),
    "gradient_definition": re.compile(r"(?:startColor|centerColor|endColor|gradientRadius|centerX|centerY)\s*=|(?:LinearGradient|RadialGradient|SweepGradient)\s*\(|GradientDrawable\s*\("),
    "border_stroke": re.compile(r"(?:strokeWidth|borderWidth|strokeColor)\s*=|setStroke\s*\("),
    "elevation_shadow": re.compile(r"(?:elevation|translationZ|shadowRadius|shadowDx|shadowDy)\s*=|setElevation\s*\("),
    "interaction_states": re.compile(r"(?:RippleDrawable|StateListDrawable|AnimatedStateListDrawable)\s*\(|state_(?:pressed|selected|enabled|focused|checked)"),
    "animation_motion": re.compile(r"(?:duration|startOffset|repeatCount|interpolator)\s*=|(?:ObjectAnimator|ValueAnimator|AnimatorSet|TransitionManager)\s*\(|withDuration\s*\("),
    "system_bars": re.compile(r"(?:statusBarColor|navigationBarColor|windowLightStatusBar|windowLightNavigationBar|SYSTEM_UI_FLAG_(?:LIGHT_STATUS_BAR|LIGHT_NAVIGATION_BAR))"),
    "icon_presentation": re.compile(r"(?:iconSize|drawablePadding|compoundDrawablePadding|imageTintList|imageTintMode)\s*=|setImageTintList\s*\("),
    "image_scaling": re.compile(r"(?:scaleType|adjustViewBounds|cropToPadding)\s*=|setScaleType\s*\("),
    "text_metrics": re.compile(r"(?:lineSpacingExtra|lineSpacingMultiplier|letterSpacing|includeFontPadding|fontWeight|fontFamily)\s*=|setLineSpacing\s*\("),
    "view_transform": re.compile(r"(?:rotationX|rotationY|rotation|scaleX|scaleY|translationX|translationY|translationZ)\s*=|(?:setRotation|setScaleX|setScaleY|setTranslationX|setTranslationY)\s*\("),
    "tint_and_filter": re.compile(r"(?:backgroundTintList|foregroundTintList|imageTintList|colorFilter)\s*=|(?:setTint|setColorFilter)\s*\("),
}
component_terms = {
    "button": re.compile(r"\b(?:Button|MaterialButton|AppCompatButton)\b"),
    "card": re.compile(r"\b(?:CardView|MaterialCardView)\b"),
    "list_item": re.compile(r"\b(?:RecyclerView|ListView|ListItem)\b"),
    "toolbar": re.compile(r"\b(?:Toolbar|MaterialToolbar)\b"),
    "bottom_navigation": re.compile(r"\b(?:BottomNavigationView|NavigationBarView)\b"),
    "chip": re.compile(r"\b(?:Chip|ChipGroup)\b"),
    "text_input": re.compile(r"\b(?:TextInputLayout|TextInputEditText|EditText)\b"),
    "dialog": re.compile(r"\b(?:AlertDialog|Dialog|BottomSheetDialog)\b"),
}
records = []
counts = {k: 0 for k in patterns}
extended_counts = {k: 0 for k in extended_patterns}
components = {k: [] for k in component_terms}
files = sorted(p for p in ROOT.rglob("*") if p.is_file() and p.suffix.lower() in {".xml", ".kt", ".java"} and p != ROOT / "java/com/bulut/kamera/BulutTheme.kt")
for path in files:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError):
        continue
    rel = path.relative_to(ROOT).as_posix()
    if rel in {"res/values/bulut_theme.xml"}:
        continue
    for number, line in enumerate(lines, 1):
        for kind, pattern in patterns.items():
            for match in pattern.finditer(line):
                counts[kind] += 1
                records.append({"file": rel, "line": number, "kind": kind, "value": match.group(0).strip()[:180]})
        for kind, pattern in extended_patterns.items():
            for match in pattern.finditer(line):
                extended_counts[kind] += 1
                records.append({"file": rel, "line": number, "kind": kind, "value": match.group(0).strip()[:180]})
        for kind, pattern in component_terms.items():
            if pattern.search(line):
                components[kind].append(f"{rel}:{number}: {line.strip()[:180]}")

out = Path(os.environ.get("AUDIT_OUTPUT_DIR", "inspect/design-system-audit"))
out.mkdir(parents=True, exist_ok=True)
(out / "inventory.json").write_text(json.dumps({"files_scanned": len(files), "counts": counts, "extended_counts": extended_counts, "literals": records, "components": components}, ensure_ascii=False, indent=2), encoding="utf-8")
md = ["# Android UI design-system audit", "", f"- Scanned source files: **{len(files)}**", "- This is a read-only inventory; no Android source file is modified.", "", "## Literal inventory"]
for kind, count in {**counts, **extended_counts}.items():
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
total_literals = sum(counts.values()) + sum(extended_counts.values())
print(f"Design-system audit complete: {len(files)} source files; {total_literals} appearance matches across {len(counts) + len(extended_counts)} categories.")
print("Reports: inspect/design-system-audit/inventory.md and inventory.json")
if "--strict" in sys.argv and total_literals:
    print("STRICT THEME AUDIT FAILED: appearance literals exist outside the canonical BulutTheme owner.")
    for record in records:
        print(f" - {record['file']}:{record['line']}: {record['kind']}: {record['value']}")
    raise SystemExit(1)
if "--strict" in sys.argv:
    print("STRICT THEME AUDIT PASSED: no raw appearance literals outside BulutTheme resources.")
