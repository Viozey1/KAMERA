#!/usr/bin/env python3
"""Route the ONVIF PTZ screen and all its controls through the canonical BulutTheme tree."""
from pathlib import Path
import re

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/OnvifPtzActivity.kt")
if not p.is_file():
    raise SystemExit("ONVIF PTZ theme wiring: OnvifPtzActivity.kt not found")
s = p.read_text(encoding="utf-8")

# The Activity previously supplied a competing solid root background. Remove
# it so the shared screen-background renderer owns the whole PTZ screen.
s, removed = re.subn(
    r"(?m)^\s*setBackgroundColor\([^\n]*\)\s*\n",
    "",
    s,
)
if removed > 1:
    raise SystemExit(f"ONVIF PTZ theme wiring: found {removed} root background setters; refusing ambiguous edit.")

old = "setContentView(ScrollView(this).apply { addView(root) })"
new = "setContentView(BulutTheme.applyTo(this, BulutTheme.withScreenBackground(this, ScrollView(this).apply { addView(root) })))"
if old in s:
    s = s.replace(old, new, 1)
elif new not in s:
    raise SystemExit("ONVIF PTZ theme wiring: expected content root anchor not found.")

if "BulutTheme.applyTo(this, BulutTheme.withScreenBackground(this" not in s:
    raise SystemExit("ONVIF PTZ theme wiring: screen is not wrapped by the canonical theme.")
p.write_text(s, encoding="utf-8")
print("ONVIF PTZ screen and every nested Button/EditText/TextView now pass through BulutTheme.styleTree.")


# The sheet's clickable rows delegate appearance to the one popup-item renderer.
theme_path = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/BulutTheme.kt")
if not theme_path.is_file():
    raise SystemExit("Camera-card popup theme wiring: BulutTheme.kt not found")
theme_source = theme_path.read_text(encoding="utf-8")
old_item_paint = "            background = itemDrawable(context)\\n            isClickable = true"
new_item_paint = "            styleMenuItem(this)\\n            isClickable = true"
if old_item_paint in theme_source:
    theme_source = theme_source.replace(old_item_paint, new_item_paint, 1)
elif new_item_paint not in theme_source:
    raise SystemExit("Camera-card popup theme wiring: canonical addItem renderer anchor not found")
theme_path.write_text(theme_source, encoding="utf-8")

# Saved-camera overflow menu: use the same central glass sheet and item renderers.
main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
if not main.is_file():
    raise SystemExit("Camera-card popup theme wiring: MainActivity.kt not found")
m = main.read_text(encoding="utf-8")
old_start = '        val more = TextView(this).apply {\n'
old_end = '        header.addView(more, LinearLayout.LayoutParams(dp(BulutTheme.DP_30), dp(BulutTheme.DP_44)))\n'
start = m.find(old_start)
if start >= 0:
    end = m.find(old_end, start)
    if end < 0:
        raise SystemExit("Camera-card popup theme wiring: overflow end anchor not found")
    end += len(old_end)
    replacement = '''        val more = TextView(this).apply {
            text = "⋮"
            textSize = BulutTheme.TEXT_SIZE_24_SP
            gravity = android.view.Gravity.CENTER
            setTextColor(BulutTheme.COLOR_PRIMARY)
            contentDescription = "${profile.name} seçenekleri"
            setOnClickListener { showCameraCardOptions(profile) }
        }
        header.addView(more, LinearLayout.LayoutParams(dp(BulutTheme.DP_30), dp(BulutTheme.DP_44)))
'''
    m = m[:start] + replacement + m[end:]
elif "showCameraCardOptions(profile)" not in m or "private fun showCameraCardOptions(profile: CameraProfile)" not in m:
    raise SystemExit("Camera-card popup theme wiring: expected overflow source was not found")

helper_marker = "    private fun renderSavedCameras() {\n"
helper = '''    private fun showCameraCardOptions(profile: CameraProfile) {
        val sheet = BulutTheme.newSheet(this, profile.name)
        BulutTheme.addItem(
            this,
            sheet,
            if (profile.isFavorite) "Favorilerden çıkar" else "Favorilere ekle",
            "Favori durumunu değiştir"
        ) {
            cameraRepository.setFavorite(profile.id, !profile.isFavorite)
            renderSavedCameras()
        }
        BulutTheme.addItem(this, sheet, "Sil", "Kamerayı kayıtlı listeden kaldır") {
            android.app.AlertDialog.Builder(this@MainActivity, R.style.BulutDialog)
                .setTitle("Kamerayı sil")
                .setMessage("${profile.name} kayıtlı kameralardan silinsin mi?")
                .setNegativeButton("Vazgeç", null)
                .setPositiveButton("Sil") { _, _ ->
                    cameraRepository.delete(profile.id)
                    renderSavedCameras()
                }.show()
        }
        BulutTheme.addCancel(this, sheet)
        BulutTheme.show(this, sheet)
    }

'''
if "private fun showCameraCardOptions(profile: CameraProfile)" not in m:
    if helper_marker not in m:
        raise SystemExit("Camera-card popup theme wiring: renderSavedCameras insertion anchor not found")
    m = m.replace(helper_marker, helper + helper_marker, 1)
main.write_text(m, encoding="utf-8")
print("Saved-camera overflow now uses BulutTheme.newSheet/addItem/addCancel/show; favorite and delete actions are preserved.")
