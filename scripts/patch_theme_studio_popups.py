#!/usr/bin/env python3
"""Apply the shared Theme Studio popup/dialog treatment to generated Android UI only."""
from pathlib import Path
import re

JAVA = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
VISUAL = JAVA / "BulutVisualSystem.kt"
STUDIO = JAVA / "BulutThemeStudio.kt"
if not JAVA.exists() or not VISUAL.exists() or not STUDIO.exists():
    raise SystemExit("Popup theme pass: generated Theme Studio sources are missing")

studio = STUDIO.read_text(encoding="utf-8")
for marker in ("backgroundGradientStart", "backgroundGradientEnd", "surfaceAlpha",
               "fun dialogSurface(", "fun popupItem(", "fun styleDialog(",
               "fun refreshDialogs(", "fun stylePopupMenu("):
    if marker not in studio:
        raise SystemExit(f"Popup theme pass: shared component API missing: {marker}")

def matching_delimiter(text, opening, left="(", right=")"):
    depth = 0
    quote = None
    escaped = False
    i = opening
    while i < len(text):
        ch = text[i]
        if quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
        else:
            if ch in ('"', "'"):
                quote = ch
            elif ch == left:
                depth += 1
            elif ch == right:
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    raise SystemExit("Popup theme pass: unbalanced Kotlin expression")

def top_level_terminal(text, start, terminals):
    paren = brace = bracket = 0
    quote = None
    escaped = False
    i = start
    while i < len(text):
        if quote:
            ch = text[i]
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            i += 1
            continue
        ch = text[i]
        if ch in ('"', "'"):
            quote = ch
            i += 1
            continue
        if paren == 0 and brace == 0 and bracket == 0:
            for token in terminals:
                if text.startswith(token, i):
                    return i, token
        if ch == "(":
            paren += 1
        elif ch == ")":
            paren -= 1
        elif ch == "{":
            brace += 1
        elif ch == "}":
            brace -= 1
        elif ch == "[":
            bracket += 1
        elif ch == "]":
            bracket -= 1
        if min(paren, brace, bracket) < 0:
            return None, None
        i += 1
    return None, None

def first_argument(text, opening, closing):
    part = text[opening + 1:closing]
    paren = brace = bracket = 0
    quote = None
    escaped = False
    for i, ch in enumerate(part):
        if quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch == "(":
            paren += 1
        elif ch == ")":
            paren -= 1
        elif ch == "{":
            brace += 1
        elif ch == "}":
            brace -= 1
        elif ch == "[":
            bracket += 1
        elif ch == "]":
            bracket -= 1
        elif ch == "," and paren == brace == bracket == 0:
            return part[:i].strip()
    return part.strip()

def patch_alert_builders(source):
    # Work from the innermost/rightmost Builder outward so nested confirmation dialogs
    # inside a setItems callback are not skipped when the outer chain is transformed.
    positions = [m.start() for m in re.finditer(r"AlertDialog\.Builder\(", source)]
    for pos in reversed(positions):
        opening = source.find("(", pos)
        closing = matching_delimiter(source, opening)
        context = first_argument(source, opening, closing)
        terminal, token = top_level_terminal(source, closing + 1, (".show()", ".create()"))
        if terminal is None:
            continue
        if token == ".show()":
            replacement = (
                ".create().also { popup -> popup.show(); "
                f"BulutThemeComponents.styleDialog(popup, {context}) }}"
            )
            source = source[:terminal] + replacement + source[terminal + len(token):]
        elif source.startswith(".show()", terminal + len(token)):
            replacement = (
                ".create().also { popup -> popup.show(); "
                f"BulutThemeComponents.styleDialog(popup, {context}) }}"
            )
            source = source[:terminal] + replacement + source[terminal + len(token) + len(".show()"):]
    return source

def patch_created_dialog_variables(source):
    # Existing explicit OnShowListeners (notably XMEye's button validation/copy actions)
    # are preserved: styling is attached after the original show() call instead.
    assignments = list(re.finditer(
        r"\b(?:val|var)\s+(\w+)\s*=\s*(?:android\.app\.)?AlertDialog\.Builder\(([^\n]*)",
        source
    ))
    for match in reversed(assignments):
        name = match.group(1)
        context = match.group(2).split(",", 1)[0].strip().rstrip(")")
        tail = source[match.end():]
        create = re.search(r"\.create\(\)", tail)
        if not create:
            continue
        show = re.search(rf"(?m)^([^\n]*\b{re.escape(name)}\.show\(\)[^\n]*)", tail[create.end():])
        if not show:
            continue
        absolute = match.end() + create.end() + show.start() + show.group(1).find(f"{name}.show()") + len(f"{name}.show()")
        if source[absolute:absolute + 80].find("BulutThemeComponents.styleDialog") >= 0:
            continue
        source = source[:absolute] + f"; BulutThemeComponents.styleDialog({name}, {context})" + source[absolute:]
    return source

def patch_custom_dialogs(source):
    constructors = list(re.finditer(
        r"\b(?:val|var)\s+(\w+)\s*=\s*(?:android\.app\.)?(?:Dialog|ProgressDialog)\(([^)]*)\)",
        source
    ))
    for match in reversed(constructors):
        name = match.group(1)
        context = match.group(2).split(",", 1)[0].strip()
        pattern = re.compile(rf"\b{re.escape(name)}\.show\(\)(?!\s*;?\s*BulutThemeComponents\.styleDialog)")
        source = pattern.sub(
            lambda m: m.group(0) + f"; BulutThemeComponents.styleDialog({name}, {context})",
            source
        )
        background_reset = re.compile(
            rf"(\\b{re.escape(name)}\\.window\\?\\.setBackgroundDrawableResource\\([^\\n]*\\))(?!\\s*;?\\s*BulutThemeComponents\\.styleDialog)"
        )
        source = background_reset.sub(
            lambda m: m.group(1) + f"; BulutThemeComponents.styleDialog({name}, {context})",
            source
        )
    return source

def patch_popup_menus(source):
    positions = [m.start() for m in re.finditer(r"PopupMenu\(", source)]
    for pos in reversed(positions):
        opening = source.find("(", pos)
        closing = matching_delimiter(source, opening)
        context = first_argument(source, opening, closing)
        apply = re.search(r"\.apply\s*\{", source[closing + 1:])
        if not apply:
            continue
        brace = closing + 1 + apply.end() - 1
        end = matching_delimiter(source, brace, "{", "}")
        body = source[brace + 1:end]
        show, token = top_level_terminal(body, 0, ("show()",))
        if show is not None and "stylePopupMenu" not in body:
            absolute = brace + 1 + show + len(token)
            addition = f"; BulutThemeComponents.stylePopupMenu(this, {context})"
            source = source[:absolute] + addition + source[absolute:]
    return source

changed = []
for path in sorted(JAVA.glob("*.kt")):
    source = path.read_text(encoding="utf-8")
    if "BULUT_POPUP_THEME_V1" in source:
        continue
    original = source
    source = patch_alert_builders(source)
    source = patch_created_dialog_variables(source)
    source = patch_custom_dialogs(source)
    source = patch_popup_menus(source)
    if source != original:
        source += "\n// BULUT_POPUP_THEME_V1\n"
        path.write_text(source, encoding="utf-8")
        changed.append(path.name)

# Keep active Dialog windows in sync with profile changes and Activity global-layout refreshes.
visual = VISUAL.read_text(encoding="utf-8")
marker = "BULUT_POPUP_WINDOWS_THEME_V1"
if marker not in visual:
    needle = "        styleTree(activity, decor, theme)\n"
    if needle not in visual:
        raise SystemExit("Popup theme pass: Activity styleTree integration anchor missing")
    visual = visual.replace(needle, needle + "        BulutThemeComponents.refreshDialogs(activity)\n", 1)
    visual = visual.replace(
        "                styleTree(activity, decor, currentTheme)\n",
        "                styleTree(activity, decor, currentTheme)\n                BulutThemeComponents.refreshDialogs(activity)\n",
        1
    )
    visual += "\n// " + marker + "\n"
    VISUAL.write_text(visual, encoding="utf-8")

print("Shared popup theme applied to: " + (", ".join(changed) if changed else "no additional legacy popup sources"))
print("Dialog callbacks, item order, action lambdas, back/outside dismissal, and camera/video surface code were not rewritten.")
