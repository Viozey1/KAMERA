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
    # Remove state-specific background setters entirely. The overlay is one screen
    # surface, so its background is assigned once by BulutTheme when it is built.
    source, removed_overlay_setters = re.subn(
        r"(?m)^\s*detailOverlay\.setBackground(?:Color)?\([^\n]*\)\s*\n?",
        "",
        source,
    )
    if "detailOverlay.addView(body" in source:
        # Earlier fullscreen generators may already have inserted this call.
        # Normalize first so the finalizer is safe to run more than once.
        source = source.replace(
            "        BulutTheme.withScreenBackground(this, detailOverlay)\\n",
            "",
        )
        source = source.replace(
            "        detailOverlay.addView(body",
            "        BulutTheme.withScreenBackground(this, detailOverlay)\\n        detailOverlay.addView(body",
            1,
        )
    if "detailOverlay.addView(body" in source and source.count("BulutTheme.withScreenBackground(this, detailOverlay)") != 1:
        raise SystemExit("Camera-detail overlay must have exactly one canonical BulutTheme background call")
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
        end = source.find("\\n    private fun ", start + 1)
        if end < 0:
            end = len(source)
        segment = source[start:end]
        # The menu is now composed by BulutTheme.newSheet/addItem/addCancel/show.
        # That canonical composition owns the panel and every menu row; no local
        # Button/LinearLayout renderer is allowed to survive in this method.
        required = (
            "BulutTheme.newSheet(this",
            "BulutTheme.addItem(this",
            "BulutTheme.addCancel(this",
            "BulutTheme.show(this",
        )
        missing = [item for item in required if item not in segment]
        if missing:
            raise SystemExit(
                "BulutTheme add-menu enforcement: canonical composition missing: "
                + ", ".join(missing)
            )
        if "menuButton(" in segment or "val item = Button(this)" in segment or "val item = LinearLayout(this)" in segment:
            raise SystemExit("BulutTheme add-menu enforcement: legacy local menu-item producer remains")
        print("Floating + camera-add menu uses only canonical BulutTheme composition.")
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
    elif "pScreen() else showAddCameraP2pScreen()" in source:
        # First remove the known dangling chooser suffix with whitespace-tolerant
        # matching. This leaves the active IP/P2P form implementations untouched.
        whitespace = chr(92) + "s*"
        dangling_pattern = (
            re.escape("pScreen() else showAddCameraP2pScreen()")
            + whitespace + re.escape("}")
            + whitespace + re.escape('.setNegativeButton("İptal", null)')
            + whitespace + re.escape(".show()")
            + whitespace + re.escape("}")
        )
        source, removed_flexible = re.subn(dangling_pattern, "", source, count=1)
        if removed_flexible:
            main_activity.write_text(source, encoding="utf-8")
            print("Removed the orphaned legacy chooser suffix; active IP/P2P forms preserved.")
        else:
            raise SystemExit("Orphaned chooser fragment shape is unknown; refusing unsafe source deletion.")
    # The canonical sheet replaced this old chooser completely. Its earlier
    # feature patch can leave a truncated AlertDialog method behind; it is unused.
    legacy_token = source.find("private fun showAddCameraScreen(")
    if legacy_token >= 0:
        legacy_start = source.rfind("\n", 0, legacy_token) + 1
        first_ip = source.find("showAddCameraIpScreen(", legacy_token)
        if first_ip < 0:
            legacy_end = -1
        else:
            first_line = source.rfind("\n", 0, first_ip) + 1
            first_is_declaration = "fun " in source[first_line:first_ip]
            if first_is_declaration:
                ip_declaration = first_ip
            else:
                ip_declaration = source.find("showAddCameraIpScreen(", first_ip + 1)
            legacy_end = source.rfind("\n", 0, ip_declaration) + 1 if ip_declaration >= 0 else -1
        if legacy_end <= legacy_start:
            raise SystemExit("Cannot safely remove the retired add-camera chooser method")
        source = source[:legacy_start] + source[legacy_end:]
        main_activity.write_text(source, encoding="utf-8")
        print("Removed the obsolete add-camera chooser method; canonical BulutTheme sheet remains active.")
    if "pScreen() else showAddCameraP2pScreen()" in source:
        raise SystemExit("Orphaned add-camera chooser suffix remains after cleanup")

print("Single screen background enforced through BulutTheme.")
print(f"Activity roots normalised: {root_count}; XML layout roots: {layout_count}; detail overlay routes: {overlay_count}.")
print("Cards, buttons, inputs and video surfaces were not traversed or restyled.")
print(f"Updated Activity files: {len(updated_files)}")
