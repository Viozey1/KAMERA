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
        // Restore the original Bulut blue-glass bottom sheet. Dismiss first, then
        // dispatch the selected action on the anchor to avoid overlapping dialogs.
        val d = Dialog(this)
        val density = resources.displayMetrics.density
        val pad = (20 * density).toInt()
        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(9,55,126), Color.rgb(22,105,196), Color.rgb(55,151,220))
            ).apply { cornerRadius = 28f * density }
        }
        panel.addView(TextView(this).apply {
            text = "Kamera işlemleri"; textSize = 20f; setTextColor(Color.WHITE)
            setPadding(4, 0, 4, pad / 2)
        })
        fun menuButton(label: String, detail: String, action: () -> Unit) {
            val item = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(pad, pad / 2, pad, pad / 2)
                background = GradientDrawable().apply {
                    setColor(Color.argb(34,255,255,255)); cornerRadius = 18f * density
                    setStroke(density.toInt().coerceAtLeast(1), Color.argb(90,255,255,255))
                }
                isClickable = true; isFocusable = true
                setOnClickListener {
                    d.dismiss()
                    anchor.post { if (!isFinishing && !isDestroyed) action() }
                }
            }
            item.addView(TextView(this).apply { text=label; textSize=17f; setTextColor(Color.WHITE) })
            item.addView(TextView(this).apply { text=detail; textSize=12f; setTextColor(Color.rgb(215,237,255)) })
            panel.addView(item, LinearLayout.LayoutParams(-1,-2).apply { bottomMargin=pad/2 })
        }
        menuButton("ONVIF PTZ kontrolü", "Destekleyen kameraları yön ve zoom ile yönet") {
            startActivity(android.content.Intent(this, OnvifPtzActivity::class.java))
        }
        menuButton("QR Kod ile Ekle", "Cihaz üzerindeki QR kodu tara") { startQrCameraScan() }
        menuButton("RTSP bağlantı testi", "Kamera bağlantısını ve akış yanıtını denetle") {
            startActivity(android.content.Intent(this, RtspDiagnosticsActivity::class.java))
        }
        menuButton("P2P ile ekle", "Seri numarasıyla uzaktan kamera bağlantısı") { showAddCameraP2pScreen() }
        menuButton("IP ile ekle", "Yerel ağ veya RTSP adresiyle kamera ekle") { showAddCameraIpScreen() }
        panel.addView(TextView(this).apply {
            text="Vazgeç"; textSize=14f; gravity=android.view.Gravity.CENTER
            setTextColor(Color.WHITE); setPadding(0,pad/3,0,0)
            setOnClickListener { d.dismiss() }
        })
        d.setContentView(panel)
        d.window?.setBackgroundDrawableResource(android.R.color.transparent)
        d.show()
        d.window?.setBackgroundDrawableResource(android.R.color.transparent)
        d.window?.setLayout((resources.displayMetrics.widthPixels * 0.86f).toInt(), -2)
        d.window?.setGravity(android.view.Gravity.BOTTOM or android.view.Gravity.CENTER_HORIZONTAL)
        d.window?.attributes = d.window?.attributes?.apply { y=(18*density).toInt() }
    }

"""
    m = m[:start] + stable_menu + m[end:]
    m += "\n// BULUT_ADD_MENU_STABILITY_V1\n"
    main.write_text(m, encoding="utf-8")

print("Theme Studio UI bugfixes applied: compact floating editor, persistent preview, expanded scrollable HSV palette and stable camera-add menu.")
