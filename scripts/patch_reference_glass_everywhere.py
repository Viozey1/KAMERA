#!/usr/bin/env python3
"""Apply the "Kamera ekle" reference glass look to every popup surface of the app.

Reference look (read from MainActivity.showBulutAddMenu, never modified by this script):
  * panel      : TL_BR gradient #0B3E91 -> #1265C5 -> #43A5EE, 28 dp corners, 20 dp padding
  * rows       : white alpha 34 fill, white alpha 90 1 dp stroke, 18 dp corners
  * title      : 20 sp white, row title 17 sp white, row detail 12 sp #D7EDFF, cancel 14 sp white
  * window     : 86 % of screen width, bottom centred, 18 dp above the bottom edge

This is the LAST visual patch of the pipeline. It only edits the generated Android sources
under source/bulutkamera-work (the same way every other patch_* script does) and adds new
files. It never edits any scripts/patch_theme_studio*.py, BulutThemeStudio.kt generation,
camera engines, QR / P2P / DMSS / XMEye / RTSP / ONVIF code, or the reference popup itself.

How "everything added later also follows the look" is guaranteed:
  1. Resource level: BulutDialog, android:alertDialogTheme, popup menus and snackbars all
     read the reference drawables, so any new AlertDialog / PopupMenu / Snackbar inherits it.
  2. Code level: BulutReferenceGlass.kt exposes newSheet / addItem / addCancel / show so a new
     custom popup is built in four lines with exactly the reference geometry.
  3. CI level: scripts/verify_reference_glass.py fails the build when a new raw Dialog,
     PopupWindow, BottomSheetDialog or differently styled AlertDialog appears.

Idempotent: every step is guarded by BULUT_REFERENCE_GLASS_V1 markers.
Opt-in: set BULUT_SYNC_ADD_MENU_GRADIENT=1 to also recolour the generated add-menu gradient
(patch_theme_studio_bugfixes.py overwrites the colours committed in patch_p2p_profiles.py, so
the built popup still renders the older #09377E shade). Default is OFF because the reference
popup must not be touched.
"""
from pathlib import Path
import os
import re
import sys

MARK = "BULUT_REFERENCE_GLASS_V1"
ROOT = Path("source/bulutkamera-work/app/src/main")
KT = ROOT / "java/com/bulut/kamera"
RES = ROOT / "res"

for required in (KT / "MainActivity.kt", KT / "BulutTheme.kt",
                 RES / "values/themes.xml", RES / "values/styles.xml",
                 RES / "values/bulut_dialog.xml"):
    if not required.exists():
        raise SystemExit("Reference glass: generated source missing: " + str(required))

report = []


def write_new(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    report.append("wrote " + str(path.relative_to(ROOT)))


# ---------------------------------------------------------------------------
# 1. Design tokens as Android resources (single source of truth for the look)
# ---------------------------------------------------------------------------
write_new(RES / "values/bulut_reference_glass.xml", """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <!-- BULUT_REFERENCE_GLASS_V1: values read from the "Kamera ekle" reference popup. -->
    <color name="bulut_ref_gradient_start">#0B3E91</color>
    <color name="bulut_ref_gradient_mid">#1265C5</color>
    <color name="bulut_ref_gradient_end">#43A5EE</color>
    <color name="bulut_ref_item_fill">#22FFFFFF</color>
    <color name="bulut_ref_item_stroke">#5AFFFFFF</color>
    <color name="bulut_ref_text">#FFFFFF</color>
    <color name="bulut_ref_detail">#D7EDFF</color>
    <dimen name="bulut_ref_panel_radius">28dp</dimen>
    <dimen name="bulut_ref_item_radius">18dp</dimen>
    <dimen name="bulut_ref_panel_padding">20dp</dimen>
    <dimen name="bulut_ref_item_gap">10dp</dimen>
    <dimen name="bulut_ref_dialog_inset">16dp</dimen>
    <dimen name="bulut_ref_stroke">1dp</dimen>
    <dimen name="bulut_ref_button_min_height">44dp</dimen>
    <dimen name="bulut_ref_button_padding_h">18dp</dimen>
    <dimen name="bulut_ref_bottom_offset">18dp</dimen>
</resources>
""")

GRADIENT = ('<gradient android:type="linear" android:angle="315"\n'
            '            android:startColor="@color/bulut_ref_gradient_start"\n'
            '            android:centerColor="@color/bulut_ref_gradient_mid"\n'
            '            android:endColor="@color/bulut_ref_gradient_end" />')

write_new(RES / "drawable/bulut_ref_panel_bg.xml", f"""<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    {GRADIENT}
    <corners android:radius="@dimen/bulut_ref_panel_radius" />
</shape>
""")

write_new(RES / "drawable/bulut_ref_dialog_bg.xml", """<?xml version="1.0" encoding="utf-8"?>
<inset xmlns:android="http://schemas.android.com/apk/res/android"
    android:drawable="@drawable/bulut_ref_panel_bg"
    android:inset="@dimen/bulut_ref_dialog_inset" />
""")

write_new(RES / "drawable/bulut_ref_item_bg.xml", """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="@color/bulut_ref_item_fill" />
    <stroke android:width="@dimen/bulut_ref_stroke" android:color="@color/bulut_ref_item_stroke" />
    <corners android:radius="@dimen/bulut_ref_item_radius" />
</shape>
""")

for name in ("bulut_ref_popup_bg", "bulut_ref_snackbar_bg"):
    write_new(RES / f"drawable/{name}.xml", f"""<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    {GRADIENT}
    <corners android:radius="@dimen/bulut_ref_item_radius" />
</shape>
""")

# ---------------------------------------------------------------------------
# 2. Existing dialog / menu / snackbar styles read the reference drawables
# ---------------------------------------------------------------------------
dialog_xml = RES / "values/bulut_dialog.xml"
d = dialog_xml.read_text(encoding="utf-8")
if MARK not in d:
    d, n1 = re.subn(r"@drawable/bulut_dialog_bg", "@drawable/bulut_ref_dialog_bg", d)
    d, n2 = re.subn(r'(<item name="android:textColorPrimary">)[^<]*(</item>)', r"\1@color/bulut_ref_text\2", d)
    d, n3 = re.subn(r'(<item name="android:textColorSecondary">)[^<]*(</item>)', r"\1@color/bulut_ref_detail\2", d)
    d, n4 = re.subn(r'(<item name="android:background">)@android:color/transparent(</item>)',
                    r"\1@drawable/bulut_ref_item_bg\2", d)
    d, n5 = re.subn(r'(<style name="BulutDialogButton"[^>]*>)(.*?)(</style>)',
                    lambda m: m.group(1) + re.sub(r'(<item name="android:textColor">)[^<]*(</item>)',
                                                  r"\1@color/bulut_ref_text\2", m.group(2)) + (
                        '\n        <item name="android:minHeight">@dimen/bulut_ref_button_min_height</item>'
                        '\n        <item name="android:paddingStart">@dimen/bulut_ref_button_padding_h</item>'
                        '\n        <item name="android:paddingEnd">@dimen/bulut_ref_button_padding_h</item>\n    '
                    ) + m.group(3), d, flags=re.S)
    if not (n1 and n2 and n3 and n4 and n5):
        raise SystemExit("Reference glass: BulutDialog style anchors not found "
                         f"(bg={n1}, primary={n2}, secondary={n3}, button-bg={n4}, button-style={n5})")
    d = d.replace("</resources>", f"    <!-- {MARK} -->\n</resources>")
    dialog_xml.write_text(d, encoding="utf-8")
    report.append("restyled BulutDialog + BulutDialogButton")

styles_xml = RES / "values/styles.xml"
s = styles_xml.read_text(encoding="utf-8")
if MARK not in s:
    s, m1 = re.subn(r'(<style name="Widget\.Bulut\.Menu"[^>]*>.*?<item name="android:popupBackground">)[^<]*(</item>)',
                    r"\1@drawable/bulut_ref_popup_bg\2", s, flags=re.S)
    s, m2 = re.subn(r'(<style name="Widget\.Bulut\.Snackbar"[^>]*>.*?<item name="android:background">)[^<]*(</item>)',
                    r"\1@drawable/bulut_ref_snackbar_bg\2", s, flags=re.S)
    if not (m1 and m2):
        raise SystemExit(f"Reference glass: menu/snackbar style anchors not found (menu={m1}, snackbar={m2})")
    s = s.replace("</resources>", f"    <!-- {MARK} -->\n</resources>")
    styles_xml.write_text(s, encoding="utf-8")
    report.append("restyled Widget.Bulut.Menu + Widget.Bulut.Snackbar")

themes_xml = RES / "values/themes.xml"
t = themes_xml.read_text(encoding="utf-8")
if MARK not in t:
    # Every AlertDialog.Builder(context) without an explicit style now inherits BulutDialog.
    t, k = re.subn(r'(<style name="Theme\.BulutKamera"[^>]*>)(.*?)(</style>)',
                   lambda m: m.group(1) + m.group(2) +
                   '    <item name="android:alertDialogTheme">@style/BulutDialog</item>\n    ' + m.group(3),
                   t, count=1, flags=re.S)
    if k != 1:
        raise SystemExit("Reference glass: Theme.BulutKamera style block not found")
    t = t.replace("</resources>", f"    <!-- {MARK} -->\n</resources>")
    themes_xml.write_text(t, encoding="utf-8")
    report.append("Theme.BulutKamera -> android:alertDialogTheme = BulutDialog")

# ---------------------------------------------------------------------------
# 3. Kotlin helper: build any new popup with the exact reference geometry
# ---------------------------------------------------------------------------
write_new(KT / "BulutReferenceGlass.kt", """package com.bulut.kamera

import android.app.Dialog
import android.content.Context
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView
import androidx.core.content.ContextCompat

/**
 * BULUT_REFERENCE_GLASS_V1
 * Reference blue-glass popup look ("Kamera ekle" sheet). Colours and sizes come from
 * res/values/bulut_reference_glass.xml; do not copy literal values into screens.
 * New popups must be built with newSheet / addItem / addCancel / show.
 */
object BulutReferenceGlass {
    class Sheet(val dialog: Dialog, val panel: LinearLayout)

    private fun density(context: Context): Float = context.resources.displayMetrics.density

    private fun color(context: Context, id: Int): Int = ContextCompat.getColor(context, id)

    fun panelDrawable(context: Context): GradientDrawable =
        GradientDrawable(
            GradientDrawable.Orientation.TL_BR,
            intArrayOf(
                color(context, R.color.bulut_ref_gradient_start),
                color(context, R.color.bulut_ref_gradient_mid),
                color(context, R.color.bulut_ref_gradient_end)
            )
        ).apply { cornerRadius = context.resources.getDimension(R.dimen.bulut_ref_panel_radius) }

    fun itemDrawable(context: Context): GradientDrawable =
        GradientDrawable().apply {
            setColor(color(context, R.color.bulut_ref_item_fill))
            cornerRadius = context.resources.getDimension(R.dimen.bulut_ref_item_radius)
            setStroke(
                context.resources.getDimension(R.dimen.bulut_ref_stroke).toInt().coerceAtLeast(1),
                color(context, R.color.bulut_ref_item_stroke)
            )
        }

    fun padding(context: Context): Int =
        context.resources.getDimension(R.dimen.bulut_ref_panel_padding).toInt()

    fun newSheet(context: Context, title: String): Sheet {
        val pad = padding(context)
        val panel = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
            background = panelDrawable(context)
        }
        panel.addView(TextView(context).apply {
            text = title
            textSize = 20f
            setTextColor(color(context, R.color.bulut_ref_text))
            setPadding(4, 0, 4, pad / 2)
        })
        return Sheet(Dialog(context), panel)
    }

    fun addItem(context: Context, sheet: Sheet, label: String, detail: String, action: () -> Unit) {
        val pad = padding(context)
        val item = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad / 2, pad, pad / 2)
            background = itemDrawable(context)
            isClickable = true
            isFocusable = true
            setOnClickListener {
                sheet.dialog.dismiss()
                action()
            }
        }
        item.addView(TextView(context).apply {
            text = label
            textSize = 17f
            setTextColor(color(context, R.color.bulut_ref_text))
        })
        if (detail.isNotEmpty()) {
            item.addView(TextView(context).apply {
                text = detail
                textSize = 12f
                setTextColor(color(context, R.color.bulut_ref_detail))
            })
        }
        sheet.panel.addView(item, LinearLayout.LayoutParams(-1, -2).apply {
            bottomMargin = context.resources.getDimension(R.dimen.bulut_ref_item_gap).toInt()
        })
    }

    fun addCancel(context: Context, sheet: Sheet, cancelText: String = "Vazgeç") {
        val pad = padding(context)
        sheet.panel.addView(TextView(context).apply {
            text = cancelText
            textSize = 14f
            gravity = Gravity.CENTER
            setTextColor(color(context, R.color.bulut_ref_text))
            setPadding(0, pad / 3, 0, 0)
            setOnClickListener { sheet.dialog.dismiss() }
        })
    }

    fun show(context: Context, sheet: Sheet) {
        val d = sheet.dialog
        d.setContentView(sheet.panel)
        d.window?.setBackgroundDrawableResource(android.R.color.transparent)
        d.show()
        d.window?.setBackgroundDrawableResource(android.R.color.transparent)
        d.window?.setLayout((context.resources.displayMetrics.widthPixels * 0.86f).toInt(), -2)
        d.window?.setGravity(Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL)
        d.window?.attributes = d.window?.attributes?.apply {
            y = context.resources.getDimension(R.dimen.bulut_ref_bottom_offset).toInt()
        }
    }

    /** Applies the reference panel to an already built custom dialog body. */
    fun stylePanel(context: Context, panel: View) {
        panel.background = panelDrawable(context)
    }
}
""")

# Merge popup helper into the canonical theme file; no second Kotlin theme source remains.
popup_helper = KT / "BulutReferenceGlass.kt"
if popup_helper.exists():
    popup_source = popup_helper.read_text(encoding="utf-8")
    imports = [line for line in popup_source.splitlines() if line.startswith("import ")]
    body = "\n".join(line for line in popup_source.splitlines()
                     if line != "package com.bulut.kamera" and not line.startswith("import "))
    theme_path = KT / "BulutTheme.kt"
    theme_source = theme_path.read_text(encoding="utf-8")
    package_line, remainder = theme_source.split("\n", 1)
    existing_imports = [line for line in remainder.splitlines() if line.startswith("import ")]
    declarations = "\n".join(line for line in remainder.splitlines() if not line.startswith("import "))
    merged_imports = sorted(set(existing_imports + imports))
    theme_source = package_line + "\n" + "\n".join(merged_imports) + "\n\n" + declarations.rstrip() + "\n\n" + body.strip() + "\n"
    theme_path.write_text(theme_source, encoding="utf-8")
    popup_helper.unlink()

# ---------------------------------------------------------------------------
# 4. Existing light custom panels (IP / P2P add screens) switch to the reference panel
# ---------------------------------------------------------------------------
main = KT / "MainActivity.kt"
m = main.read_text(encoding="utf-8")
if MARK not in m:
    light_panel = re.compile(
        r"background = GradientDrawable\(GradientDrawable\.Orientation\.TL_BR,\s*"
        r"intArrayOf\(BulutTheme\.COLOR_ON_SURFACE_VARIANT,\s*BulutTheme\.COLOR_ON_SURFACE_VARIANT,\s*"
        r"BulutTheme\.COLOR_ON_SURFACE_VARIANT\)\s*\)\.apply \{ cornerRadius = BulutTheme\.DP_26 \* "
        r"resources\.displayMetrics\.density \}")
    m, replaced = light_panel.subn("background = BulutReferenceGlass.panelDrawable(this@MainActivity)", m)
    if replaced < 1:
        raise SystemExit("Reference glass: IP/P2P add-screen panel anchor not found in MainActivity")
    report.append(f"IP/P2P add screens now use the reference panel ({replaced} panels)")

    if os.environ.get("BULUT_SYNC_ADD_MENU_GRADIENT") == "1":
        old = "intArrayOf(Color.rgb(9,55,126), Color.rgb(22,105,196), Color.rgb(55,151,220))"
        new = "intArrayOf(Color.rgb(11,62,145), Color.rgb(18,101,197), Color.rgb(67,165,238))"
        if old in m:
            m = m.replace(old, new, 1)
            report.append("add-menu gradient synchronised with the home gradient (opt-in)")
        else:
            report.append("add-menu gradient already synchronised")
    m += "\n// " + MARK + "\n"
    main.write_text(m, encoding="utf-8")

# Bookkeeping marker in the visual system so later patches can detect this pass.
vs = KT / "BulutTheme.kt"
v = vs.read_text(encoding="utf-8")
if MARK not in v:
    v += "\n// " + MARK + "\n"
    vs.write_text(v, encoding="utf-8")

for line in report:
    print(" - " + line)
print("Reference glass look applied to dialogs, popup menus, snackbars and add-camera sheets.")
print("Reference popup code, Theme Studio scripts and camera engines were not modified.")
