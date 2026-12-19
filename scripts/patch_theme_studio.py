#!/usr/bin/env python3
"""Install the persistent, approval-gated theme foundation into the extracted Android app."""
from pathlib import Path

ROOT = Path("source/bulutkamera-work/app/src/main")
JAVA = ROOT / "java/com/bulut/kamera"
ASSETS = ROOT / "assets"
if not JAVA.exists():
    raise SystemExit("Theme Studio: extracted Android Kotlin package not found")

theme = r'''package com.bulut.kamera

import android.app.Activity
import android.content.Context
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.LayerDrawable
import android.graphics.drawable.ColorDrawable
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONObject

/**
 * User-selectable visual profile. Values are persisted independently from camera data and
 * camera engines. Add new visual controls here before exposing them in the Studio UI.
 */
data class BulutThemeProfile(
    val id: String = "bulut-default",
    val name: String = "Bulut Cam Mavi",
    val background: String = "#1565C0",
    val backgroundGradientStart: String = "#0B3D91",
    val backgroundGradientEnd: String = "#3FA2EE",
    val surface: String = "#2A7BD0",
    val surfaceAlt: String = "#0F2547",
    val surfaceAlpha: Float = 0.15f,
    val primary: String = "#2272E6",
    val accent: String = "#6EC1FF",
    val text: String = "#FFFFFF",
    val textSecondary: String = "#BFD6F5",
    val outline: String = "#5C9BE0",
    val success: String = "#3DDC84",
    val danger: String = "#FF5A5F",
    val buttonStyle: String = "glass",
    val buttonShape: String = "pill",
    val fontFamily: String = "sans-serif",
    val fontWeight: String = "normal",
    val textScale: Float = 1.0f,
    val cardStyle: String = "glass",
    val cardRadiusDp: Int = 28,
    val buttonRadiusDp: Int = 22,
    val buttonHeightDp: Int = 56,
    val iconStyle: String = "outline",
    val inputStyle: String = "underline",
    val menuStyle: String = "pill",
    val navigationStyle: String = "bottom",
    val screenDensity: String = "comfortable",
    val cameraGridColumns: Int = 2,
    val ptzControlStyle: String = "dpad",
    val ptzControlSizeDp: Int = 64,
    val ptzButtonRadiusDp: Int = 18,
    val ptzSpeedPercent: Int = 55,
    val ptzPanelStyle: String = "surface",
    val motionEnabled: Boolean = true
) {
    fun toJson(): String {
        val j = JSONObject()
        j.put("schemaVersion", 1)
        j.put("id", id); j.put("name", name)
        j.put("background", background)
        j.put("backgroundGradientStart", backgroundGradientStart)
        j.put("backgroundGradientEnd", backgroundGradientEnd)
        j.put("surfaceAlpha", surfaceAlpha.toDouble())
        j.put("surface", surface); j.put("surfaceAlt", surfaceAlt)
        j.put("primary", primary); j.put("accent", accent)
        j.put("text", text); j.put("textSecondary", textSecondary); j.put("outline", outline)
        j.put("success", success); j.put("danger", danger)
        j.put("buttonStyle", buttonStyle); j.put("buttonShape", buttonShape)
        j.put("fontFamily", fontFamily); j.put("fontWeight", fontWeight); j.put("textScale", textScale.toDouble())
        j.put("cardStyle", cardStyle); j.put("cardRadiusDp", cardRadiusDp)
        j.put("buttonRadiusDp", buttonRadiusDp); j.put("buttonHeightDp", buttonHeightDp)
        j.put("iconStyle", iconStyle); j.put("inputStyle", inputStyle); j.put("menuStyle", menuStyle)
        j.put("navigationStyle", navigationStyle)
        j.put("screenDensity", screenDensity); j.put("cameraGridColumns", cameraGridColumns)
        j.put("ptzControlStyle", ptzControlStyle)
        j.put("ptzControlSizeDp", ptzControlSizeDp)
        j.put("ptzButtonRadiusDp", ptzButtonRadiusDp)
        j.put("ptzSpeedPercent", ptzSpeedPercent)
        j.put("ptzPanelStyle", ptzPanelStyle)
        j.put("motionEnabled", motionEnabled)
        return j.toString()
    }

    companion object {
        fun fromJson(raw: String): BulutThemeProfile {
            val j = JSONObject(raw)
            val d = BulutThemeProfile()
            fun str(key: String, fallback: String) = j.optString(key, fallback).takeIf { it.isNotBlank() } ?: fallback
            return BulutThemeProfile(
                id = str("id", d.id), name = str("name", d.name),
                background = BulutThemeColors.normalise(str("background", d.background)),
                backgroundGradientStart = j.optString("backgroundGradientStart", d.backgroundGradientStart).trim().let { if (it.isBlank()) "" else BulutThemeColors.normalise(it) },
                backgroundGradientEnd = j.optString("backgroundGradientEnd", d.backgroundGradientEnd).trim().let { if (it.isBlank()) "" else BulutThemeColors.normalise(it) },
                surfaceAlpha = j.optDouble("surfaceAlpha", d.surfaceAlpha.toDouble()).toFloat().coerceIn(0f, 1f),
                surface = BulutThemeColors.normalise(str("surface", d.surface)),
                surfaceAlt = BulutThemeColors.normalise(str("surfaceAlt", d.surfaceAlt)),
                primary = BulutThemeColors.normalise(str("primary", d.primary)),
                accent = BulutThemeColors.normalise(str("accent", d.accent)),
                text = BulutThemeColors.normalise(str("text", d.text)),
                textSecondary = BulutThemeColors.normalise(str("textSecondary", d.textSecondary)),
                outline = BulutThemeColors.normalise(str("outline", d.outline)),
                success = BulutThemeColors.normalise(str("success", d.success)),
                danger = BulutThemeColors.normalise(str("danger", d.danger)),
                buttonStyle = str("buttonStyle", d.buttonStyle),
                buttonShape = str("buttonShape", d.buttonShape),
                fontFamily = str("fontFamily", d.fontFamily),
                fontWeight = str("fontWeight", d.fontWeight),
                textScale = j.optDouble("textScale", d.textScale.toDouble()).toFloat().coerceIn(0.75f, 1.5f),
                cardStyle = str("cardStyle", d.cardStyle),
                cardRadiusDp = j.optInt("cardRadiusDp", d.cardRadiusDp).coerceIn(0, 36),
                buttonRadiusDp = j.optInt("buttonRadiusDp", d.buttonRadiusDp).coerceIn(0, 36),
                buttonHeightDp = j.optInt("buttonHeightDp", d.buttonHeightDp).coerceIn(36, 72),
                iconStyle = str("iconStyle", d.iconStyle),
                inputStyle = str("inputStyle", d.inputStyle),
                menuStyle = str("menuStyle", d.menuStyle),
                navigationStyle = str("navigationStyle", d.navigationStyle),
                screenDensity = str("screenDensity", d.screenDensity),
                cameraGridColumns = j.optInt("cameraGridColumns", d.cameraGridColumns).coerceIn(1, 4),
                ptzControlStyle = str("ptzControlStyle", d.ptzControlStyle),
                ptzControlSizeDp = j.optInt("ptzControlSizeDp", d.ptzControlSizeDp).coerceIn(48, 96),
                ptzButtonRadiusDp = j.optInt("ptzButtonRadiusDp", d.ptzButtonRadiusDp).coerceIn(0, 40),
                ptzSpeedPercent = j.optInt("ptzSpeedPercent", d.ptzSpeedPercent).coerceIn(10, 100),
                ptzPanelStyle = str("ptzPanelStyle", d.ptzPanelStyle),
                motionEnabled = j.optBoolean("motionEnabled", d.motionEnabled)
            ).validated()
        }
    }

    fun validated(): BulutThemeProfile {
        require(buttonStyle in setOf("solid", "outline", "glass", "gradient", "soft"))
        require(buttonShape in setOf("rounded", "pill", "square"))
        require(cardStyle in setOf("solid", "glass", "outlined", "soft", "elevated"))
        require(iconStyle in setOf("outline", "filled", "rounded", "sharp", "duotone"))
        require(inputStyle in setOf("filled", "outlined", "soft", "minimal", "underline"))
        require(menuStyle in setOf("list", "cards", "compact", "pill"))
        require(navigationStyle in setOf("bottom", "rail", "drawer", "tabs"))
        require(screenDensity in setOf("compact", "comfortable", "spacious"))
        require(ptzControlStyle in setOf("dpad", "joystick", "radial", "touch", "pro"))
        require(ptzPanelStyle in setOf("surface", "transparent", "outlined", "glass"))
        require(ptzControlSizeDp in 48..96 && ptzButtonRadiusDp in 0..40 && ptzSpeedPercent in 10..100)
        require(fontWeight in setOf("normal", "medium", "bold"))
        listOf(background, surface, surfaceAlt, primary, accent, text, textSecondary, outline, success, danger)
            .forEach { BulutThemeColors.normalise(it) }
        listOf(backgroundGradientStart, backgroundGradientEnd).filter { it.isNotBlank() }
            .forEach { BulutThemeColors.normalise(it) }
        return copy(surfaceAlpha = surfaceAlpha.coerceIn(0f, 1f))
    }
}

/** Hex colour parsing is centralised here; no screen owns literal colour values. */
object BulutThemeColors {
    fun normalise(value: String): String {
        val raw = value.trim().removePrefix("#")
        require(raw.matches(Regex("([0-9a-fA-F]{6}|[0-9a-fA-F]{8})"))) { "Invalid theme colour: $value" }
        return "#" + raw.uppercase()
    }

    fun int(value: String): Int {
        val raw = normalise(value).removePrefix("#")
        val argb = if (raw.length == 6) "FF$raw" else raw
        return argb.toLong(16).toInt()
    }
}

/**
 * Draft preferences are editable. Approval snapshots the selected profile and locks it.
 * Unlocking is an explicit action; draft edits never silently change the approved theme.
 */
object BulutThemeStore {
    private const val PREFS = "bulut_theme_studio_v1"
    private const val KEY_DRAFT = "draft_profile"
    private const val KEY_APPROVED = "approved_profile"
    private const val KEY_LOCKED = "approved_locked"
    private const val KEY_REVISION = "approved_revision"

    private fun prefs(context: Context) = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun draft(context: Context): BulutThemeProfile =
        prefs(context).getString(KEY_DRAFT, null)?.let { runCatching { BulutThemeProfile.fromJson(it) }.getOrNull() }
            ?: approved(context) ?: BulutThemeProfile()

    fun approved(context: Context): BulutThemeProfile? =
        prefs(context).getString(KEY_APPROVED, null)?.let { runCatching { BulutThemeProfile.fromJson(it) }.getOrNull() }

    fun active(context: Context): BulutThemeProfile = approved(context) ?: BulutThemeProfile()

    fun isLocked(context: Context): Boolean = approved(context) != null && prefs(context).getBoolean(KEY_LOCKED, true)

    fun revision(context: Context): Int = prefs(context).getInt(KEY_REVISION, 0)

    fun saveDraft(context: Context, profile: BulutThemeProfile) {
        check(!isLocked(context)) { "Approved theme is locked. Explicitly unlock it before editing." }
        prefs(context).edit().putString(KEY_DRAFT, profile.validated().toJson()).apply()
    }

    fun approveDraft(context: Context): BulutThemeProfile {
        check(!isLocked(context)) { "Theme is already approved and locked." }
        val selected = draft(context).validated()
        prefs(context).edit()
            .putString(KEY_APPROVED, selected.toJson())
            .putString(KEY_DRAFT, selected.toJson())
            .putBoolean(KEY_LOCKED, true)
            .putInt(KEY_REVISION, revision(context) + 1)
            .apply()
        return selected
    }

    fun unlockForEditing(context: Context) {
        val current = approved(context) ?: return
        prefs(context).edit().putBoolean(KEY_LOCKED, false).putString(KEY_DRAFT, current.toJson()).apply()
    }

    fun discardDraft(context: Context) {
        val current = approved(context) ?: BulutThemeProfile()
        prefs(context).edit().putString(KEY_DRAFT, current.toJson()).apply()
    }

    fun hasApprovedTheme(context: Context): Boolean = approved(context) != null
}

/** Shared native View factories for new and migrated screens. Legacy screens are not auto-mutated. */
object BulutThemeComponents {
    private fun dp(context: Context, value: Int): Int =
        (value * context.resources.displayMetrics.density).toInt()

    private fun alphaColor(value: String, alpha: Float): Int {
        val color = BulutThemeColors.int(value)
        return android.graphics.Color.argb((alpha.coerceIn(0f, 1f) * 255f).toInt(),
            android.graphics.Color.red(color), android.graphics.Color.green(color), android.graphics.Color.blue(color))
    }

    fun label(context: Context, value: CharSequence, sizeSp: Float = 14f, bold: Boolean = false,
              profile: BulutThemeProfile = BulutThemeStore.active(context)): TextView =
        TextView(context).apply {
            text = value
            setTextColor(BulutThemeColors.int(profile.text))
            textSize = sizeSp * profile.textScale
            typeface = if (profile.fontWeight == "medium" && !bold) Typeface.create("sans-serif-medium", Typeface.NORMAL) else Typeface.create(profile.fontFamily, if (bold || profile.fontWeight == "bold") Typeface.BOLD else Typeface.NORMAL)
        }

    fun button(context: Context, value: CharSequence, onClick: () -> Unit,
               profile: BulutThemeProfile = BulutThemeStore.active(context)): TextView =
        TextView(context).apply {
            text = value
            gravity = Gravity.CENTER
            isClickable = true
            isFocusable = true
            minHeight = dp(context, profile.buttonHeightDp)
            setPadding(dp(context, 18), dp(context, 8), dp(context, 18), dp(context, 8))
            setTextColor(BulutThemeColors.int(profile.text))
            textSize = 14f * profile.textScale
            typeface = if (profile.fontWeight == "medium") Typeface.create("sans-serif-medium", Typeface.NORMAL) else Typeface.create(profile.fontFamily, if (profile.fontWeight == "bold") Typeface.BOLD else Typeface.NORMAL)
            val shape = GradientDrawable().apply {
                cornerRadius = dp(context, when (profile.buttonShape) {
                    "pill" -> profile.buttonHeightDp / 2
                    "square" -> 0
                    else -> profile.buttonRadiusDp
                }).toFloat()
                when (profile.buttonStyle) {
                    "outline" -> { setColor(BulutThemeColors.int(profile.background)); setStroke(dp(context, 1), BulutThemeColors.int(profile.primary)) }
                    "glass" -> { setColor(alphaColor(profile.surface, profile.surfaceAlpha)); setStroke(dp(context, 1), BulutThemeColors.int(profile.outline)) }
                    "gradient" -> setColors(intArrayOf(BulutThemeColors.int(profile.primary), BulutThemeColors.int(profile.accent)))
                    "soft" -> setColor(BulutThemeColors.int(profile.surfaceAlt))
                    else -> setColor(BulutThemeColors.int(profile.primary))
                }
            }
            background = shape
            setOnClickListener { onClick() }
        }

    fun card(context: Context, profile: BulutThemeProfile = BulutThemeStore.active(context)): LinearLayout =
        LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(context, 16), dp(context, 14), dp(context, 16), dp(context, 14))
            background = GradientDrawable().apply {
                cornerRadius = dp(context, profile.cardRadiusDp).toFloat()
                when (profile.cardStyle) {
                    "outlined" -> { setColor(BulutThemeColors.int(profile.background)); setStroke(dp(context, 1), BulutThemeColors.int(profile.outline)) }
                    "glass" -> { setColor(alphaColor(profile.surface, profile.surfaceAlpha)); setStroke(dp(context, 1), BulutThemeColors.int(profile.outline)) }
                    "soft" -> setColor(BulutThemeColors.int(profile.surfaceAlt))
                    else -> setColor(BulutThemeColors.int(profile.surface))
                }
            }
            elevation = if (profile.cardStyle == "elevated") dp(context, 4).toFloat() else 0f
        }

    fun textField(context: Context, hint: String, profile: BulutThemeProfile = BulutThemeStore.active(context)): EditText =
        EditText(context).apply {
            this.hint = hint
            setSingleLine(true)
            textSize = 14f * profile.textScale
            setTextColor(BulutThemeColors.int(profile.text))
            setHintTextColor(BulutThemeColors.int(profile.textSecondary))
            setPadding(dp(context, 12), dp(context, 10), dp(context, 12), dp(context, 10))
            background = GradientDrawable().apply {
                cornerRadius = dp(context, profile.buttonRadiusDp.coerceAtMost(18)).toFloat()
                when (profile.inputStyle) {
                    "filled" -> setColor(BulutThemeColors.int(profile.surfaceAlt))
                    "soft" -> {
                        setColor(BulutThemeColors.int(profile.surface))
                        setStroke(dp(context, 1), BulutThemeColors.int(profile.surfaceAlt))
                    }
                    "minimal" -> {
                        setColor(BulutThemeColors.int(profile.background))
                        setStroke(dp(context, 1), BulutThemeColors.int(profile.background))
                    }
                    "underline" -> {
                        setColor(android.graphics.Color.TRANSPARENT)
                        setStroke(0, android.graphics.Color.TRANSPARENT)
                    }
                    else -> {
                        setColor(BulutThemeColors.int(profile.surface))
                        setStroke(dp(context, 1), BulutThemeColors.int(profile.outline))
                    }
                }
            }
            if (profile.inputStyle == "underline") {
                background = LayerDrawable(arrayOf(
                    ColorDrawable(android.graphics.Color.TRANSPARENT),
                    ColorDrawable(BulutThemeColors.int(profile.outline))
                )).apply { setLayerInset(1, 0, dp(context, 42), 0, 0) }
            }
        }

    fun menuItem(context: Context, value: String, selected: Boolean = false,
                 profile: BulutThemeProfile = BulutThemeStore.active(context)): TextView =
        TextView(context).apply {
            text = value
            gravity = Gravity.CENTER_VERTICAL
            textSize = 13f * profile.textScale
            setTextColor(BulutThemeColors.int(if (selected) profile.accent else profile.text))
            setPadding(dp(context, 14), dp(context, 11), dp(context, 14), dp(context, 11))
            background = GradientDrawable().apply {
                cornerRadius = dp(context, when (profile.menuStyle) {
                    "pill" -> 28
                    "compact" -> 6
                    "cards" -> 14
                    else -> 9
                }).toFloat()
                when (profile.menuStyle) {
                    "cards" -> {
                        setColor(alphaColor(profile.surface, profile.surfaceAlpha))
                        setStroke(dp(context, 1), BulutThemeColors.int(profile.outline))
                    }
                    "pill" -> { setColor(alphaColor(if (selected) profile.surface else profile.surfaceAlt, profile.surfaceAlpha)); setStroke(dp(context, 1), BulutThemeColors.int(profile.outline)) }
                    "compact" -> setColor(BulutThemeColors.int(if (selected) profile.surfaceAlt else profile.background))
                    else -> {
                        setColor(BulutThemeColors.int(profile.surfaceAlt))
                        if (selected) setStroke(dp(context, 1), BulutThemeColors.int(profile.primary))
                    }
                }
            }
        }

    fun icon(context: Context, glyph: String, profile: BulutThemeProfile = BulutThemeStore.active(context)): TextView =
        TextView(context).apply {
            text = glyph
            gravity = Gravity.CENTER
            textSize = 22f
            setTextColor(BulutThemeColors.int(profile.accent))
            val iconShape = GradientDrawable().apply {
                when (profile.iconStyle) {
                    "filled" -> { setColor(BulutThemeColors.int(profile.primary)); setStroke(dp(context, 1), BulutThemeColors.int(profile.primary)) }
                    "duotone" -> { setColor(BulutThemeColors.int(profile.surfaceAlt)); setStroke(dp(context, 2), BulutThemeColors.int(profile.accent)) }
                    "rounded" -> { setColor(BulutThemeColors.int(profile.surfaceAlt)); setStroke(dp(context, 1), BulutThemeColors.int(profile.outline)); cornerRadius = dp(context, 12).toFloat() }
                    "sharp" -> { setColor(BulutThemeColors.int(profile.surfaceAlt)); setStroke(dp(context, 1), BulutThemeColors.int(profile.outline)); cornerRadius = 0f }
                    else -> { setColor(BulutThemeColors.int(profile.background)); setStroke(dp(context, 1), BulutThemeColors.int(profile.primary)); cornerRadius = dp(context, 8).toFloat() }
                }
            }
            background = iconShape
            minimumWidth = dp(context, 44)
            minimumHeight = dp(context, 44)
        }

    /** Standard dialog surface: every popup inherits the active profile. */
    fun dialog(context: Context, title: CharSequence, message: CharSequence,
               positiveText: String, onPositive: () -> Unit,
               negativeText: String? = null, onNegative: (() -> Unit)? = null,
               profile: BulutThemeProfile = BulutThemeStore.active(context)): android.app.AlertDialog {
        val builder = android.app.AlertDialog.Builder(context)
            .setTitle(title)
            .setMessage(message)
            .setPositiveButton(positiveText) { _, _ -> onPositive() }
        if (negativeText != null) builder.setNegativeButton(negativeText) { _, _ -> onNegative?.invoke() }
        return builder.create().also { popup ->
            popup.setOnShowListener {
                val color = BulutThemeColors.int(profile.text)
                popup.window?.setBackgroundDrawable(GradientDrawable(
                    GradientDrawable.Orientation.TOP_BOTTOM,
                    intArrayOf(
                        BulutThemeColors.int(profile.backgroundGradientStart.ifBlank { profile.background }),
                        BulutThemeColors.int(profile.backgroundGradientEnd.ifBlank { profile.background })
                    )
                ).apply {
                    cornerRadius = dp(context, profile.cardRadiusDp).toFloat()
                    setStroke(dp(context, 1), BulutThemeColors.int(profile.outline))
                })
                listOf(android.app.AlertDialog.BUTTON_POSITIVE, android.app.AlertDialog.BUTTON_NEGATIVE).forEach { which ->
                    popup.getButton(which)?.apply {
                        setTextColor(BulutThemeColors.int(profile.text))
                        background = GradientDrawable().apply {
                            cornerRadius = dp(context, profile.buttonHeightDp / 2).toFloat()
                            setColor(alphaColor(profile.surface, profile.surfaceAlpha))
                            setStroke(dp(context, 1), BulutThemeColors.int(profile.outline))
                        }
                    }
                }
                popup.findViewById<TextView>(android.R.id.message)?.setTextColor(color)
                popup.findViewById<TextView>(context.resources.getIdentifier("alertTitle", "id", "android"))?.setTextColor(color)
            }
        }
    }

    /** Small status labels (online/offline/warning) share semantic theme roles. */
    fun statusBadge(context: Context, value: CharSequence, role: String = "accent",
                    profile: BulutThemeProfile = BulutThemeStore.active(context)): TextView =
        TextView(context).apply {
            text = value
            gravity = Gravity.CENTER
            textSize = 12f * profile.textScale
            setTextColor(BulutThemeColors.int(profile.text))
            val fill = when (role) {
                "success" -> profile.success
                "danger" -> profile.danger
                "surface" -> profile.surfaceAlt
                else -> profile.primary
            }
            setPadding(dp(context, 10), dp(context, 5), dp(context, 10), dp(context, 5))
            background = GradientDrawable().apply {
                cornerRadius = dp(context, 20).toFloat()
                setColor(alphaColor(fill, profile.surfaceAlpha))
                setStroke(dp(context, 1), BulutThemeColors.int(profile.outline))
            }
            if (role == "danger") {
                val dot = GradientDrawable().apply {
                    shape = GradientDrawable.OVAL
                    setColor(BulutThemeColors.int(profile.danger))
                    setSize(dp(context, 7), dp(context, 7))
                }
                setCompoundDrawables(dot, null, null, null)
                compoundDrawablePadding = dp(context, 6)
            }
        }

    /** Camera toolbar/action glyphs are themed independently from stream surfaces. */
    fun cameraControl(context: Context, glyph: String, onClick: () -> Unit,
                      profile: BulutThemeProfile = BulutThemeStore.active(context)): TextView =
        TextView(context).apply {
            text = glyph
            gravity = Gravity.CENTER
            isClickable = true
            isFocusable = true
            minimumWidth = dp(context, 48)
            minimumHeight = dp(context, 48)
            textSize = profile.iconGlyphSizeSp.toFloat()
            setTextColor(BulutThemeColors.int(profile.accent))
            background = GradientDrawable().apply {
                cornerRadius = dp(context, profile.buttonRadiusDp).toFloat()
                setColor(alphaColor(profile.surface, profile.surfaceAlpha))
                setStroke(dp(context, 1), BulutThemeColors.int(profile.outline))
            }
            setOnClickListener { onClick() }
        }

    /** Popup/menu rows use the same shape, typography and color roles as the theme editor. */
    fun popupItem(context: Context, value: CharSequence, onClick: () -> Unit,
                  profile: BulutThemeProfile = BulutThemeStore.active(context)): TextView =
        menuItem(context, value.toString(), false, profile).apply {
            isClickable = true
            isFocusable = true
            setOnClickListener { onClick() }
        }

    fun applySystemBars(activity: Activity, profile: BulutThemeProfile = BulutThemeStore.active(activity)) {
        activity.window.statusBarColor = BulutThemeColors.int(profile.backgroundGradientStart.ifBlank { profile.background })
        activity.window.navigationBarColor = BulutThemeColors.int(profile.surfaceAlt)
    }
}
'''
path = JAVA / "BulutThemeStudio.kt"
path.write_text(theme, encoding="utf-8")

ASSETS.mkdir(parents=True, exist_ok=True)
catalog = r'''{
  "schemaVersion": 1,
  "product": "Bulut Kamera",
  "purpose": "Theme Studio catalogue seed; every profile remains editable until user approval.",
  "themeFamilies": [
    "bulut-cam-mavi", "glass-premium", "professional", "neon-blue", "minimal", "dark-control",
    "classic-blue", "material", "fluent", "neumorphism", "cyber", "midnight",
    "light-premium", "soft-gradient", "industrial", "high-contrast"
  ],
  "componentFamilies": {
    "buttons": ["solid", "outline", "glass", "gradient", "soft"],
    "inputs": ["filled", "outlined", "soft", "minimal"],
    "menus": ["list", "cards", "compact", "pill"],
    "buttonShapes": ["rounded", "pill", "square"],
    "cards": ["solid", "glass", "outlined", "soft", "elevated"],
    "fonts": ["sans-serif", "sans-serif-medium", "sans-serif-light", "serif", "monospace"],
    "icons": ["outline", "filled", "rounded", "sharp", "duotone"],
    "navigation": ["bottom", "rail", "drawer", "tabs"],
    "density": ["compact", "comfortable", "spacious"],
    "cameraGridColumns": [1, 2, 3, 4]
  },
  "note": "Catalogue identifiers are design directions. Add only implemented and preview-tested options to the interactive picker."
}
'''
(ASSETS / "bulut-theme-catalog.json").write_text(catalog, encoding="utf-8")

# Fail the patch if critical approval/lock or shared-component APIs were accidentally omitted.
required = [
    "object BulutThemeStore", "fun saveDraft(", "fun approveDraft(", "fun unlockForEditing(",
    "fun active(", "object BulutThemeComponents", "fun button(", "fun card(",
    "approved_locked", "BulutThemeProfile.fromJson"
]
for marker in required:
    if marker not in theme:
        raise SystemExit("Theme Studio foundation validation failed: missing " + marker)
print("Installed approval-gated Bulut Theme Studio foundation and catalogue seed.")
print("Existing screens, navigation, logo, and camera engines were not modified.")
