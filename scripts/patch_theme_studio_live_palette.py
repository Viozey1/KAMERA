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
# Revert temporary live preview when the floating editor closes; approved theme is untouched.
if "override fun onDestroy()" not in u:
    u=u.replace("    private fun render() {",'''    override fun onDestroy() {
        if (!isChangingConfigurations) {
            BulutThemeStore.setLivePreview(this,false)
            sendBroadcast(android.content.Intent("com.bulut.kamera.THEME_PREVIEW_CHANGED"))
        }
        super.onDestroy()
    }

    private fun render() {''',1)
u=u.replace("BulutThemeStore.approveDraft(this@ThemeStudioActivity)","BulutThemeStore.approveDraft(this@ThemeStudioActivity)\n                BulutThemeStore.setLivePreview(this@ThemeStudioActivity,false)\n                sendBroadcast(android.content.Intent(\"com.bulut.kamera.THEME_PREVIEW_CHANGED\"))",1)
# Replace the HEX-first main accent block with visual swatch pickers too.
palette_start = u.find('            addSection("Renk paleti"')
palette_end = u.find('            addSection("Diğer renk rolleri"', palette_start)
if palette_start < 0 or palette_end < 0:
    raise SystemExit("Primary color palette section anchors missing")
u = u[:palette_start] + """            addSection("Renk paleti", "Rengi görerek seç; HEX kodu otomatik kaydedilir.") {
                addView(colorRoleEditor("Ana vurgu rengi", profile.primary) { value ->
                    profile = profile.copy(primary = value, accent = value)
                })
                addView(colorRoleEditor("İkincil vurgu rengi", profile.accent) { value ->
                    profile = profile.copy(accent = value)
                })
            }
""" + u[palette_end:]
ui.write_text(u,encoding="utf-8")

# Expose the studio beside the Home/Settings tabs and refresh MainActivity on every draft change.
m=main.read_text(encoding="utf-8")
# Delay opening IP/P2P dialogs until the floating add menu has completed dismissal.
old_menu_transition = "setOnClickListener { d.dismiss(); action() }"
safe_menu_transition = "setOnClickListener { d.dismiss(); android.os.Handler(android.os.Looper.getMainLooper()).post { action() } }"
if old_menu_transition in m:
    m=m.replace(old_menu_transition,safe_menu_transition,1)
elif safe_menu_transition not in m:
    raise SystemExit("Generated add-menu transition anchor missing")

if "BULUT_THEME_STUDIO_NAV_V1" not in m:
    # Remove the old Settings-panel shortcut; the editor now belongs in bottom navigation.
    marker='        val themeStudioSetting = TextView(this).apply {'
    a=m.find(marker)
    if a>=0:
        b=m.find("        settingsPanel.addView(themeStudioSetting)\n",a)
        if b<0: raise SystemExit("old Settings shortcut terminator missing")
        b += len("        settingsPanel.addView(themeStudioSetting)\n")
        m=m[:a]+m[b:]
    attach="        setContentView(screen)"
    if m.count(attach)!=1: raise SystemExit("MainActivity setContentView(screen) anchor missing or ambiguous")
    m=m.replace(attach,attach+"\n        window.decorView.post { installThemeStudioShortcut() }",1)
    helper='''    private fun installThemeStudioShortcut() {
        fun findSettings(view: View): TextView? {
            if (view is TextView && view.text?.toString()?.trim()?.equals("Ayarlar", true) == true) return view
            if (view is ViewGroup) for (i in 0 until view.childCount) findSettings(view.getChildAt(i))?.let { return it }
            return null
        }
        val settings = findSettings(window.decorView) ?: return
        val parent = settings.parent as? LinearLayout ?: return
        if ((0 until parent.childCount).any { parent.getChildAt(it).tag == "bulut-theme-studio-nav" }) return
        val studio = TextView(this).apply {
            tag = "bulut-theme-studio-nav"; text = "✦\\\\nStudio"; gravity = android.view.Gravity.CENTER
            textSize = 11f; setTextColor(BulutThemeColors.int(BulutThemeStore.active(this@MainActivity).textSecondary))
            isClickable = true; isFocusable = true; contentDescription = "Tema Stüdyosu"
            setOnClickListener { startActivity(Intent(this@MainActivity, ThemeStudioActivity::class.java)) }
        }
        val index = parent.indexOfChild(settings).coerceAtLeast(0)
        parent.addView(studio,index,LinearLayout.LayoutParams(0,settings.layoutParams.height.takeIf { it>0 } ?: -2,1f))
    }

'''
    oncreate="    override fun onCreate(savedInstanceState: Bundle?) {"
    if m.count(oncreate)!=1: raise SystemExit("MainActivity onCreate anchor missing")
    m=m.replace(oncreate,helper+oncreate,1)
    receiver='''    private val themePreviewReceiver = object : android.content.BroadcastReceiver() {
        override fun onReceive(context: android.content.Context?, intent: android.content.Intent?) {
            BulutVisualSystem.refresh(this@MainActivity)
        }
    }

'''
    m=m.replace(helper,receiver+helper,1)
    superline="        super.onCreate(savedInstanceState)\n"
    if m.count(superline)!=1: raise SystemExit("MainActivity super.onCreate anchor missing")
    m=m.replace(superline,superline+'''        if (android.os.Build.VERSION.SDK_INT >= 33) {
            registerReceiver(themePreviewReceiver, android.content.IntentFilter("com.bulut.kamera.THEME_PREVIEW_CHANGED"), android.content.Context.RECEIVER_NOT_EXPORTED)
        } else {
            @Suppress("DEPRECATION")
            registerReceiver(themePreviewReceiver, android.content.IntentFilter("com.bulut.kamera.THEME_PREVIEW_CHANGED"))
        }
''',1)
    # Reuse MainActivity's existing lifecycle method; never declare a second onDestroy().
    cleanup = "        runCatching { unregisterReceiver(themePreviewReceiver) }\\n"
    if cleanup not in m:
        destroy_block = "    override fun onDestroy() {\\n        runCatching { unregisterReceiver(themePreviewReceiver) }\\n        super.onDestroy()\\n    }\\n\\n"
        if destroy_block in m:
            m = m.replace(destroy_block, "", 1)
        existing_destroy = "    override fun onDestroy() {"
        if existing_destroy not in m:
            raise SystemExit("MainActivity existing onDestroy anchor missing")
        destroy_start = m.find(existing_destroy)
        super_destroy = m.find("        super.onDestroy()", destroy_start)
        if super_destroy < 0:
            raise SystemExit("MainActivity super.onDestroy anchor missing")
        m = m[:super_destroy] + cleanup + m[super_destroy:]
    main.write_text(m,encoding="utf-8")

# The temporary draft preview is discarded when the editor closes; approval remains explicit.
if "override fun onDestroy()" not in u:
    u=u.replace("    private fun render() {",'''    override fun onDestroy() {
        if (!isChangingConfigurations) {
            BulutThemeStore.setLivePreview(this,false)
            sendBroadcast(android.content.Intent("com.bulut.kamera.THEME_PREVIEW_CHANGED"))
        }
        super.onDestroy()
    }

    private fun render() {''',1)
if "BulutThemeStore.setLivePreview(this@ThemeStudioActivity, false)" not in u:
    u=u.replace("BulutThemeStore.approveDraft(this@ThemeStudioActivity)","BulutThemeStore.approveDraft(this@ThemeStudioActivity)\n                BulutThemeStore.setLivePreview(this@ThemeStudioActivity,false)\n                sendBroadcast(android.content.Intent(\"com.bulut.kamera.THEME_PREVIEW_CHANGED\"))",1)
ui.write_text(u,encoding="utf-8")

print("Floating editor, Home/Settings navigation shortcut, live draft preview and visual color palettes applied.")
