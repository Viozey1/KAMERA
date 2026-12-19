#!/usr/bin/env python3
"""Collapse all generated visual helpers into the single BulutTheme Kotlin object."""
from pathlib import Path
import re

ROOT = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
THEME = ROOT / "BulutTheme.kt"
HELPERS = ("BulutVisualSystem.kt", "BulutReferenceGlass.kt")


def object_span(source: str, name: str):
    match = re.search(r"(?m)^object\s+" + re.escape(name) + r"\s*\{", source)
    if not match:
        return None
    opening = source.find("{", match.start())
    depth = 0
    quote = None
    escaped = False
    line_comment = False
    block_comment = False
    i = opening
    while i < len(source):
        ch = source[i]
        nxt = source[i + 1] if i + 1 < len(source) else ""
        if line_comment:
            if ch == "\n":
                line_comment = False
        elif block_comment:
            if ch == "*" and nxt == "/":
                block_comment = False
                i += 1
        elif quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
        elif ch == "/" and nxt == "/":
            line_comment = True
            i += 1
        elif ch == "/" and nxt == "*":
            block_comment = True
            i += 1
        elif ch in ('"', "'"):
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return match.start(), i + 1, source[opening + 1:i]
        i += 1
    raise SystemExit(f"Unbalanced Kotlin object: {name}")


def imports_and_package(source: str):
    imports = sorted(set(re.findall(r"(?m)^import\s+[^\n]+", source)))
    return imports


def main():
    if not THEME.exists():
        raise SystemExit("BulutTheme.kt was not generated")
    source = THEME.read_text(encoding="utf-8")
    package = re.search(r"(?m)^package\s+[^\n]+", source)
    if not package:
        raise SystemExit("BulutTheme.kt package declaration missing")
    package_line = package.group(0)
    imports = set(imports_and_package(source))
    body_sources = []

    # First collapse helper files emitted by the earlier UI-generation steps.
    for filename in HELPERS:
        path = ROOT / filename
        if not path.exists():
            continue
        helper = path.read_text(encoding="utf-8")
        imports.update(imports_and_package(helper))
        name = filename[:-3]
        span = object_span(helper, name)
        if not span:
            raise SystemExit(f"{filename} does not contain object {name}")
        body_sources.append(span[2].strip())
        path.unlink()

    # Then collapse any helper objects previously appended into BulutTheme.kt.
    while True:
        found = None
        for name in ("BulutVisualSystem", "BulutReferenceGlass"):
            span = object_span(source, name)
            if span:
                found = (name, span)
                break
        if not found:
            break
        name, (start, end, body) = found
        body_sources.append(body.strip())
        source = source[:start] + source[end:]

    # Locate the canonical object after helper wrappers have been removed.
    theme_span = object_span(source, "BulutTheme")
    if not theme_span:
        raise SystemExit("Canonical object BulutTheme missing")
    start, end, theme_body = theme_span
    merged_body = theme_body.rstrip()
    # The popup item drawable is the single menu-row renderer; give it the canonical component name.
    body_sources = [re.sub(r"\bitemDrawable\b", "styleMenuItem", body) for body in body_sources]
    for body in body_sources:
        if body:
            merged_body += "\n\n    // Consolidated shared visual helper\n" + body
    source = source[:start] + "object BulutTheme {" + merged_body + "\n}" + source[end:]

    # Enforce the single approved 25dp corner radius; legacy 12dp token references are invalid.
    source = re.sub(r"\\bRADIUS_12_DP\\b", "RADIUS_25_DP", source)

    # All call sites must use the canonical object, never legacy helper names.
    source = re.sub(r"\bBulutVisualSystem\.", "BulutTheme.", source)
    source = re.sub(r"\bBulutReferenceGlass\.", "BulutTheme.", source)

    # Apply call-site replacements across the generated Kotlin tree as well.
    for path in ROOT.rglob("*.kt"):
        if path == THEME:
            continue
        text = path.read_text(encoding="utf-8")
        updated = re.sub(r"\bBulutVisualSystem\.", "BulutTheme.", text)
        updated = re.sub(r"\bBulutReferenceGlass\.", "BulutTheme.", updated)
        if updated != text:
            path.write_text(updated, encoding="utf-8")

    # Keep one package line, one import set, and one canonical object.
    declarations = source
    declarations = re.sub(r"(?m)^package\s+[^\n]+\n?", "", declarations, count=1)
    declarations = re.sub(r"(?m)^import\s+[^\n]+\n?", "", declarations)
    result = package_line + "\n" + "\n".join(sorted(imports)) + "\n\n" + declarations.lstrip()
    THEME.write_text(result.rstrip() + "\n", encoding="utf-8")

    final = THEME.read_text(encoding="utf-8")
    objects = re.findall(r"(?m)^object\s+(\w+)\s*\{", final)
    if objects != ["BulutTheme"]:
        raise SystemExit("Theme consolidation failed; top-level objects found: " + ", ".join(objects))
    if any((ROOT / name).exists() for name in HELPERS):
        raise SystemExit("Legacy helper file remains after consolidation")
    print("Single theme source verified: one object BulutTheme; all visual helper calls redirected.")


if __name__ == "__main__":
    main()
