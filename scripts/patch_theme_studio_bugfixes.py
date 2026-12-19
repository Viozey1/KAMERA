#!/usr/bin/env python3
"""Fix Theme Studio window sizing, durable live preview, palette breadth and add-menu stability."""
from pathlib import Path

BASE = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
ui = BASE / "ThemeStudioActivity.kt"
main = BASE / "MainActivity.kt"
if not ui.exists() or not main.exists():
    raise SystemExit("Theme Studio bugfix: generated Android sources are missing")

u = ui.read_text(encoding="utf-8")
m = main.read_text(encoding="utf-8")

if "BULUT_THEME_UI_BUGFIXES_V1" not in u:
    # Keep the editor floating, but stop it covering almost the entire app behind it.
    old = """window?.setDimAmount(0.48f)
        window?.setLayout((resources.displayMetrics.widthPixels * 0.88f).toInt(), (resources.displayMetrics.heightPixels * 0.82f).toInt())"""
    new = """window?.setDimAmount(0.24f)
        window?.setLayout((resources.displayMetrics.widthPixels * 0.78f).toInt(), (resources.displayMetrics.heightPixels * 0.68f).toInt())"""
    if old not in u:
        raise SystemExit("Theme Studio bugfix: floating-window sizing anchor missing")
    u = u.replace(old, new, 1)

    # Do not turn live preview off merely because the editor Activity is paused/destroyed.
    # This allows the draft to remain visible while the user visits other app tabs.
    destroy_block = """    override fun onDestroy() {
        if (!isChangingConfigurations) {
            BulutThemeStore.setLivePreview(this,false)
            sendBroadcast(android.content.Intent("com.bulut.kamera.THEME_PREVIEW_CHANGED"))
        }
        super.onDestroy()
    }

"""
    if destroy_block in u:
        u = u.replace(destroy_block, "", 1)
    elif "BulutThemeStore.setLivePreview(this,false)" in u and "override fun onDestroy()" in u:
        raise SystemExit("Theme Studio bugfix: unexpected onDestroy preview-reset implementation")

    # Explicit user-controlled preview exit; draft itself remains saved and editable.
    save_anchor = """            content.addView(action("Taslağı kaydet", profile) { persistDraft(); render() }, matchWrap())
"""
    preview_button = """            content.addView(action("Canlı önizlemeyi kapat", profile) {
                BulutThemeStore.setLivePreview(this@ThemeStudioActivity, false)
                sendBroadcast(android.content.Intent("com.bulut.kamera.THEME_PREVIEW_CHANGED"))
                render()
            }, matchWrap())
"""
    if preview_button not in u:
        if save_anchor not in u:
            raise SystemExit("Theme Studio bugfix: draft action anchor missing")
        u = u.replace(save_anchor, save_anchor + preview_button, 1)

    # Discarding the draft must also stop previewing it and restore the approved profile.
    discard_old = """            content.addView(action("Taslağı onaylı temaya geri al", profile) {
                BulutThemeStore.discardDraft(this@ThemeStudioActivity); render()
            }, matchWrap())"""
    discard_new = """            content.addView(action("Taslağı onaylı temaya geri al", profile) {
                BulutThemeStore.discardDraft(this@ThemeStudioActivity)
                BulutThemeStore.setLivePreview(this@ThemeStudioActivity, false)
                sendBroadcast(android.content.Intent("com.bulut.kamera.THEME_PREVIEW_CHANGED"))
                render()
            }, matchWrap())"""
    if discard_old in u:
        u = u.replace(discard_old, discard_new, 1)
    elif discard_new not in u:
        raise SystemExit("Theme Studio bugfix: discard-draft action anchor missing")

    # Replace the tiny fixed palette with a scrollable HSV palette (216 chromatic colours + greys).
    palette_start = u.find("                val colors = listOf(", u.find("private fun colorRoleEditor("))
    palette_end = u.find("                val grid = LinearLayout", palette_start)
    if palette_start < 0 or palette_end < 0:
        raise SystemExit("Theme Studio bugfix: fixed color palette block missing")
    generated_palette = """                val colors = mutableListOf<String>().apply {
                    (0..345 step 15).forEach { hue ->
                        listOf(100, 75, 50).forEach { saturation ->
                            listOf(100, 85, 65).forEach { value ->
                                val color = android.graphics.Color.HSVToColor(
                                    floatArrayOf(hue.toFloat(), saturation / 100f, value / 100f)
                                )
                                add(String.format(java.util.Locale.US, "#%06X", 0xFFFFFF and color))
                            }
                        }
                    }
                    listOf("#FFFFFF", "#F2F2F2", "#D9D9D9", "#BFBFBF", "#999999",
                        "#737373", "#595959", "#404040", "#262626", "#111111", "#000000").forEach { add(it) }
                }
"""
    u = u[:palette_start] + generated_palette + u[palette_end:]
    u = u.replace("colors.chunked(6).forEach { group ->", "colors.chunked(8).forEach { group ->", 1)
    u = u.replace("LinearLayout.LayoutParams(0,44,1f)", "LinearLayout.LayoutParams(0,40,1f)", 1)
    old_set_view = 'android.app.AlertDialog.Builder(this@ThemeStudioActivity).setTitle("$label · Renk paleti").setView(grid).setNegativeButton("Kapat",null).show()'
    new_set_view = """val paletteDialog = android.app.AlertDialog.Builder(this@ThemeStudioActivity)
                    .setTitle("$label · Renk paleti")
                    .setView(ScrollView(this@ThemeStudioActivity).apply { addView(grid); isFillViewport = true })
                    .setNegativeButton("Kapat", null)
                    .create()
                paletteDialog.show()
                paletteDialog.window?.setLayout((resources.displayMetrics.widthPixels * 0.86f).toInt(),
                    (resources.displayMetrics.heightPixels * 0.55f).toInt())"""
    if old_set_view not in u:
        raise SystemExit("Theme Studio bugfix: palette dialog anchor missing")
    u = u.replace(old_set_view, new_set_view, 1)

    u += "\n// BULUT_THEME_UI_BUGFIXES_V1\n"
    ui.write_text(u, encoding="utf-8")

if "BULUT_ADD_MENU_STABILITY_V1" not in m:
    start = m.find("    private fun showBulutAddMenu(anchor: View) {")
    end = m.find("    private fun showAddCameraScreen() {", start)
    if start < 0 or end < 0:
        raise SystemExit("Theme Studio bugfix: floating add-menu method boundaries missing")
    stable_menu = """    private fun showBulutAddMenu(anchor: View) {
        // Use one platform AlertDialog instead of stacking custom Dialog windows.
        // The selected form opens only after the menu has fully dismissed.
        android.app.AlertDialog.Builder(this)
            .setTitle("Kamera ekle")
            .setItems(arrayOf("IP ile ekle", "P2P ile ekle")) { dialog, which ->
                dialog.dismiss()
                window.decorView.post {
                    if (!isFinishing && !isDestroyed) {
                        if (which == 0) showAddCameraIpScreen() else showAddCameraP2pScreen()
                    }
                }
            }
            .setNegativeButton("Vazgeç", null)
            .show()
    }

"""
    m = m[:start] + stable_menu + m[end:]
    m += "\n// BULUT_ADD_MENU_STABILITY_V1\n"
    main.write_text(m, encoding="utf-8")

print("Theme Studio UI bugfixes applied: compact floating editor, persistent preview, expanded scrollable HSV palette and stable camera-add menu.")
