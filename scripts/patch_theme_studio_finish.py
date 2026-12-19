#!/usr/bin/env python3
"""Finish Theme Studio navigation and make every advertised design token affect real views."""
from pathlib import Path

JAVA = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
main = JAVA / "MainActivity.kt"
visual = JAVA / "BulutVisualSystem.kt"
studio = JAVA / "BulutThemeStudio.kt"
ui = JAVA / "ThemeStudioActivity.kt"
for p in (main, visual, studio, ui):
    if not p.exists():
        raise SystemExit(f"Theme Studio finish: missing {p}")

# Put Studio beside Home and Settings, not nested inside the Settings tab.
m = main.read_text(encoding="utf-8")
if "BULUT_THEME_STUDIO_NAV_V2" not in m:
    m = m.replace('        window.decorView.post { installThemeStudioShortcut() }\n', '', 1)
    helper_start = m.find("    private fun installThemeStudioShortcut() {")
    if helper_start >= 0:
        helper_end = m.find("    override fun onCreate(savedInstanceState: Bundle?) {", helper_start)
        if helper_end < 0:
            raise SystemExit("Theme Studio finish: navigation helper boundary missing")
        m = m[:helper_start] + m[helper_end:]
    nav_anchor = '''        mainNavBar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL; gravity = android.view.Gravity.CENTER'''
    nav_replacement = '''        mainNavBar = LinearLayout(this).apply {
            tag = "bulut-main-nav-bar"
            orientation = LinearLayout.HORIZONTAL; gravity = android.view.Gravity.CENTER'''
    if nav_anchor in m:
        m = m.replace(nav_anchor, nav_replacement, 1)
    elif 'tag = "bulut-main-nav-bar"' not in m:
        raise SystemExit("Theme Studio finish: bottom navigation container anchor missing")
    add_anchor = '''        mainNavBar.addView(settingsNav,LinearLayout.LayoutParams(0,-1,1f))'''
    add_replacement = add_anchor + '''
        val studioNav = navItem("✦","Studio",false) {
            startActivity(Intent(this@MainActivity, ThemeStudioActivity::class.java))
        }.apply { contentDescription = "Tema Stüdyosu" }
        studioNav.tag = "bulut-nav"
        mainNavBar.addView(studioNav,LinearLayout.LayoutParams(0,-1,1f))'''
    if add_anchor in m:
        m = m.replace(add_anchor, add_replacement, 1)
    elif 'val studioNav = navItem("✦","Studio"' not in m:
        raise SystemExit("Theme Studio finish: Settings navigation insertion anchor missing")
    m = m.replace('(BulutDesignTokens.DP_252*density).toInt()', '(300*density).toInt()', 1)
    m += "\n// BULUT_THEME_STUDIO_NAV_V2\n"
    main.write_text(m, encoding="utf-8")

# Tag reusable icon views so icon sizing and family are applied to real shared components.
s = studio.read_text(encoding="utf-8")
if "BULUT_THEME_ICON_COMPONENT_TAG_V1" not in s:
    anchor = '''        TextView(context).apply {
            text = glyph
            gravity = Gravity.CENTER'''
    repl = '''        TextView(context).apply {
            tag = "bulut-theme-icon"
            text = glyph
            gravity = Gravity.CENTER
            textSize = profile.iconGlyphSizeSp.toFloat()'''
    if anchor not in s:
        raise SystemExit("Theme Studio finish: shared icon component anchor missing")
    s = s.replace(anchor, repl, 1)
    s = s.replace("textSize = 22f\\n            setTextColor(BulutThemeColors.int(profile.accent))",
                  "textSize = profile.iconGlyphSizeSp.toFloat()\\n            setTextColor(BulutThemeColors.int(profile.accent))", 1)
    s = s.replace("minimumWidth = dp(context, 44)\\n            minimumHeight = dp(context, 44)",
                  "minimumWidth = dp(context, profile.iconSizeDp)\\n            minimumHeight = dp(context, profile.iconSizeDp)", 1)
    s += "\n// BULUT_THEME_ICON_COMPONENT_TAG_V1\n"
    studio.write_text(s, encoding="utf-8")

# Make the common view traversal re-apply when a profile changes, without compounding text sizes.
v = visual.read_text(encoding="utf-8")
if "BULUT_THEME_LIVE_TOKEN_APPLICATION_V1" not in v:
    v = v.replace("private val styled = WeakHashMap<View, Boolean>()",
                  "private val styled = WeakHashMap<View, Int>()\n    private val baseTextSizesSp = WeakHashMap<View, Float>()\n    private val basePaddings = WeakHashMap<View, IntArray>()", 1)
    v = v.replace("if (styled[view] != true) {\n            styled[view] = true",
                  "val themeSignature = theme.hashCode()\n        if (styled[view] != themeSignature) {\n            styled[view] = themeSignature", 1)
    # Update existing TextInputLayout wrappers when a live profile changes.
    branch = '''            when (view) {
                is EditText -> {'''
    wrapper_branch = '''            when (view) {
                is TextInputLayout -> {
                    view.boxBackgroundMode = if (theme.inputStyle == "outlined") TextInputLayout.BOX_BACKGROUND_OUTLINE else TextInputLayout.BOX_BACKGROUND_FILLED
                    view.setBoxBackgroundColor(BulutThemeColors.int(if (theme.inputStyle == "filled") theme.surfaceAlt else theme.surface))
                    val radius = px(theme.inputRadiusDp).toFloat()
                    view.setBoxCornerRadii(radius, radius, radius, radius)
                    view.setBoxStrokeColorStateList(ColorStateList(
                        arrayOf(intArrayOf(android.R.attr.state_focused), intArrayOf()),
                        intArrayOf(BulutThemeColors.int(theme.accent), BulutThemeColors.int(theme.outline))
                    ))
                    view.setDefaultHintTextColor(ColorStateList.valueOf(BulutThemeColors.int(theme.textSecondary)))
                    view.setEndIconTintList(ColorStateList.valueOf(BulutThemeColors.int(theme.accent)))
                }
                is EditText -> {'''
    if branch not in v:
        raise SystemExit("Theme Studio finish: shared input styling branch missing")
    v = v.replace(branch, wrapper_branch, 1)
    # Inputs use their own radius token.
    v = v.replace("cornerRadius = px(theme.buttonRadiusDp.coerceAtMost(20)).toFloat()",
                  "cornerRadius = px(theme.inputRadiusDp).toFloat()", 1)
    # Button sizing/elevation are driven by the actual profile controls.
    v = v.replace("view.textSize = 14f * theme.textScale",
                  "view.textSize = theme.buttonTextSizeSp * theme.textScale", 1)
    v = v.replace("view.minHeight = px(theme.buttonHeightDp)",
                  "view.minHeight = px(theme.buttonHeightDp)\n                    view.elevation = px(theme.buttonElevationDp).toFloat()", 1)
    # Preserve original text sizes and scale from that stable base on every profile change.
    old_text = "view.textSize = view.textSize / activity.resources.displayMetrics.scaledDensity * theme.textScale"
    new_text = """val baseSize = baseTextSizesSp[view] ?: (view.textSize / activity.resources.displayMetrics.scaledDensity).also { baseTextSizesSp[view] = it }
                    view.textSize = baseSize * theme.textScale"""
    if old_text not in v:
        raise SystemExit("Theme Studio finish: TextView scale anchor missing")
    v = v.replace(old_text, new_text, 1)
    # Apply icon family and dimensions to views created by BulutThemeComponents.icon().
    icon_branch = '''                is TextView -> {
                    view.setTextColor(BulutThemeColors.int(theme.text))'''
    icon_replacement = '''                is TextView -> {
                    if (view.tag == "bulut-theme-icon") {
                        view.setTextColor(BulutThemeColors.int(theme.accent))
                        view.textSize = theme.iconGlyphSizeSp.toFloat()
                        view.minimumWidth = px(theme.iconSizeDp)
                        view.minimumHeight = px(theme.iconSizeDp)
                        view.background = GradientDrawable().apply {
                            when (theme.iconStyle) {
                                "filled" -> { setColor(BulutThemeColors.int(theme.primary)); setStroke(px(1), BulutThemeColors.int(theme.primary)) }
                                "duotone" -> { setColor(BulutThemeColors.int(theme.surfaceAlt)); setStroke(px(2), BulutThemeColors.int(theme.accent)) }
                                "rounded" -> { setColor(BulutThemeColors.int(theme.surfaceAlt)); setStroke(px(1), BulutThemeColors.int(theme.outline)); cornerRadius = px(theme.iconSizeDp / 4).toFloat() }
                                "sharp" -> { setColor(BulutThemeColors.int(theme.surfaceAlt)); setStroke(px(1), BulutThemeColors.int(theme.outline)) }
                                else -> { setColor(BulutThemeColors.int(theme.background)); setStroke(px(1), BulutThemeColors.int(theme.primary)); cornerRadius = px(8).toFloat() }
                            }
                        }
                    } else {
                    view.setTextColor(BulutThemeColors.int(theme.text))'''
    if icon_branch not in v:
        raise SystemExit("Theme Studio finish: TextView styling branch missing")
    v = v.replace(icon_branch, icon_replacement, 1)
    close_text_branch = '''                    if (view.isClickable && view.background != null) view.background = buttonShape()
                }
                else -> {'''
    close_replacement = '''                    if (view.isClickable && view.background != null) view.background = buttonShape()
                    }
                }
                else -> {'''
    if close_text_branch not in v:
        raise SystemExit("Theme Studio finish: TextView styling branch terminator missing")
    v = v.replace(close_text_branch, close_replacement, 1)
    # Menu dimensions and shape now use the corresponding menu controls.
    v = v.replace('''cornerRadius = px(when (theme.menuStyle) { "pill" -> 28; "compact" -> 6; "cards" -> 14; else -> 9 }).toFloat()''',
                  '''cornerRadius = px(theme.menuRadiusDp).toFloat()
                                    view.minimumHeight = px(theme.menuItemHeightDp)''', 1)
    # Cards honor their padding token while preserving each view's original layout spacing.
    card_anchor = '''                                    view.elevation = if (theme.cardStyle == "elevated") px(4).toFloat() else 0f'''
    card_repl = card_anchor + '''
                                    if (view is LinearLayout && !view.isClickable) {
                                        val base = basePaddings[view] ?: intArrayOf(view.paddingLeft, view.paddingTop, view.paddingRight, view.paddingBottom).also { basePaddings[view] = it }
                                        val delta = px(theme.cardPaddingDp - 16)
                                        view.setPadding((base[0] + delta).coerceAtLeast(0), (base[1] + delta).coerceAtLeast(0),
                                            (base[2] + delta).coerceAtLeast(0), (base[3] + delta).coerceAtLeast(0))
                                    }'''
    if card_anchor not in v:
        raise SystemExit("Theme Studio finish: card styling anchor missing")
    v = v.replace(card_anchor, card_repl, 1)
    v += "\n// BULUT_THEME_LIVE_TOKEN_APPLICATION_V1\n"
    visual.write_text(v, encoding="utf-8")

# Add an editable HEX field beside the visual palette; selecting a swatch updates it on rerender.
u = ui.read_text(encoding="utf-8")
if "BULUT_THEME_HEX_FIELD_V1" not in u:
    anchor = '''            addView(BulutThemeComponents.label(this@ThemeStudioActivity, label, 13f, true, profile))
            addView(action("Renk seç  ·  $current", profile) {'''
    repl = '''            addView(BulutThemeComponents.label(this@ThemeStudioActivity, label, 13f, true, profile))
            val hexField = EditText(this@ThemeStudioActivity).apply {
                setSingleLine(true); hint = "#RRGGBB"; setText(current)
                setTextColor(BulutThemeColors.int(profile.text))
                setHintTextColor(BulutThemeColors.int(profile.textSecondary))
            }
            addView(hexField, matchWrap())
            addView(action("HEX rengini uygula", profile) {
                runCatching {
                    val selected = BulutThemeColors.normalise(hexField.text.toString())
                    apply(selected); persistDraft(); render()
                }.onFailure { hexField.error = "Geçerli HEX renk kodu gir (ör. #3D8BFF)." }
            }, matchWrap())
            addView(action("Renk paletini aç  ·  $current", profile) {'''
    if anchor not in u:
        raise SystemExit("Theme Studio finish: color-role editor anchor missing")
    u = u.replace(anchor, repl, 1)
    u += "\n// BULUT_THEME_HEX_FIELD_V1\n"
    ui.write_text(u, encoding="utf-8")

print("Theme Studio finish patch applied: true third navigation tab, editable HEX + visual palette, live global token application.")
