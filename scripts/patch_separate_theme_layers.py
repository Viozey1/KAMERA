#!/usr/bin/env python3
"""Separate theme tokens/rendering from input and popup interaction helpers."""
from pathlib import Path
import re

PKG = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
THEME = PKG / "BulutTheme.kt"
BEHAVIOR = PKG / "BulutUiBehavior.kt"
COMPONENTS = PKG / "BulutUiComponents.kt"


def extract_block(source: str, signature: str):
    match = re.search(signature, source)
    if not match:
        raise SystemExit(f"Missing expected Kotlin declaration: {signature}")
    start = match.start()
    opening = source.find("{", match.start())
    if opening < 0:
        raise SystemExit(f"Missing body for: {signature}")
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
            if ch == "\n": line_comment = False
        elif block_comment:
            if ch == "*" and nxt == "/": block_comment = False; i += 1
        elif quote:
            if escaped: escaped = False
            elif ch == "\\": escaped = True
            elif ch == quote: quote = None
        elif ch == "/" and nxt == "/": line_comment = True; i += 1
        elif ch == "/" and nxt == "*": block_comment = True; i += 1
        elif ch in ('"', "'"): quote = ch
        elif ch == "{": depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0: return start, i + 1, source[start:i+1]
        i += 1
    raise SystemExit(f"Unbalanced Kotlin declaration: {signature}")


t = THEME.read_text(encoding="utf-8")
b = BEHAVIOR.read_text(encoding="utf-8")

# Input view conversion is UI composition behavior, not a design token or renderer.
input_blocks = []
for sig in [r"(?m)^    fun prepareInputs\(", r"(?m)^    fun wrapSingleInput\(", r"(?m)^    private fun wrapTextInputs\("]:
    start, end, block = extract_block(t, sig)
    input_blocks.append(block)
    t = t[:start] + t[end:]
# applyTo now performs appearance only; input wrapping is invoked by behavior.
t = t.replace("""    fun applyTo(activity: Activity, root: View) {
        prepareInputs(activity, root)
    }

""", """    fun applyTo(activity: Activity, root: View) {
        styleTree(activity, root)
    }

""", 1)
t = t.replace("decor.viewTreeObserver.addOnGlobalLayoutListener { wrapTextInputs(activity, decor); styleTree(activity, decor) }",
              "decor.viewTreeObserver.addOnGlobalLayoutListener { BulutUiBehavior.prepareInputs(activity, decor) }")
t = t.replace("""        wrapTextInputs(activity, decor)
        styleTree(activity, decor)""", """        BulutUiBehavior.prepareInputs(activity, decor)""", 1)

# Extract sheet construction and event wiring into a dedicated UI component layer.
sheet_class = re.search(r"(?m)^class Sheet\(val dialog: Dialog, val panel: LinearLayout\)\n", t)
if not sheet_class:
    raise SystemExit("BulutTheme.Sheet declaration not found")
t = t[:sheet_class.start()] + t[sheet_class.end():]
sheet_blocks = []
for sig in [r"(?m)^    fun newSheet\(", r"(?m)^    fun addItem\(", r"(?m)^    fun addCancel\(", r"(?m)^    fun show\("]:
    start, end, block = extract_block(t, sig)
    sheet_blocks.append(block)
    t = t[:start] + t[end:]
t = t.replace("import android.app.Dialog\n", "")
t = t.replace("import android.view.Gravity\n", "")

# Update the source comment to name the correct owner.
t = t.replace("New popups must be built with newSheet / addItem / addCancel / show.",
              "Popup composition and click wiring live in BulutUiComponents; visual tokens stay here.")
THEME.write_text(t, encoding="utf-8")

# Add input composition helpers to the existing behavior object.
behavior_insert = "\n".join("    " + line if line else "" for block in input_blocks for line in block.splitlines())
behavior_insert = behavior_insert.replace("styleTree(activity, root)", "BulutTheme.applyTo(activity, root)")
anchor = "object BulutUiBehavior {\n"
if anchor not in b:
    raise SystemExit("BulutUiBehavior object anchor missing")
if "fun prepareInputs(activity: Activity, root: View)" not in b:
    b = b.replace(anchor, anchor + behavior_insert + "\n\n", 1)
BEHAVIOR.write_text(b, encoding="utf-8")

# Dedicated composition component owns popup construction and click/dismiss wiring.
blocks = []
for block in sheet_blocks:
    block = block.replace("fun newSheet(context: Context, title: String): Sheet",
                          "fun newSheet(context: Context, title: String): BulutSheet")
    block = block.replace("fun addItem(context: Context, sheet: Sheet,",
                          "fun addItem(context: Context, sheet: BulutSheet,")
    block = block.replace("fun addCancel(context: Context, sheet: Sheet,",
                          "fun addCancel(context: Context, sheet: BulutSheet,")
    block = block.replace("fun show(context: Context, sheet: Sheet)",
                          "fun show(context: Context, sheet: BulutSheet)")
    block = block.replace("return Sheet(", "return BulutSheet(")
    block = block.replace("background = panelDrawable(context)",
                          "background = BulutTheme.panelDrawable(context)")
    block = block.replace("val pad = padding(context)",
                          "val pad = BulutTheme.padding(context)")
    block = block.replace("background = itemDrawable(context)",
                          "background = BulutTheme.itemDrawable(context)")
    block = block.replace("color(context, R.color.",
                          "androidx.core.content.ContextCompat.getColor(context, R.color.")
    blocks.append(block)
components = """package com.bulut.kamera

import android.app.Dialog
import android.content.Context
import android.view.Gravity
import android.widget.LinearLayout
import android.widget.TextView

/** Popup composition and dismissal/click behavior. All appearance is delegated to BulutTheme. */
data class BulutSheet(val dialog: Dialog, val panel: LinearLayout)

object BulutUiComponents {
""" + "\n\n".join(blocks) + """
}
"""
COMPONENTS.write_text(components, encoding="utf-8")

# Update generated Kotlin call sites to the correct responsibility owner.
for path in PKG.rglob("*.kt"):
    if path.name in {"BulutTheme.kt", "BulutUiBehavior.kt", "BulutUiComponents.kt"}:
        continue
    src = path.read_text(encoding="utf-8")
    src = src.replace("BulutTheme.prepareInputs(", "BulutUiBehavior.prepareInputs(")
    src = src.replace("BulutTheme.applyTo(", "BulutUiBehavior.prepareInputs(")
    src = src.replace("BulutTheme.wrapSingleInput(", "BulutUiBehavior.wrapSingleInput(")
    src = src.replace("BulutTheme.newSheet(", "BulutUiComponents.newSheet(")
    src = src.replace("BulutTheme.addItem(", "BulutUiComponents.addItem(")
    src = src.replace("BulutTheme.addCancel(", "BulutUiComponents.addCancel(")
    src = src.replace("BulutTheme.show(", "BulutUiComponents.show(")
    path.write_text(src, encoding="utf-8")

# The behavior helper needs the input types and delegates appearance to BulutTheme.
b = BEHAVIOR.read_text(encoding="utf-8")
imports = [
    "import android.view.ViewGroup",
    "import android.widget.EditText",
    "import android.content.res.ColorStateList",
    "import com.google.android.material.textfield.TextInputLayout",
]
for imp in imports:
    if imp not in b:
        b = b.replace("import android.view.View\n", "import android.view.View\n" + imp + "\n", 1)
if "private fun dp(activity: Activity, value: Float)" not in b:
    raise SystemExit("Behavior dp helper unexpectedly missing")
BEHAVIOR.write_text(b, encoding="utf-8")

# Static contracts: no composition/interaction API may remain on BulutTheme.
theme_now = THEME.read_text(encoding="utf-8")
for forbidden in ("fun prepareInputs(", "fun wrapSingleInput(", "fun newSheet(", "fun addItem(", "fun addCancel(", "fun show("):
    if forbidden in theme_now:
        raise SystemExit("Theme still owns non-theme API: " + forbidden)
if not COMPONENTS.exists() or "BulutTheme.panelDrawable(context)" not in COMPONENTS.read_text(encoding="utf-8") or "return BulutSheet(" not in COMPONENTS.read_text(encoding="utf-8"):
    raise SystemExit("Popup component extraction incomplete")
for required_import in ("import android.content.res.ColorStateList", "import android.widget.EditText", "import com.google.android.material.textfield.TextInputLayout"):
    if required_import not in theme_now:
        raise SystemExit("BulutTheme renderer import missing: " + required_import)
print("Separated theme renderer, input behavior, and popup composition.")
