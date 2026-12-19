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
            gravity = Gravity.CENTER'''
    if anchor not in s:
        raise SystemExit("Theme Studio finish: shared icon component anchor missing")
    s = s.replace(anchor, repl, 1)
    s = s.replace("textSize = 22f\n            setTextColor(BulutThemeColors.int(profile.accent))",
                  "textSize = profile.iconGlyphSizeSp.toFloat()\n            setTextColor(BulutThemeColors.int(profile.accent))", 1)
    s = s.replace("minimumWidth = dp(context, 44)\n            minimumHeight = dp(context, 44)",
                  "minimumWidth = dp(context, profile.iconSizeDp)\n            minimumHeight = dp(context, profile.iconSizeDp)", 1)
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



# Apply the selected motion preset to real interactive controls without replacing click listeners.
v = visual.read_text(encoding="utf-8")
if "BULUT_THEME_MOTION_APPLICATION_V1" not in v:
    motion_helper = '''            fun interactionAnimator(target: View): android.animation.StateListAnimator? {
                if (!theme.motionEnabled || theme.animationStyle == "none") return null
                val duration = theme.animationDurationMs.coerceIn(80, 600).toLong()
                val fade = theme.animationStyle == "fade"
                val pressedValue = if (fade) 0.82f else if (theme.animationStyle == "spring") 0.96f else 0.985f
                fun animator(value: Float): android.animation.AnimatorSet =
                    android.animation.AnimatorSet().apply {
                        val property = if (fade) View.ALPHA else View.SCALE_X
                        val first = android.animation.ObjectAnimator.ofFloat(target, property, value)
                        val second = if (fade) null else android.animation.ObjectAnimator.ofFloat(target, View.SCALE_Y, value)
                        if (second == null) playTogether(first) else playTogether(first, second)
                        this.duration = duration
                        interpolator = if (theme.animationStyle == "spring")
                            android.view.animation.OvershootInterpolator(1.2f)
                        else android.view.animation.AccelerateDecelerateInterpolator()
                    }
                return android.animation.StateListAnimator().apply {
                    addState(intArrayOf(android.R.attr.state_pressed), animator(pressedValue))
                    addState(intArrayOf(), animator(1f))
                }
            }
'''
    helper_anchor = '''            when (view) {
                is TextInputLayout -> {'''
    if helper_anchor not in v:
        raise SystemExit("Theme Studio finish: motion animator insertion anchor missing")
    v = v.replace(helper_anchor, motion_helper + helper_anchor, 1)
    if "view.stateListAnimator = null" not in v:
        raise SystemExit("Theme Studio finish: button animator anchor missing")
    v = v.replace("view.stateListAnimator = null", "view.stateListAnimator = interactionAnimator(view)", 1)
    text_click = "if (view.isClickable && view.background != null) view.background = buttonShape()"
    if text_click not in v:
        raise SystemExit("Theme Studio finish: clickable text animation anchor missing")
    v = v.replace(text_click, text_click + "\n                    if (view.isClickable) view.stateListAnimator = interactionAnimator(view)", 1)
    v += "\n// BULUT_THEME_MOTION_APPLICATION_V1\n"
    visual.write_text(v, encoding="utf-8")


# Apply density and disabled-state tokens to the real shared view tree.
v = visual.read_text(encoding="utf-8")
if "BULUT_THEME_DENSITY_AND_STATES_V1" not in v:
    v = v.replace('''            fun px(value: Int) = (value * density).toInt().coerceAtLeast(1)
            fun buttonShape(): GradientDrawable''',
'''            fun px(value: Int) = (value * density).toInt().coerceAtLeast(1)
            val densityScale = when (theme.screenDensity) { "compact" -> 0.88f; "spacious" -> 1.12f; else -> 1f }
            fun scaled(value: Int) = px((value * densityScale).toInt())
            fun applyComponentState(target: View) {
                target.alpha = if (target.isEnabled) 1f else when (theme.componentStateStyle) {
                    "minimal" -> 0.48f
                    "high-contrast" -> 0.82f
                    else -> 0.62f
                }
            }
            fun buttonShape(): GradientDrawable''', 1)
    v = v.replace("view.minHeight = px(theme.buttonHeightDp)", "view.minHeight = scaled(theme.buttonHeightDp)", 1)
    v = v.replace("view.minimumHeight = px(theme.menuItemHeightDp)", "view.minimumHeight = scaled(theme.menuItemHeightDp)", 1)
    v = v.replace("val delta = px(theme.cardPaddingDp - 16)", "val delta = px(((theme.cardPaddingDp - 16) * densityScale).toInt())", 1)
    v = v.replace("view.stateListAnimator = interactionAnimator(view)", "view.stateListAnimator = interactionAnimator(view)\n                    applyComponentState(view)", 1)
    v = v.replace("if (view.isClickable) view.stateListAnimator = interactionAnimator(view)", "if (view.isClickable) view.stateListAnimator = interactionAnimator(view)\n                    applyComponentState(view)", 1)
    v = v.replace("view.buttonTintList = ColorStateList.valueOf(BulutThemeColors.int(theme.primary))\n                }\n                is CompoundButton", "view.buttonTintList = ColorStateList.valueOf(BulutThemeColors.int(theme.primary))\n                    applyComponentState(view)\n                }\n                is CompoundButton", 1)
    v = v.replace("view.buttonTintList = ColorStateList.valueOf(BulutThemeColors.int(theme.primary))\n                }\n                is ProgressBar", "view.buttonTintList = ColorStateList.valueOf(BulutThemeColors.int(theme.primary))\n                    applyComponentState(view)\n                }\n                is ProgressBar", 1)
    v += "\n// BULUT_THEME_DENSITY_AND_STATES_V1\n"
    visual.write_text(v, encoding="utf-8")

# Make the four navigation choices real layouts on MainActivity, while preserving the same actions.
m = main.read_text(encoding="utf-8")
if "BULUT_THEME_NAV_LAYOUT_MODES_V1" not in m:
    prop_anchor = "    private lateinit var mainNavBar: LinearLayout\n"
    if prop_anchor not in m:
        raise SystemExit("Theme Studio finish: main navigation property anchor missing")
    m = m.replace(prop_anchor, prop_anchor + "    private var appliedThemeNavigationStyle: String? = null\n", 1)
    nav_padding = '''                setPadding((BulutDesignTokens.DP_25*density).toInt(),(BulutDesignTokens.DP_6*density).toInt(),(BulutDesignTokens.DP_25*density).toInt(),(BulutDesignTokens.DP_5*density).toInt())'''
    nav_padding_new = '''                val verticalMode = activeSettingsTheme.navigationStyle == "rail" || activeSettingsTheme.navigationStyle == "drawer"
                if (verticalMode) setPadding((4*density).toInt(),(12*density).toInt(),(4*density).toInt(),(12*density).toInt())
                else setPadding((BulutDesignTokens.DP_25*density).toInt(),(BulutDesignTokens.DP_6*density).toInt(),(BulutDesignTokens.DP_25*density).toInt(),(BulutDesignTokens.DP_5*density).toInt())'''
    if nav_padding not in m:
        raise SystemExit("Theme Studio finish: nav item spacing anchor missing")
    m = m.replace(nav_padding, nav_padding_new, 1)
    old_nav = '''        mainNavBar.addView(homeNav,LinearLayout.LayoutParams(0,-1,1f))
        mainNavBar.addView(settingsNav,LinearLayout.LayoutParams(0,-1,1f))
        val studioNav = navItem("✦","Studio",false) {
            startActivity(Intent(this@MainActivity, ThemeStudioActivity::class.java))
        }.apply { contentDescription = "Tema Stüdyosu" }
        studioNav.tag = "bulut-nav"
        mainNavBar.addView(studioNav,LinearLayout.LayoutParams(0,-1,1f))
        screen.addView(mainNavBar,FrameLayout.LayoutParams((300*density).toInt(),(BulutDesignTokens.DP_66*density).toInt(),android.view.Gravity.BOTTOM or android.view.Gravity.CENTER_HORIZONTAL).apply {
            bottomMargin=(BulutDesignTokens.DP_14*density).toInt()
        })
        // Keep the + action above the floating navigation bar.
        val fabParams = fab.layoutParams as FrameLayout.LayoutParams
        fabParams.bottomMargin=(BulutDesignTokens.DP_100*density).toInt(); fab.layoutParams=fabParams'''
    new_nav = '''        val navStyle = activeSettingsTheme.navigationStyle
        val verticalNav = navStyle == "rail" || navStyle == "drawer"
        mainNavBar.orientation = if (verticalNav) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
        val navItemParams = if (verticalNav) LinearLayout.LayoutParams(-1,0,1f) else LinearLayout.LayoutParams(0,-1,1f)
        mainNavBar.addView(homeNav,navItemParams)
        mainNavBar.addView(settingsNav,if (verticalNav) LinearLayout.LayoutParams(-1,0,1f) else LinearLayout.LayoutParams(0,-1,1f))
        val studioNav = navItem("✦","Studio",false) {
            if (navStyle == "drawer") mainNavBar.visibility = View.GONE
            startActivity(Intent(this@MainActivity, ThemeStudioActivity::class.java))
        }.apply { contentDescription = "Tema Stüdyosu" }
        studioNav.tag = "bulut-nav"
        mainNavBar.addView(studioNav,if (verticalNav) LinearLayout.LayoutParams(-1,0,1f) else LinearLayout.LayoutParams(0,-1,1f))
        fun setContentMargins(left: Int, top: Int, right: Int, bottom: Int) {
            listOf<View>(homeScroll, settingsPanel).forEach { child ->
                val params = child.layoutParams as? FrameLayout.LayoutParams ?: return@forEach
                params.leftMargin = left; params.topMargin = top; params.rightMargin = right; params.bottomMargin = bottom
                child.layoutParams = params
            }
        }
        when (navStyle) {
            "tabs" -> {
                setContentMargins((18*density).toInt(),(142*density).toInt(),(18*density).toInt(),(24*density).toInt())
                screen.addView(mainNavBar,FrameLayout.LayoutParams(-1,(64*density).toInt(),android.view.Gravity.TOP or android.view.Gravity.CENTER_HORIZONTAL).apply {
                    topMargin=(68*density).toInt(); leftMargin=(12*density).toInt(); rightMargin=(12*density).toInt()
                })
            }
            "rail" -> {
                setContentMargins((96*density).toInt(),(78*density).toInt(),(18*density).toInt(),(24*density).toInt())
                screen.addView(mainNavBar,FrameLayout.LayoutParams((72*density).toInt(),-1,android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL).apply {
                    topMargin=(78*density).toInt(); bottomMargin=(24*density).toInt(); leftMargin=(10*density).toInt()
                })
            }
            "drawer" -> {
                setContentMargins((18*density).toInt(),(78*density).toInt(),(18*density).toInt(),(24*density).toInt())
                mainNavBar.visibility = View.GONE
                screen.addView(mainNavBar,FrameLayout.LayoutParams((248*density).toInt(),-1,android.view.Gravity.START or android.view.Gravity.TOP).apply {
                    topMargin=(72*density).toInt(); bottomMargin=(16*density).toInt(); leftMargin=(8*density).toInt()
                })
                val drawerToggle = TextView(this).apply {
                    text = "☰"; textSize = 22f; gravity = android.view.Gravity.CENTER
                    setTextColor(BulutThemeColors.int(activeSettingsTheme.text))
                    contentDescription = "Gezinme menüsünü aç"
                    isClickable = true; isFocusable = true
                    background = GradientDrawable().apply { setColor(BulutThemeColors.int(activeSettingsTheme.surfaceAlt)); cornerRadius=(12*density) }
                    setOnClickListener {
                        val opening = mainNavBar.visibility != View.VISIBLE
                        mainNavBar.visibility = if (opening) View.VISIBLE else View.GONE
                        if (opening) mainNavBar.translationX = -(mainNavBar.width.toFloat()).also {
                            mainNavBar.animate().translationX(0f).alpha(1f).setDuration(180L).start()
                        } else mainNavBar.animate().translationX(-mainNavBar.width.toFloat()).alpha(0f).setDuration(140L).withEndAction {
                            mainNavBar.visibility = View.GONE
                        }.start()
                    }
                }
                screen.addView(drawerToggle,FrameLayout.LayoutParams((48*density).toInt(),(48*density).toInt(),android.view.Gravity.TOP or android.view.Gravity.START).apply {
                    topMargin=(16*density).toInt(); leftMargin=(16*density).toInt()
                })
            }
            else -> {
                setContentMargins((18*density).toInt(),(78*density).toInt(),(18*density).toInt(),(102*density).toInt())
                screen.addView(mainNavBar,FrameLayout.LayoutParams((300*density).toInt(),(BulutDesignTokens.DP_66*density).toInt(),android.view.Gravity.BOTTOM or android.view.Gravity.CENTER_HORIZONTAL).apply {
                    bottomMargin=(BulutDesignTokens.DP_14*density).toInt()
                })
            }
        }
        appliedThemeNavigationStyle = navStyle
        // Keep the + action above the navigation controls in every layout.
        val fabParams = fab.layoutParams as FrameLayout.LayoutParams
        fabParams.bottomMargin = if (navStyle == "bottom") (BulutDesignTokens.DP_100*density).toInt() else (24*density).toInt()
        fabParams.rightMargin = if (navStyle == "rail") (18*density).toInt() else fabParams.rightMargin
        fab.layoutParams = fabParams'''
    if old_nav not in m:
        raise SystemExit("Theme Studio finish: main navigation layout block missing")
    m = m.replace(old_nav, new_nav, 1)
    # Close an open drawer after selecting a destination.
    close_anchor = '''            fab.visibility=if(home) View.VISIBLE else View.GONE
        }'''
    if close_anchor not in m:
        raise SystemExit("Theme Studio finish: navigation selection closure anchor missing")
    m = m.replace(close_anchor, '''            fab.visibility=if(home) View.VISIBLE else View.GONE
            if (activeSettingsTheme.navigationStyle == "drawer") mainNavBar.visibility = View.GONE
        }''', 1)
    # Recreate only after returning from Studio if the newly approved navigation mode changed.
    resume_anchor = '''    override fun onResume() {
        super.onResume()
        BulutVisualSystem.refresh(this)'''
    resume_new = '''    override fun onResume() {
        super.onResume()
        val desiredNavigationStyle = BulutThemeStore.active(this).navigationStyle
        if (appliedThemeNavigationStyle != null && appliedThemeNavigationStyle != desiredNavigationStyle) {
            recreate()
            return
        }
        BulutVisualSystem.refresh(this)'''
    if resume_anchor not in m:
        raise SystemExit("Theme Studio finish: MainActivity onResume navigation refresh anchor missing")
    m = m.replace(resume_anchor, resume_new, 1)
    m += "\n// BULUT_THEME_NAV_LAYOUT_MODES_V1\n"
    main.write_text(m, encoding="utf-8")

# Persist multiple user-named custom profiles, independently from the active approved theme.
core_text = studio.read_text(encoding="utf-8")
if "BULUT_THEME_NAMED_PROFILES_V1" not in core_text:
    core_text = core_text.replace("import org.json.JSONObject", "import org.json.JSONObject\nimport org.json.JSONArray", 1)
    store_anchor = '''    fun hasApprovedTheme(context: Context): Boolean = approved(context) != null
}'''
    store_replacement = '''    private const val KEY_SAVED_PROFILES = "saved_named_profiles"
    fun savedProfiles(context: Context): List<BulutThemeProfile> {
        val raw = prefs(context).getString(KEY_SAVED_PROFILES, "[]") ?: "[]"
        val array = runCatching { JSONArray(raw) }.getOrNull() ?: return emptyList()
        return (0 until array.length()).mapNotNull { index ->
            runCatching { BulutThemeProfile.fromJson(array.getJSONObject(index).toString()) }.getOrNull()
        }
    }
    fun saveNamedProfile(context: Context, name: String, profile: BulutThemeProfile) {
        val clean = name.trim().take(40)
        require(clean.isNotBlank()) { "Tema adı boş olamaz." }
        val profiles = savedProfiles(context).filterNot { it.name.equals(clean, true) }.toMutableList()
        profiles.add(profile.copy(id = "custom-${System.currentTimeMillis()}", name = clean).validated())
        val array = JSONArray()
        profiles.forEach { array.put(JSONObject(it.toJson())) }
        prefs(context).edit().putString(KEY_SAVED_PROFILES, array.toString()).apply()
    }
    fun deleteNamedProfile(context: Context, name: String) {
        val array = JSONArray()
        savedProfiles(context).filterNot { it.name.equals(name, true) }.forEach { array.put(JSONObject(it.toJson())) }
        prefs(context).edit().putString(KEY_SAVED_PROFILES, array.toString()).apply()
    }
    fun hasApprovedTheme(context: Context): Boolean = approved(context) != null
}
// BULUT_THEME_NAMED_PROFILES_V1'''
    if store_anchor not in core_text:
        raise SystemExit("Theme Studio finish: profile-store insertion anchor missing")
    core_text = core_text.replace(store_anchor, store_replacement, 1)
    studio.write_text(core_text, encoding="utf-8")

u = ui.read_text(encoding="utf-8")
if "BULUT_THEME_NAMED_PROFILES_V1" not in u:
    section_anchor = '''            addSection("Hazır tasarım aileleri",'''
    section = '''            addSection("Kişisel tema koleksiyonu", "Kendi tasarımını isim vererek sakla; daha sonra yükle veya sil. Hazır temalar ve kişisel profiller birbirinden bağımsızdır.") {
                addView(action("Mevcut taslağı koleksiyona kaydet", profile) {
                    val nameInput = EditText(this@ThemeStudioActivity).apply {
                        hint = "Tema adı"; setSingleLine()
                        setTextColor(BulutThemeColors.int(profile.text))
                    }
                    android.app.AlertDialog.Builder(this@ThemeStudioActivity)
                        .setTitle("Kişisel temayı kaydet")
                        .setView(nameInput)
                        .setNegativeButton("Vazgeç", null)
                        .setPositiveButton("Kaydet") { _, _ ->
                            runCatching {
                                BulutThemeStore.saveNamedProfile(this@ThemeStudioActivity, nameInput.text.toString(), profile)
                                render()
                            }.onFailure { nameInput.error = it.message ?: "Tema kaydedilemedi." }
                        }.show()
                }, matchWrap())
                val saved = BulutThemeStore.savedProfiles(this@ThemeStudioActivity)
                if (saved.isEmpty()) {
                    addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Henüz kişisel tema kaydedilmedi.", 12f, false, profile))
                } else {
                    saved.forEach { savedProfile ->
                        val row = LinearLayout(this@ThemeStudioActivity).apply {
                            orientation = LinearLayout.VERTICAL
                            setPadding(0, dim(R.dimen.space_8), 0, dim(R.dimen.space_8))
                        }
                        row.addView(BulutThemeComponents.label(this@ThemeStudioActivity, savedProfile.name, 14f, true, profile))
                        val actions = LinearLayout(this@ThemeStudioActivity).apply { orientation = LinearLayout.HORIZONTAL }
                        actions.addView(action("Yükle", profile) {
                            profile = savedProfile
                            persistDraft()
                            render()
                        }, LinearLayout.LayoutParams(0, -2, 1f))
                        actions.addView(action("Sil", profile) {
                            BulutThemeStore.deleteNamedProfile(this@ThemeStudioActivity, savedProfile.name)
                            render()
                        }, LinearLayout.LayoutParams(0, -2, 1f))
                        row.addView(actions, matchWrap())
                        addView(row, matchWrap())
                    }
                }
            }
'''
    if section_anchor not in u:
        raise SystemExit("Theme Studio finish: custom-profile UI insertion anchor missing")
    u = u.replace(section_anchor, section + section_anchor, 1)
    u += "\n// BULUT_THEME_NAMED_PROFILES_V1\n"
    ui.write_text(u, encoding="utf-8")

print("Theme Studio finish patch applied: true third navigation tab, editable HEX + visual palette, live global token application.")
