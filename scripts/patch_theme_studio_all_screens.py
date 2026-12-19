#!/usr/bin/env python3
"""Apply the approved Theme Studio profile consistently to every app Activity screen.

Visual-only pass: styles existing view trees and system bars. It does not change camera
actions, navigation listeners, QR decoding, networking, playback, recording or camera engines.
"""
from pathlib import Path
import re

ROOT = Path("source/bulutkamera-work/app/src/main")
JAVA = ROOT / "java/com/bulut/kamera"
manifest = ROOT / "AndroidManifest.xml"
visual = JAVA / "BulutVisualSystem.kt"
if not manifest.exists() or not visual.exists():
    raise SystemExit("All-screen theme pass: Android manifest or BulutVisualSystem.kt missing")

marker = "BULUT_THEME_ALL_SCREENS_V1"
s = visual.read_text(encoding="utf-8")
if marker not in s:
    old = '''    fun apply(activity: Activity) {
        activity.window.statusBarColor = BulutDesignTokens.COLOR_BACKGROUND
        activity.window.navigationBarColor = BulutDesignTokens.COLOR_BACKGROUND
        activity.window.decorView.systemUiVisibility = activity.window.decorView.systemUiVisibility and
            View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR.inv() and View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR.inv()
        val decor = activity.window.decorView
        if (attached[activity] != true) {
            attached[activity] = true
            decor.viewTreeObserver.addOnGlobalLayoutListener { wrapTextInputs(activity, decor); styleTree(activity, decor) }
        }
        wrapTextInputs(activity, decor)
        styleTree(activity, decor)
    }
'''
    new = '''    fun apply(activity: Activity) {
        val theme = BulutThemeStore.active(activity)
        BulutThemeComponents.applySystemBars(activity, theme)
        activity.findViewById<ViewGroup>(android.R.id.content)?.getChildAt(0)?.tag = "bulut-main-screen"
        val decor = activity.window.decorView
        if (attached[activity] != true) {
            attached[activity] = true
            decor.viewTreeObserver.addOnGlobalLayoutListener {
                val currentTheme = BulutThemeStore.active(activity)
                wrapTextInputs(activity, decor, currentTheme)
                styleTree(activity, decor, currentTheme)
            }
        }
        wrapTextInputs(activity, decor, theme)
        styleTree(activity, decor, theme)
    }
'''
    if old not in s:
        raise SystemExit("All-screen theme pass: apply() block did not match expected source")
    s = s.replace(old, new, 1)
    s = s.replace("import android.widget.ProgressBar\n", "import android.widget.ProgressBar\nimport android.widget.Spinner\n", 1)
    s = s.replace("    fun applyTo(activity: Activity, root: View) {\n", "    fun refresh(activity: Activity) {\n        // Reapply after returning from Theme Studio once a new profile has been approved.\n        styled.clear()\n        apply(activity)\n    }\n\n    fun applyTo(activity: Activity, root: View) {\n", 1)
    s = s.replace('''        wrapTextInputs(activity, root)
        styleTree(activity, root)
''', '''        val theme = BulutThemeStore.active(activity)
        wrapTextInputs(activity, root, theme)
        styleTree(activity, root, theme)
''', 1)
    s = s.replace('''    private fun wrapTextInputs(activity: Activity, view: View) {
''', '''    private fun wrapTextInputs(activity: Activity, view: View, theme: BulutThemeProfile) {
''', 1)
    s = s.replace('''                    boxBackgroundMode = TextInputLayout.BOX_BACKGROUND_FILLED
                    setBoxBackgroundColor(BulutDesignTokens.COLOR_SURFACE)
                    setBoxCornerRadii(dp(activity, BulutDesignTokens.DP_12.toFloat()), dp(activity, BulutDesignTokens.DP_12.toFloat()), dp(activity, BulutDesignTokens.DP_12.toFloat()), dp(activity, BulutDesignTokens.DP_12.toFloat()))
                    setBoxStrokeColorStateList(ColorStateList(
                        arrayOf(intArrayOf(android.R.attr.state_focused), intArrayOf()),
                        intArrayOf(BulutDesignTokens.COLOR_ACCENT, BulutDesignTokens.COLOR_OUTLINE)
                    ))
                    setDefaultHintTextColor(ColorStateList.valueOf(BulutDesignTokens.COLOR_ON_SURFACE_VARIANT))
''', '''                    boxBackgroundMode = if (theme.inputStyle == "outlined") TextInputLayout.BOX_BACKGROUND_OUTLINE else TextInputLayout.BOX_BACKGROUND_FILLED
                    setBoxBackgroundColor(BulutThemeColors.int(if (theme.inputStyle == "filled") theme.surfaceAlt else theme.surface))
                    val radius = dp(activity, theme.buttonRadiusDp.coerceAtMost(20).toFloat())
                    setBoxCornerRadii(radius, radius, radius, radius)
                    setBoxStrokeColorStateList(ColorStateList(
                        arrayOf(intArrayOf(android.R.attr.state_focused), intArrayOf()),
                        intArrayOf(BulutThemeColors.int(theme.accent), BulutThemeColors.int(theme.outline))
                    ))
                    setDefaultHintTextColor(ColorStateList.valueOf(BulutThemeColors.int(theme.textSecondary)))
''', 1)
    s = s.replace('''                    wrapper.setEndIconTintList(ColorStateList.valueOf(BulutDesignTokens.COLOR_ACCENT))
''', '''                    wrapper.setEndIconTintList(ColorStateList.valueOf(BulutThemeColors.int(theme.accent)))
''', 1)
    s = s.replace('''                wrapTextInputs(activity, child)
''', '''                wrapTextInputs(activity, child, theme)
''', 1)
    s = s.replace('''    private fun styleTree(activity: Activity, view: View) {
''', '''    private fun styleTree(activity: Activity, view: View, theme: BulutThemeProfile) {
''', 1)
    start = s.index('    private fun styleTree(activity: Activity, view: View, theme: BulutThemeProfile) {')
    end = s.index('\n    private fun containsVideoSurface', start)
    replacement = '''    private fun styleTree(activity: Activity, view: View, theme: BulutThemeProfile) {
        if (view.tag == "bulut-video-overlay" || (view !is TextView && (view.background as? GradientDrawable)?.shape == GradientDrawable.OVAL)) return
        if (view.tag == "bulut-main-screen") {
            view.background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(BulutThemeColors.int(theme.backgroundGradientStart.ifBlank { theme.background }),
                    BulutThemeColors.int(theme.backgroundGradientEnd.ifBlank { theme.background })))
        }
        if (view.tag == "bulut-main-nav-bar") {
            val navDensity = activity.resources.displayMetrics.density
            view.background = GradientDrawable().apply {
                cornerRadius = (theme.buttonHeightDp * navDensity / 2f)
                setColor(BulutThemeColors.int(theme.surfaceAlt))
                setStroke((navDensity).toInt().coerceAtLeast(1), BulutThemeColors.int(theme.outline))
            }
        }
        if (styled[view] != true) {
            styled[view] = true
            val density = activity.resources.displayMetrics.density
            fun px(value: Int) = (value * density).toInt().coerceAtLeast(1)
            fun buttonShape(): GradientDrawable = GradientDrawable().apply {
                cornerRadius = px(when (theme.buttonShape) {
                    "pill" -> theme.buttonHeightDp / 2
                    "square" -> 0
                    else -> theme.buttonRadiusDp
                }).toFloat()
                when (theme.buttonStyle) {
                    "outline" -> { setColor(BulutThemeColors.int(theme.background)); setStroke(px(1), BulutThemeColors.int(theme.primary)) }
                    "glass" -> { setColor(android.graphics.Color.argb((theme.surfaceAlpha.coerceIn(0f, 1f) * 255f).toInt(), android.graphics.Color.red(BulutThemeColors.int(theme.surface)), android.graphics.Color.green(BulutThemeColors.int(theme.surface)), android.graphics.Color.blue(BulutThemeColors.int(theme.surface)))); setStroke(px(1), BulutThemeColors.int(theme.outline)) }
                    "gradient" -> setColors(intArrayOf(BulutThemeColors.int(theme.primary), BulutThemeColors.int(theme.accent)))
                    "soft" -> setColor(BulutThemeColors.int(theme.surfaceAlt))
                    else -> setColor(BulutThemeColors.int(theme.primary))
                }
            }
            when (view) {
                is EditText -> {
                    view.setTextColor(BulutThemeColors.int(theme.text))
                    view.setHintTextColor(BulutThemeColors.int(theme.textSecondary))
                    if (view.parent is TextInputLayout) {
                        view.background = null
                        view.backgroundTintList = null
                    } else {
                        if (theme.inputStyle == "underline") {
                            view.background = android.graphics.drawable.LayerDrawable(arrayOf(
                                android.graphics.drawable.ColorDrawable(android.graphics.Color.TRANSPARENT),
                                android.graphics.drawable.ColorDrawable(BulutThemeColors.int(theme.outline))
                            )).apply { setLayerInset(1, 0, px(42), 0, 0) }
                        } else {
                            view.background = GradientDrawable().apply {
                                cornerRadius = px(theme.buttonRadiusDp.coerceAtMost(20)).toFloat()
                                when (theme.inputStyle) {
                                    "filled" -> setColor(BulutThemeColors.int(theme.surfaceAlt))
                                    "minimal" -> { setColor(BulutThemeColors.int(theme.background)); setStroke(px(1), BulutThemeColors.int(theme.background)) }
                                    "soft" -> { setColor(BulutThemeColors.int(theme.surface)); setStroke(px(1), BulutThemeColors.int(theme.surfaceAlt)) }
                                    else -> { setColor(BulutThemeColors.int(theme.surface)); setStroke(px(1), BulutThemeColors.int(theme.outline)) }
                                }
                            }
                        }
                        view.backgroundTintList = null
                    }
                }
                is CheckBox -> {
                    view.setTextColor(BulutThemeColors.int(theme.text))
                    view.buttonTintList = ColorStateList.valueOf(BulutThemeColors.int(theme.primary))
                }
                is CompoundButton -> {
                    view.setTextColor(BulutThemeColors.int(theme.text))
                    view.buttonTintList = ColorStateList.valueOf(BulutThemeColors.int(theme.primary))
                }
                is ProgressBar -> {
                    view.indeterminateTintList = ColorStateList.valueOf(BulutThemeColors.int(theme.accent))
                    view.progressTintList = ColorStateList.valueOf(BulutThemeColors.int(theme.primary))
                    view.progressBackgroundTintList = ColorStateList.valueOf(BulutThemeColors.int(theme.surfaceAlt))
                }
                is Spinner -> {
                    view.background = GradientDrawable().apply {
                        cornerRadius = px(theme.buttonRadiusDp.coerceAtMost(20)).toFloat()
                        when (theme.inputStyle) {
                            "filled" -> setColor(BulutThemeColors.int(theme.surfaceAlt))
                            "minimal" -> { setColor(BulutThemeColors.int(theme.background)); setStroke(px(1), BulutThemeColors.int(theme.background)) }
                            "soft" -> { setColor(BulutThemeColors.int(theme.surface)); setStroke(px(1), BulutThemeColors.int(theme.surfaceAlt)) }
                            else -> { setColor(BulutThemeColors.int(theme.surface)); setStroke(px(1), BulutThemeColors.int(theme.outline)) }
                        }
                    }
                }
                is Button -> {
                    view.setTextColor(BulutThemeColors.int(if (theme.buttonStyle == "outline") theme.primary else theme.text))
                    view.textSize = 14f * theme.textScale
                    view.typeface = android.graphics.Typeface.create(theme.fontFamily,
                        if (theme.fontWeight == "bold") android.graphics.Typeface.BOLD else android.graphics.Typeface.NORMAL)
                    view.background = buttonShape()
                    view.minHeight = px(theme.buttonHeightDp)
                    view.isAllCaps = false
                    view.stateListAnimator = null
                }
                is TextView -> {
                    val isAddCameraFab = view.tag == "bulut-add-camera-fab" ||
                        (view.text.toString().trim() == "+" && (view.background as? GradientDrawable)?.shape == GradientDrawable.OVAL)
                    if (isAddCameraFab) {
                        view.setTextColor(BulutThemeColors.int(theme.primary))
                        view.background = GradientDrawable().apply {
                            shape = GradientDrawable.OVAL
                            setColor(BulutThemeColors.int(theme.text))
                            setStroke(px(1), BulutThemeColors.int(theme.outline))
                        }
                    } else {
                        view.setTextColor(BulutThemeColors.int(theme.text))
                        view.textSize = view.textSize / activity.resources.displayMetrics.scaledDensity * theme.textScale
                        view.typeface = android.graphics.Typeface.create(theme.fontFamily,
                            if (theme.fontWeight == "bold") android.graphics.Typeface.BOLD else android.graphics.Typeface.NORMAL)
                        val statusText = view.text?.toString().orEmpty()
                        if (statusText.contains("çevrimdışı", ignoreCase = true) || statusText.contains("offline", ignoreCase = true)) {
                            val dot = GradientDrawable().apply {
                                shape = GradientDrawable.OVAL
                                setColor(BulutThemeColors.int(theme.danger))
                                setSize(px(7), px(7))
                            }
                            view.setCompoundDrawables(dot, null, null, null)
                            view.compoundDrawablePadding = px(6)
                        }
                        if (view.isClickable && view.background != null) view.background = buttonShape()
                    }
                }
                else -> {
                    if ((view !is android.view.TextureView && view !is android.view.SurfaceView) || view.tag == "bulut-main-screen") {
                        when (val bg = view.background) {
                            is GradientDrawable -> {
                                val isMenuRow = view is LinearLayout && view.isClickable && view.childCount in 1..2 &&
                                    (view.parent as? LinearLayout)?.orientation == LinearLayout.VERTICAL
                                if (isMenuRow) {
                                    view.background = GradientDrawable().apply {
                                        cornerRadius = px(when (theme.menuStyle) { "pill" -> 28; "compact" -> 6; "cards" -> 14; else -> 9 }).toFloat()
                                        when (theme.menuStyle) {
                                            "cards" -> { setColor(android.graphics.Color.argb((theme.surfaceAlpha.coerceIn(0f, 1f) * 255f).toInt(), android.graphics.Color.red(BulutThemeColors.int(theme.surface)), android.graphics.Color.green(BulutThemeColors.int(theme.surface)), android.graphics.Color.blue(BulutThemeColors.int(theme.surface)))); setStroke(px(1), BulutThemeColors.int(theme.outline)) }
                                            "pill" -> { setColor(android.graphics.Color.argb((theme.surfaceAlpha.coerceIn(0f, 1f) * 255f).toInt(), android.graphics.Color.red(BulutThemeColors.int(theme.surfaceAlt)), android.graphics.Color.green(BulutThemeColors.int(theme.surfaceAlt)), android.graphics.Color.blue(BulutThemeColors.int(theme.surfaceAlt)))); setStroke(px(1), BulutThemeColors.int(theme.outline)) }
                                            "compact" -> setColor(BulutThemeColors.int(theme.background))
                                            else -> { setColor(BulutThemeColors.int(theme.surfaceAlt)); setStroke(px(1), BulutThemeColors.int(theme.outline)) }
                                        }
                                    }
                                } else if (view.tag == "bulut-nav" || view.tag == "bulut-main-nav-bar") {
                                    view.background = GradientDrawable().apply {
                                        cornerRadius = px(theme.buttonHeightDp / 2).toFloat()
                                        setColor(BulutThemeColors.int(theme.surfaceAlt))
                                        setStroke(px(1), BulutThemeColors.int(theme.outline))
                                    }
                                } else if (view.tag == "bulut-nav-active") {
                                    view.background = GradientDrawable().apply {
                                        setColor(BulutThemeColors.int(theme.primary))
                                        cornerRadius = px(theme.buttonRadiusDp).toFloat()
                                        setStroke(px(1), BulutThemeColors.int(theme.accent))
                                    }
                                } else if (view.tag != "bulut-nav" && view.tag != "bulut-main-nav-bar" && view.tag != "bulut-main-screen") {
                                    view.background = GradientDrawable().apply {
                                        cornerRadius = px(theme.cardRadiusDp).toFloat()
                                        when (theme.cardStyle) {
                                            "outlined" -> { setColor(BulutThemeColors.int(theme.background)); setStroke(px(1), BulutThemeColors.int(theme.outline)) }
                                            "glass" -> { setColor(android.graphics.Color.argb((theme.surfaceAlpha.coerceIn(0f, 1f) * 255f).toInt(), android.graphics.Color.red(BulutThemeColors.int(theme.surface)), android.graphics.Color.green(BulutThemeColors.int(theme.surface)), android.graphics.Color.blue(BulutThemeColors.int(theme.surface)))); setStroke(px(1), BulutThemeColors.int(theme.outline)) }
                                            "soft" -> setColor(BulutThemeColors.int(theme.surfaceAlt))
                                            else -> setColor(BulutThemeColors.int(theme.surface))
                                        }
                                    }
                                    view.elevation = if (theme.cardStyle == "elevated") px(4).toFloat() else 0f
                                }
                            }
                            is ColorDrawable -> {
                                if (view.tag == "bulut-main-screen" || Color.luminance(bg.color) < 0.32f) {
                                    view.setBackgroundColor(BulutThemeColors.int(theme.background))
                                }
                            }
                        }
                    }
                }
            }
        }
        if (view is ViewGroup) {
            for (i in 0 until view.childCount) styleTree(activity, view.getChildAt(i), theme)
        }
    }
'''
    s = s[:start] + replacement + s[end:]
    s += "\n// " + marker + "\n"
    visual.write_text(s, encoding="utf-8")

recording = JAVA / "RecordingLibraryActivity.kt"
r = recording.read_text(encoding="utf-8")
old = '''    override fun onContentChanged() {
        super.onContentChanged()
        BulutThemeComponents.applySystemBars(this)
    }
'''
new = '''    override fun onContentChanged() {
        super.onContentChanged()
        BulutVisualSystem.apply(this)
    }
'''
if old in r:
    r = r.replace(old, new, 1)
elif "BULUT_THEME_ALL_SCREENS_RECORDING_V1" not in r:
    raise SystemExit("All-screen theme pass: RecordingLibraryActivity onContentChanged anchor missing")
if "BULUT_THEME_ALL_SCREENS_RECORDING_V1" not in r:
    r += "\n// BULUT_THEME_ALL_SCREENS_RECORDING_V1\n"
recording.write_text(r, encoding="utf-8")

studio = JAVA / "ThemeStudioActivity.kt"
t = studio.read_text(encoding="utf-8")
old = '''        setContentView(scroll)
'''
new = '''        setContentView(scroll)
        scroll.background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, intArrayOf(
            BulutThemeColors.int(profile.backgroundGradientStart.ifBlank { profile.background }),
            BulutThemeColors.int(profile.backgroundGradientEnd.ifBlank { profile.background })
        ))
        BulutThemeComponents.applySystemBars(this, profile)
'''
if old in t and "BULUT_THEME_ALL_SCREENS_STUDIO_V1" not in t:
    t = t.replace(old, new, 1)
elif "BULUT_THEME_ALL_SCREENS_STUDIO_V1" not in t:
    raise SystemExit("All-screen theme pass: ThemeStudioActivity render anchor missing")
if "BULUT_THEME_ALL_SCREENS_STUDIO_V1" not in t:
    t += "\n// BULUT_THEME_ALL_SCREENS_STUDIO_V1\n"
studio.write_text(t, encoding="utf-8")

manifest_text = manifest.read_text(encoding="utf-8")
activity_names = re.findall(r'<activity[^>]+android:name="\.([A-Za-z0-9_]+)"', manifest_text)
expected = {"MainActivity", "ThemeStudioActivity", "BulutQrCaptureActivity", "CameraBackupActivity",
            "RecordingLibraryActivity", "RtspDiagnosticsActivity", "OnvifPtzActivity"}
missing = expected - set(activity_names)
if missing:
    raise SystemExit("All-screen theme pass: manifest is missing expected Activities: " + ", ".join(sorted(missing)))
main_path = JAVA / "MainActivity.kt"
main_text = main_path.read_text(encoding="utf-8")
if "BulutVisualSystem.refresh(this)" not in main_text:
    anchor = "    override fun onResume() {\n        super.onResume()\n"
    if main_text.count(anchor) != 1:
        raise SystemExit("All-screen theme pass: MainActivity onResume anchor missing or ambiguous")
    main_text = main_text.replace(anchor, anchor + "        BulutVisualSystem.refresh(this)\n", 1)
    main_path.write_text(main_text, encoding="utf-8")
if "BulutVisualSystem.apply(this)" not in main_text:
    raise SystemExit("All-screen theme pass: MainActivity has no shared theme traversal")
if "BulutVisualSystem.refresh(this)" not in main_text:
    raise SystemExit("All-screen theme pass: MainActivity does not refresh after Theme Studio approval")
for name in ("BulutQrCaptureActivity.kt", "CameraBackupActivity.kt", "OnvifPtzActivity.kt", "RtspDiagnosticsActivity.kt"):
    if "BulutVisualSystem.apply(this)" not in (JAVA / name).read_text(encoding="utf-8"):
        raise SystemExit(f"All-screen theme pass: {name} has no shared theme traversal")
print("All-screen Theme Studio integration applied: " + ", ".join(sorted(expected)))
print("Theme Studio remains draft-driven; camera engines, actions, navigation and playback are untouched.")
