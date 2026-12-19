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
        if view.startswith("BulutTheme.applyTo("):
            return match.group(0)
        if view.startswith("BulutTheme.withScreenBackground("):
            root_count += 1
            return "setContentView(BulutTheme.applyTo(this, " + view + "))"
        root_count += 1
        return "setContentView(BulutTheme.applyTo(this, BulutTheme.withScreenBackground(this, " + view + ")))"

    source = re.sub(
        r"setContentView\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)",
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
            "setContentView(BulutTheme.applyTo(this, BulutTheme.withScreenBackground(this, layoutInflater.inflate("
            + layout + ", null))))"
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


# The floating + camera-add sheet is a dialog, not an Activity root.
# Its outer panel must use the same canonical BulutTheme glass panel as other
# approved dialogs; preserve all menu rows, actions, dimensions and placement.
main_activity = ROOT / "MainActivity.kt"
if main_activity.is_file():
    source = main_activity.read_text(encoding="utf-8")
    start = source.find("private fun showBulutAddMenu(")
    if start >= 0:
        end = source.find("\n    private fun ", start + 1)
        if end < 0:
            end = len(source)
        segment = source[start:end]
        panel_start = segment.find("        val panel = LinearLayout(this).apply {")
        panel_end = segment.find("\n        panel.addView(TextView(this)", panel_start)
        if panel_start < 0 or panel_end < 0:
            raise SystemExit("BulutTheme add-menu enforcement: panel block anchor missing")
        replacement = """        val panel = LinearLayout(this).apply {
            orientation = 1
            setPadding(pad, pad, pad, pad)
        }
        BulutTheme.stylePanel(this, panel)"""
        if "BulutTheme.stylePanel(this, panel)" not in segment:
            segment = segment[:panel_start] + replacement + segment[panel_end:]
            source = source[:start] + segment + source[end:]
            main_activity.write_text(source, encoding="utf-8")
            print("Floating + camera-add menu panel routed through BulutTheme.")
        else:
            print("Floating + camera-add menu already uses BulutTheme.")
        # The current add-menu generator emits a real Button styled by BulutTheme.
        # Keep a compatibility path for the former LinearLayout menu item, but do not
        # allow a local background producer to survive either path.
        if "val item = Button(this).apply {" in segment:
            button_start = segment.find("            val item = Button(this).apply {")
            button_end = segment.find("\n            }", button_start)
            button_block = segment[button_start:button_end] if button_start >= 0 and button_end > button_start else ""
            if "BulutTheme.styleButton(this)" not in button_block:
                raise SystemExit("BulutTheme add-menu enforcement: Button does not use the canonical styleButton renderer")
            if re.search(r"background\s*=|setBackground(?:Color)?\s*\(|GradientDrawable|elevation\s*=", button_block):
                raise SystemExit("BulutTheme add-menu enforcement: Button contains an independent appearance producer")
        else:
            item_start = segment.find("            val item = LinearLayout(this).apply {")
            item_end = segment.find("\n            item.addView(TextView(this)", item_start)
            if item_start >= 0 and item_end >= 0:
                item_block = segment[item_start:item_end]
                item_block, removed = re.subn(
                    r"\n\s*background\s*=\s*GradientDrawable\(\)\.apply\s*\{.*?\n\s*\}",
                    "",
                    item_block,
                    count=1,
                    flags=re.S,
                )
                if removed:
                    item_block = item_block.rstrip() + "\n            BulutTheme.styleMenuItem(item)"
                    segment = segment[:item_start] + item_block + segment[item_end:]
                elif "BulutTheme.styleMenuItem(item)" not in item_block:
                    raise SystemExit("BulutTheme add-menu enforcement: legacy menu item style block not recognised")
            elif "BulutTheme.styleMenuItem(item)" not in segment:
                raise SystemExit("BulutTheme add-menu enforcement: menu item renderer anchor missing")
        source = source[:start] + segment + source[end:]
        main_activity.write_text(source, encoding="utf-8")

    # Remove the orphaned tail of the retired add-camera chooser. The menu
    # generator replaces that chooser, but a stale suffix could survive and
    # break Kotlin parsing. The active IP and P2P screen functions remain intact.
    source = main_activity.read_text(encoding="utf-8")
    source, removed = re.subn(
        r"\npScreen\(\) else showAddCameraP2pScreen\(\)\n\s*\}\n\s*\.setNegativeButton\(\"İptal\", null\)\n\s*\.show\(\)\n\s*\}\n(?=\n    private fun showAddCameraIpScreen)",
        "",
        source,
        count=1,
    )
    if removed:
        main_activity.write_text(source, encoding="utf-8")
        print("Removed orphaned legacy add-camera chooser suffix.")
    if "pScreen() else showAddCameraP2pScreen()" in source:
        raise SystemExit("Orphaned add-camera chooser suffix remains after cleanup")

print("Single screen background enforced through BulutTheme.")
print(f"Activity roots normalised: {root_count}; XML layout roots: {layout_count}; detail overlay routes: {overlay_count}.")
print("Cards, buttons, inputs and video surfaces were not traversed or restyled.")
print(f"Updated Activity files: {len(updated_files)}")
