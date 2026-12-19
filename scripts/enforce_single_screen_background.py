#!/usr/bin/env python3
"""Enforce the one approved blue-glass background on every full-screen surface.

This final pass runs after every UI generator. It changes only Activity content roots
and the full-screen camera-detail overlay; cards, buttons, inputs and video surfaces
are not traversed or restyled.
"""
from pathlib import Path
import re

ROOT = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
MARK = "BULUT_SINGLE_SCREEN_BACKGROUND_V1"

if not ROOT.is_dir():
    raise SystemExit("Single screen background: generated Kotlin source tree is missing")

updated_files = []
root_count = 0
layout_count = 0
overlay_count = 0

for path in sorted(ROOT.rglob("*Activity.kt")):
    source = path.read_text(encoding="utf-8")
    original = source

    # A view passed directly to setContentView is the Activity's screen root.
    # Apply the approved gradient to that root only; never recurse into children.
    def wrap_view(match):
        global root_count
        view = match.group(1)
        if view.startswith("BulutTheme.withScreenBackground("):
            return match.group(0)
        root_count += 1
        return "setContentView(BulutTheme.withScreenBackground(this, " + view + "))"

    source = re.sub(
        r"setContentView\(\s*((?:[A-Za-z_][A-Za-z0-9_]*)(?:\s*\.\s*[A-Za-z_][A-Za-z0-9_]*)*)\s*\)",
        wrap_view,
        source,
    )

    # XML-layout overloads are inflated first so the actual root View receives
    # the same theme. Descendant cards/buttons keep their existing styling.
    def wrap_layout(match):
        global layout_count
        layout = match.group(1)
        layout_count += 1
        return (
            "run { val bulutScreenRoot = layoutInflater.inflate(" + layout
            + ", null); setContentView(BulutTheme.withScreenBackground(this, bulutScreenRoot)) }"
        )

    source = re.sub(r"setContentView\(\s*(R\.layout\.[A-Za-z_][A-Za-z0-9_]*)\s*\)", wrap_layout, source)

    # The camera-detail overlay is a full-screen screen surface, not a card.
    # Normalize every state transition (including fullscreen) to the same root.
    source = re.sub(
        r"detailOverlay\.setBackground\(\s*GradientDrawable\([^\n]*\)\s*\)",
        "BulutTheme.withScreenBackground(this, detailOverlay)",
        source,
    )
    source = re.sub(
        r"detailOverlay\.setBackgroundColor\([^\n]*\)",
        "BulutTheme.withScreenBackground(this, detailOverlay)",
        source,
    )
    if "detailOverlay.addView(body" in source and "BulutTheme.withScreenBackground(this, detailOverlay)" not in source:
        source = source.replace(
            "        detailOverlay.addView(body",
            "        BulutTheme.withScreenBackground(this, detailOverlay)\n        detailOverlay.addView(body",
            1,
        )
    overlay_count += source.count("BulutTheme.withScreenBackground(this, detailOverlay)")

    if source != original:
        if MARK not in source:
            source += "\n// " + MARK + "\n"
        path.write_text(source, encoding="utf-8")
        updated_files.append(str(path.relative_to(ROOT)))

print("Single screen background enforced through BulutTheme.")
print(f"Activity roots normalised: {root_count}; XML layout roots: {layout_count}; detail overlay routes: {overlay_count}.")
print("Cards, buttons, inputs and video surfaces were not traversed or restyled.")
print(f"Updated Activity files: {len(updated_files)}")
