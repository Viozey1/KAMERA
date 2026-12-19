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
import android.app.Dialog
import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.PopupMenu
import android.widget.PopupWindow
import java.util.WeakHashMap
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
    val name: String = "Bulut Blue",
    val background: String = "#0B2266",
    val surface: String = "#1A3F9E",
    val surfaceAlt: String = "#102B72",
    val backgroundGradientStart: String = "#0D47A1",
    val backgroundGradientEnd: String = "#2E96E0",
    val surfaceAlpha: Float = 0.18f,
    val primary: String = "#3D8BFF",
    val accent: String = "#6CB8FF",
    val text: String = "#FFFFFF",
    val textSecondary: String = "#B8CCF5",
    val outline: String = "#4D4DA3",
    val success: String = "#34D96B",
    val danger: String = "#FF3B3B",
    val buttonOpacity: Float = 1.0f,
    val buttonStyle: String = "rounded",
    val buttonShape: String = "rounded",
    val fontFamily: String = "sans-serif",
    val fontWeight: String = "normal",
    val textScale: Float = 1.0f,
    val cardStyle: String = "solid",
    val cardRadiusDp: Int = 16,
    val buttonRadiusDp: Int = 12,
    val buttonHeightDp: Int = 48,
    val iconStyle: String = "outline",
    val inputStyle: String = "outlined",
    val menuStyle: String = "list",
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
        j.put("background", background); j.put("surface", surface); j.put("surfaceAlt", surfaceAlt)
        j.put("backgroundGradientStart", backgroundGradientStart); j.put("backgroundGradientEnd", backgroundGradientEnd)
        j.put("surfaceAlpha", surfaceAlpha.toDouble())
        j.put("primary", primary); j.put("accent", accent)
        j.put("text", text); j.put("textSecondary", textSecondary); j.put("outline", outline)
        j.put("success", success); j.put("danger", danger)
        j.put("buttonOpacity", buttonOpacity.toDouble())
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
                surface = BulutThemeColors.normalise(str("surface", d.surface)),
                surfaceAlt = BulutThemeColors.normalise(str("surfaceAlt", d.surfaceAlt)),
                backgroundGradientStart = BulutThemeColors.normalise(str("backgroundGradientStart", d.backgroundGradientStart)),
                backgroundGradientEnd = BulutThemeColors.normalise(str("backgroundGradientEnd", d.backgroundGradientEnd)),
                surfaceAlpha = j.optDouble("surfaceAlpha", d.surfaceAlpha.toDouble()).toFloat().coerceIn(0.08f, 0.32f),
                primary = BulutThemeColors.normalise(str("primary", d.primary)),
                accent = BulutThemeColors.normalise(str("accent", d.accent)),
                text = BulutThemeColors.normalise(str("text", d.text)),
                textSecondary = BulutThemeColors.normalise(str("textSecondary", d.textSecondary)),
                outline = BulutThemeColors.normalise(str("outline", d.outline)),
                success = BulutThemeColors.normalise(str("success", d.success)),
                danger = BulutThemeColors.normalise(str("danger", d.danger)),
                buttonOpacity = j.optDouble("buttonOpacity", d.buttonOpacity.toDouble()).toFloat().coerceIn(0.10f, 1.0f),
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
        require(inputStyle in setOf("filled", "outlined", "soft", "minimal"))
        require(menuStyle in setOf("list", "cards", "compact", "pill"))
        require(navigationStyle in setOf("bottom", "rail", "drawer", "tabs"))
        require(screenDensity in setOf("compact", "comfortable", "spacious"))
        require(ptzControlStyle in setOf("dpad", "joystick", "radial", "touch", "pro"))
        require(ptzPanelStyle in setOf("surface", "transparent", "outlined", "glass"))
        require(ptzControlSizeDp in 48..96 && ptzButtonRadiusDp in 0..40 && ptzSpeedPercent in 10..100)
        require(fontWeight in setOf("normal", "medium", "bold"))
        require(surfaceAlpha in 0.08f..0.32f)
        listOf(background, surface, surfaceAlt, backgroundGradientStart, backgroundGradientEnd, primary, accent, text, textSecondary, outline, success, danger)
            .forEach { BulutThemeColors.normalise(it) }
        return this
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
                    "glass" -> { setColor(BulutThemeColors.int(profile.surface)); setStroke(dp(context, 1), BulutThemeColors.int(profile.outline)) }
                    "gradient" -> setColors(intArrayOf(BulutThemeColors.int(profile.primary), BulutThemeColors.int(profile.accent)))
                    "soft" -> setColor(BulutThemeColors.int(profile.surfaceAlt))
                    else -> setColor(BulutThemeColors.int(profile.primary))
                }
            }
            shape.alpha = (profile.buttonOpacity * 255f).toInt().coerceIn(25, 255)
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
                    "glass" -> { setColor(BulutThemeColors.int(profile.surface)); setStroke(dp(context, 1), BulutThemeColors.int(profile.outline)) }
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
                    else -> {
                        setColor(BulutThemeColors.int(profile.surface))
                        setStroke(dp(context, 1), BulutThemeColors.int(profile.outline))
                    }
                }
            }
        }

    private fun popupFill(profile: BulutThemeProfile): Int =
        Color.argb((profile.surfaceAlpha * 255f).toInt(), 255, 255, 255)

    private fun popupOutline(): Int = Color.argb(77, 255, 255, 255)

    /** Full-screen background uses the same profile gradient as dialogs, without rounded corners. */
    fun screenBackground(context: Context, profile: BulutThemeProfile = BulutThemeStore.active(context)): GradientDrawable =
        GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(
            BulutThemeColors.int(profile.backgroundGradientStart),
            BulutThemeColors.int(profile.backgroundGradientEnd)
        ))

    fun dialogSurface(context: Context, profile: BulutThemeProfile = BulutThemeStore.active(context)): GradientDrawable =
        GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(
            BulutThemeColors.int(profile.backgroundGradientStart),
            BulutThemeColors.int(profile.backgroundGradientEnd)
        )).apply {
            cornerRadius = dp(context, 38).toFloat()
        }

    private fun popupRowBackground(context: Context, profile: BulutThemeProfile): GradientDrawable =
        GradientDrawable().apply {
            cornerRadius = dp(context, profile.menuRadiusDp.coerceIn(24, 32)).toFloat()
            setColor(popupFill(profile))
            setStroke(dp(context, 1), popupOutline())
        }

    fun menuItem(context: Context, value: String, selected: Boolean = false,
                 profile: BulutThemeProfile = BulutThemeStore.active(context)): TextView =
        TextView(context).apply {
            tag = "bulut-popup-row"
            text = value
            gravity = Gravity.CENTER_VERTICAL
            minHeight = dp(context, profile.menuItemHeightDp)
            textSize = 16f * profile.textScale
            setTextColor(BulutThemeColors.int(profile.text))
            setPadding(dp(context, 20), dp(context, 12), dp(context, 20), dp(context, 12))
            background = popupRowBackground(context, profile)
            isClickable = true
            isFocusable = true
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

    private val dialogOwners = WeakHashMap<Dialog, Activity>()
    private val dialogDecorListeners = WeakHashMap<View, Boolean>()

    /** Standard dialog factory: the dialog's original callbacks and dismissal rules remain intact. */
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
            popup.setOnShowListener { dialog(popup, context, profile) }
        }
    }

    /** Shared dialog factory overload for existing dialogs with custom content and callbacks. */
    fun dialog(popup: Dialog, context: Context,
               profile: BulutThemeProfile = BulutThemeStore.active(context)): Dialog {
        styleDialog(popup, context, profile)
        return popup
    }

    /** Styles an already-shown Dialog without replacing its existing OnShow/OnDismiss callbacks. */
    fun styleDialog(popup: Dialog, context: Context,
                    profile: BulutThemeProfile = BulutThemeStore.active(context)) {
        if (context is Activity) dialogOwners[popup] = context
        val decor = popup.window?.decorView ?: return
        styleDialogNow(popup, context, profile)
        if (dialogDecorListeners[decor] != true) {
            dialogDecorListeners[decor] = true
            decor.viewTreeObserver.addOnGlobalLayoutListener {
                styleDialogNow(popup, context, BulutThemeStore.active(context))
            }
        }
    }

    private fun styleDialogNow(popup: Dialog, context: Context, profile: BulutThemeProfile) {
        val window = popup.window ?: return
        window.setBackgroundDrawable(dialogSurface(context, profile))
        window.decorView.elevation = dp(context, 8).toFloat()
        val content = window.findViewById<ViewGroup>(android.R.id.content) ?: return
        content.background = android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)
        for (i in 0 until content.childCount) {
            val child = content.getChildAt(i)
            if (child !is android.view.SurfaceView && child !is android.view.TextureView && child.tag != "bulut-popup-row") {
                child.background = android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)
            }
            stylePopupTree(child, context, profile)
        }
        if (popup is android.app.AlertDialog) {
            popup.getButton(android.app.AlertDialog.BUTTON_POSITIVE)?.let { styleDialogButton(it, context, profile, true) }
            popup.getButton(android.app.AlertDialog.BUTTON_NEGATIVE)?.let { styleDialogButton(it, context, profile, it.text.toString() != "Vazgeç") }
            popup.getButton(android.app.AlertDialog.BUTTON_NEUTRAL)?.let { styleDialogButton(it, context, profile, true) }
            popup.findViewById<TextView>(android.R.id.message)?.setTextColor(BulutThemeColors.int(profile.textSecondary))
            popup.findViewById<TextView>(context.resources.getIdentifier("alertTitle", "id", "android"))?.apply {
                setTextColor(BulutThemeColors.int(profile.text))
                textSize = 20f * profile.textScale
                typeface = Typeface.create(profile.fontFamily, Typeface.BOLD)
            }
        }
    }

    private fun styleDialogButton(button: Button, context: Context, profile: BulutThemeProfile, filled: Boolean) {
        button.setTextColor(BulutThemeColors.int(profile.text))
        button.textSize = 14f * profile.textScale
        button.background = if (filled) popupRowBackground(context, profile)
            else android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)
        button.setPadding(dp(context, 18), dp(context, 8), dp(context, 18), dp(context, 8))
    }

    private fun stylePopupTree(view: View, context: Context, profile: BulutThemeProfile, preserveSurface: Boolean = false) {
        if (view.tag == "bulut-video-overlay" || view is android.view.SurfaceView || view is android.view.TextureView) return
        when (view) {
            is android.widget.ListView -> {
                view.divider = null
                for (i in 0 until view.childCount) {
                    val row = view.getChildAt(i)
                    row.background = popupRowBackground(context, profile)
                    row.minimumHeight = dp(context, 76)
                    row.setPadding(dp(context, 20), dp(context, 8), dp(context, 20), dp(context, 8))
                    stylePopupTree(row, context, profile, true)
                }
            }
            is ViewGroup -> if (!preserveSurface && view.tag != "bulut-popup-row") view.background = android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)
            is EditText -> {
                view.setTextColor(BulutThemeColors.int(profile.text))
                view.setHintTextColor(BulutThemeColors.int(profile.textSecondary))
                view.backgroundTintList = android.content.res.ColorStateList.valueOf(Color.argb(190, 214, 230, 250))
            }
            is Button -> styleDialogButton(view, context, profile, view.text.toString() != "Vazgeç")
            is TextView -> view.setTextColor(BulutThemeColors.int(if (view.tag == "bulut-popup-subtitle") profile.textSecondary else profile.text))
        }
        if (view is ViewGroup && view !is android.widget.ListView) {
            for (i in 0 until view.childCount) stylePopupTree(view.getChildAt(i), context, profile)
        }
    }

    fun refreshDialogs(activity: Activity) {
        val current = BulutThemeStore.active(activity)
        dialogOwners.entries.toList().forEach { (dialog, owner) ->
            if (owner === activity && dialog.isShowing) dialog(dialog, activity, current)
        }
    }

    /** Apply the same gradient and pill rows to native PopupMenu windows after show(). */
    fun stylePopupMenu(menu: PopupMenu, context: Context,
                       profile: BulutThemeProfile = BulutThemeStore.active(context)) {
        runCatching {
            fun findPopup(target: Any, depth: Int): PopupWindow? {
                if (target is PopupWindow) return target
                if (depth > 4) return null
                var type: Class<*>? = target.javaClass
                while (type != null) {
                    for (field in type.declaredFields) {
                        if (!field.name.contains("popup", true) && !PopupWindow::class.java.isAssignableFrom(field.type)) continue
                        runCatching {
                            field.isAccessible = true
                            val value = field.get(target) ?: return@runCatching
                            if (value is PopupWindow) return value
                            findPopup(value, depth + 1)?.let { return it }
                        }
                    }
                    type = type.superclass
                }
                return null
            }
            val window = findPopup(menu, 0) ?: return
            window.setBackgroundDrawable(dialogSurface(context, profile))
            window.elevation = dp(context, 8).toFloat()
            val content = window.contentView ?: return
            fun styleText(view: View) {
                if (view is TextView) view.setTextColor(BulutThemeColors.int(profile.text))
                if (view is ViewGroup) for (i in 0 until view.childCount) styleText(view.getChildAt(i))
            }
            fun styleRows() {
                if (content is ViewGroup) for (i in 0 until content.childCount) {
                    val row = content.getChildAt(i)
                    val rowStyle = menuItem(context, "", false, profile)
                    row.background = rowStyle.background?.constantState?.newDrawable()?.mutate()
                        ?: popupRowBackground(context, profile)
                    row.minimumHeight = rowStyle.minimumHeight
                    row.setPadding(rowStyle.paddingLeft, rowStyle.paddingTop, rowStyle.paddingRight, rowStyle.paddingBottom)
                    styleText(row)
                }
            }
            styleRows()
            content.viewTreeObserver.addOnGlobalLayoutListener { styleRows() }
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
                setColor(BulutThemeColors.int(fill))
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
                setColor(BulutThemeColors.int(profile.surface))
                setStroke(dp(context, 1), BulutThemeColors.int(profile.outline))
            }
            setOnClickListener { onClick() }
        }

    /** Two-line popup row shared by camera actions and all custom popup surfaces. */
    fun popupItem(context: Context, title: CharSequence, subtitle: CharSequence,
                  onClick: () -> Unit,
                  profile: BulutThemeProfile = BulutThemeStore.active(context)): LinearLayout =
        LinearLayout(context).apply {
            tag = "bulut-popup-row"
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(context, 76)
            setPadding(dp(context, 20), dp(context, 10), dp(context, 20), dp(context, 10))
            background = popupRowBackground(context, profile)
            isClickable = true
            isFocusable = true
            addView(TextView(context).apply {
                text = title
                textSize = 16f * profile.textScale
                setTextColor(BulutThemeColors.int(profile.text))
                typeface = Typeface.create(profile.fontFamily, Typeface.BOLD)
                maxLines = 1
            })
            if (subtitle.isNotEmpty()) addView(TextView(context).apply {
                tag = "bulut-popup-subtitle"
                text = subtitle
                textSize = 12f * profile.textScale
                setTextColor(BulutThemeColors.int(profile.textSecondary))
                maxLines = 2
            })
            setOnClickListener { onClick() }
        }

    fun popupItem(context: Context, value: CharSequence, onClick: () -> Unit,
                  profile: BulutThemeProfile = BulutThemeStore.active(context)): LinearLayout =
        popupItem(context, value, "", onClick, profile)

    fun applySystemBars(activity: Activity, profile: BulutThemeProfile = BulutThemeStore.active(activity)) {
        activity.window.statusBarColor = BulutThemeColors.int(profile.background)
        activity.window.navigationBarColor = BulutThemeColors.int(profile.background)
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
    "glass-premium", "professional", "neon-blue", "minimal", "dark-control",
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
