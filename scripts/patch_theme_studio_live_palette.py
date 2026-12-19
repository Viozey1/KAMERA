from pathlib import Path
BASE=Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
ui=BASE/"ThemeStudioActivity.kt"
core=BASE/"BulutThemeStudio.kt"
main=BASE/"MainActivity.kt"
u=ui.read_text(encoding="utf-8")
# Turn the editor Activity into a compact floating window.
if "THEME_STUDIO_FLOATING_WINDOW_V1" not in u:
    a="        setContentView(scroll)\n"
    if a not in u: raise SystemExit("studio window anchor missing")
    u=u.replace(a,a+"""        window?.setBackgroundDrawable(android.graphics.drawable.ColorDrawable(android.graphics.Color.TRANSPARENT))
        window?.addFlags(android.view.WindowManager.LayoutParams.FLAG_DIM_BEHIND)
        window?.setDimAmount(0.48f)
        window?.setLayout((resources.displayMetrics.widthPixels * 0.94f).toInt(), (resources.displayMetrics.heightPixels * 0.88f).toInt())
        window?.setGravity(Gravity.CENTER)
""",1)
    u+="\n// THEME_STUDIO_FLOATING_WINDOW_V1\n"
# Draft profile becomes the active profile during preview.
s=core.read_text(encoding="utf-8")
old="    fun active(context: Context): BulutThemeProfile = approved(context) ?: BulutThemeProfile()"
new="""    private const val KEY_LIVE_PREVIEW = "live_preview_enabled"
    fun setLivePreview(context: Context, enabled: Boolean) {
        prefs(context).edit().putBoolean(KEY_LIVE_PREVIEW, enabled).apply()
    }
    fun active(context: Context): BulutThemeProfile =
        if (prefs(context).getBoolean(KEY_LIVE_PREVIEW, false)) draft(context)
        else approved(context) ?: BulutThemeProfile()"""
if "KEY_LIVE_PREVIEW" not in s:
    if old not in s: raise SystemExit("theme active anchor missing")
    s=s.replace(old,new,1)
core.write_text(s,encoding="utf-8")
# Persist every change as a live preview and broadcast a refresh request.
old="""    private fun persistDraft() {
        if (!BulutThemeStore.isLocked(this)) BulutThemeStore.saveDraft(this, profile)
    }"""
new="""    private fun persistDraft() {
        if (!BulutThemeStore.isLocked(this)) {
            BulutThemeStore.saveDraft(this, profile)
            BulutThemeStore.setLivePreview(this, true)
            sendBroadcast(android.content.Intent("com.bulut.kamera.THEME_PREVIEW_CHANGED"))
        }
    }"""
if old in u: u=u.replace(old,new,1)
elif "THEME_PREVIEW_CHANGED" not in u: raise SystemExit("persistDraft anchor missing")
# A color-role picker shows a visual grid; selected swatch writes the HEX value automatically.
start=u.find("    private fun colorRoleEditor(")
end=u.find("    private fun persistDraft()",start)
if start<0 or end<0: raise SystemExit("color editor anchors missing")
u=u[:start]+'''    private fun colorRoleEditor(label: String, current: String, apply: (String) -> Unit): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, label, 13f, true, profile))
            addView(action("Renk seç  ·  $current", profile) {
                val colors = listOf(
                    "#FFFFFF","#E5E7EB","#9CA3AF","#4B5563","#111827","#000000",
                    "#FF5252","#F44336","#D32F2F","#FF7043","#FF9800","#FFC107",
                    "#FFF176","#CDDC39","#8BC34A","#4CAF50","#009688","#00BCD4",
                    "#4FC3F7","#03A9F4","#0288D1","#3D8BFF","#3949AB","#673AB7",
                    "#9575CD","#9C27B0","#E040FB","#F06292","#E91E63","#AD1457",
                    "#795548","#8D6E63","#BCAAA4","#607D8B","#90A4AE","#263238"
                )
                val grid = LinearLayout(this@ThemeStudioActivity).apply { orientation = LinearLayout.VERTICAL; setPadding(12,12,12,12) }
                colors.chunked(6).forEach { group ->
                    val row = LinearLayout(this@ThemeStudioActivity).apply { orientation = LinearLayout.HORIZONTAL }
                    group.forEach { hex ->
                        val swatch = TextView(this@ThemeStudioActivity).apply {
                            text = if (hex.equals(current,true)) "✓" else ""
                            gravity = Gravity.CENTER
                            setTextColor(if (hex in listOf("#FFFFFF","#E5E7EB","#FFF176","#FFC107")) 0xFF111827.toInt() else 0xFFFFFFFF.toInt())
                            background = GradientDrawable().apply { shape=GradientDrawable.OVAL; setColor(BulutThemeColors.int(hex)); setStroke(2,0x668899AA) }
                            contentDescription = hex
                            setOnClickListener {
                                apply(hex); persistDraft()
                                BulutThemeStore.setLivePreview(this@ThemeStudioActivity,true)
                                sendBroadcast(android.content.Intent("com.bulut.kamera.THEME_PREVIEW_CHANGED"))
                                render()
                            }
                        }
                        row.addView(swatch,LinearLayout.LayoutParams(0,44,1f).apply { setMargins(4,4,4,4) })
                    }
                    grid.addView(row)
                }
                android.app.AlertDialog.Builder(this@ThemeStudioActivity).setTitle("$label · Renk paleti").setView(grid).setNegativeButton("Kapat",null).show()
            },profile), matchWrap())
        }

''' + u[end:]
ui.write_text(u,encoding="utf-8")
print("Floating editor window and visual color palettes applied.")
