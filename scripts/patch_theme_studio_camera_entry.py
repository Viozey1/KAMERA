#!/usr/bin/env python3
"""Apply the active approved Theme Studio profile to camera-add and QR entry UI only."""
from pathlib import Path

BASE = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
main = BASE / "MainActivity.kt"
s = main.read_text(encoding="utf-8")
marker = "BULUT_THEME_CAMERA_ENTRY_V1"
if marker in s:
    print("Camera entry theme integration already applied.")
else:
    helper_anchor = "    private fun applyBulutButtonStyle(view: View) {"
    if s.count(helper_anchor) != 1:
        raise SystemExit("Camera entry theme patch: button styling helper anchor missing or ambiguous")
    helper = r'''    private fun applyBulutThemeToCameraForm(root: View, profile: BulutThemeProfile = BulutThemeStore.active(this)) {
        val density = resources.displayMetrics.density
        fun dp(value: Int) = (value * density).toInt()
        fun alphaColor(color: Int, alpha: Float): Int = android.graphics.Color.argb(
            (alpha.coerceIn(0f, 1f) * 255f).toInt(),
            android.graphics.Color.red(color), android.graphics.Color.green(color), android.graphics.Color.blue(color)
        )
        fun shape(fill: Int, radius: Int, stroke: Int = BulutThemeColors.int(profile.outline), alpha: Float = 1f) =
            GradientDrawable().apply {
                setColor(alphaColor(fill, alpha))
                cornerRadius = dp(radius).toFloat()
                setStroke(dp(1).coerceAtLeast(1), stroke)
            }
        fun visit(view: View, depth: Int = 0) {
            when (view) {
                is Button -> {
                    val fill = when (profile.buttonStyle) {
                        "outline" -> BulutThemeColors.int(profile.background)
                        "glass" -> BulutThemeColors.int(profile.surface)
                        "soft" -> BulutThemeColors.int(profile.surfaceAlt)
                        else -> BulutThemeColors.int(profile.primary)
                    }
                    val stroke = if (profile.buttonStyle == "outline" || profile.buttonStyle == "glass")
                        BulutThemeColors.int(profile.primary) else BulutThemeColors.int(profile.outline)
                    val radius = when (profile.buttonShape) {
                        "pill" -> profile.buttonHeightDp / 2
                        "square" -> 0
                        else -> profile.buttonRadiusDp
                    }
                    view.background = shape(fill, radius, stroke, if (profile.buttonStyle == "glass") profile.surfaceAlpha else 1f)
                    view.setTextColor(BulutThemeColors.int(profile.text))
                    view.textSize = 14f * profile.textScale
                    view.minHeight = dp(profile.buttonHeightDp)
                    view.isAllCaps = false
                    view.stateListAnimator = null
                }
                is EditText -> {
                    view.setTextColor(BulutThemeColors.int(profile.text))
                    view.setHintTextColor(BulutThemeColors.int(profile.textSecondary))
                    view.textSize = 14f * profile.textScale
                    if (profile.inputStyle == "underline") {
                        view.background = android.graphics.drawable.LayerDrawable(arrayOf(
                            android.graphics.drawable.ColorDrawable(android.graphics.Color.TRANSPARENT),
                            android.graphics.drawable.ColorDrawable(BulutThemeColors.int(profile.outline))
                        )).apply { setLayerInset(1, 0, dp(42), 0, 0) }
                    } else {
                        view.background = shape(BulutThemeColors.int(profile.surfaceAlt), profile.buttonRadiusDp)
                    }
                    view.setPadding(dp(12), dp(10), dp(12), dp(10))
                }
                is android.widget.CompoundButton -> {
                    view.setTextColor(BulutThemeColors.int(profile.text))
                    view.textSize = 14f * profile.textScale
                    view.buttonTintList = android.content.res.ColorStateList.valueOf(BulutThemeColors.int(profile.primary))
                }
                is TextView -> {
                    view.setTextColor(BulutThemeColors.int(if (depth <= 1) profile.text else profile.textSecondary))
                    view.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, view.textSize * profile.textScale)
                    view.typeface = android.graphics.Typeface.create(
                        profile.fontFamily,
                        if (profile.fontWeight == "bold") android.graphics.Typeface.BOLD
                        else if (profile.fontWeight == "medium") android.graphics.Typeface.NORMAL
                        else android.graphics.Typeface.NORMAL
                    )
                }
                is Spinner -> {
                    view.background = shape(BulutThemeColors.int(profile.surfaceAlt), profile.buttonRadiusDp)
                    view.setPadding(dp(8), dp(6), dp(8), dp(6))
                }
            }
            if (view is ViewGroup) {
                for (i in 0 until view.childCount) visit(view.getChildAt(i), depth + 1)
            }
        }
        root.background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, intArrayOf(
            BulutThemeColors.int(profile.backgroundGradientStart.ifBlank { profile.background }),
            BulutThemeColors.int(profile.backgroundGradientEnd.ifBlank { profile.background })
        )).apply {
            cornerRadius = dp(profile.cardRadiusDp).toFloat()
            setStroke(dp(1), BulutThemeColors.int(profile.outline))
        }
        visit(root)
    }

'''
    s = s.replace(helper_anchor, helper + helper_anchor, 1)
    # Keep all input validation, click listeners, save paths and camera repository calls intact.
    old = "        BulutVisualSystem.applyTo(this, box)\n        d.setContentView(ScrollView(this).apply { addView(box) });"
    new = "        BulutVisualSystem.applyTo(this, box)\n        applyBulutThemeToCameraForm(box)\n        d.setContentView(ScrollView(this).apply { addView(box) });"
    if s.count(old) != 2:
        raise SystemExit(f"Expected exactly two camera-add dialog visual anchors, found {s.count(old)}")
    s = s.replace(old, new)
    # Style the XMEye QR credential/result dialog after Android has created its buttons.
    qr_dialog = "                dialog.show()\n            }\n            is QrCamera.Did -> {"
    qr_styled = "                dialog.show()\n                dialog.window?.decorView?.let { applyBulutThemeToCameraForm(it) }\n            }\n            is QrCamera.Did -> {"
    if s.count(qr_dialog) != 1:
        raise SystemExit("XMEye QR dialog show anchor missing or ambiguous")
    s = s.replace(qr_dialog, qr_styled, 1)
    s += "\n// " + marker + "\n"
    main.write_text(s, encoding="utf-8")

qr = BASE / "BulutQrCaptureActivity.kt"
q = qr.read_text(encoding="utf-8")
qr_marker = "BULUT_THEME_QR_CAPTURE_V1"
if qr_marker not in q:
    q_anchor = "        val density = resources.displayMetrics.density\n"
    if q.count(q_anchor) != 1:
        raise SystemExit("QR capture theme patch: density anchor missing or ambiguous")
    q = q.replace(q_anchor, q_anchor + "        val theme = BulutThemeStore.active(this)\n", 1)
    q = q.replace("textSize = BulutDesignTokens.TEXT_SIZE_14_SP\n            gravity = Gravity.CENTER\n            setTextColor(BulutDesignTokens.COLOR_ON_SURFACE)",
                  "textSize = BulutDesignTokens.TEXT_SIZE_14_SP * theme.textScale\n            gravity = Gravity.CENTER\n            setTextColor(BulutThemeColors.int(theme.text))", 1)
    q = q.replace("setColor(BulutDesignTokens.COLOR_PRIMARY)\n                cornerRadius = BulutDesignTokens.DP_18 * density\n                setStroke(dp(BulutDesignTokens.DP_1), BulutDesignTokens.COLOR_ON_SURFACE_VARIANT)",
                  "setColor(when (theme.buttonStyle) {\n                    \"soft\" -> BulutThemeColors.int(theme.surfaceAlt)\n                    \"glass\" -> BulutThemeColors.int(theme.surface)\n                    \"outline\" -> BulutThemeColors.int(theme.background)\n                    else -> BulutThemeColors.int(theme.primary)\n                })\n                cornerRadius = dp(when (theme.buttonShape) {\n                    \"pill\" -> theme.buttonHeightDp / 2\n                    \"square\" -> 0\n                    else -> theme.buttonRadiusDp\n                }).toFloat()\n                setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.outline))", 1)
    q = q.replace("        val back = control(\"‹  Geri\").apply", "        BulutThemeComponents.applySystemBars(this, theme)\n        val back = control(\"‹  Geri\").apply", 1)
    q = q.replace("// QR_GALLERY_PICKER_V1", "// QR_GALLERY_PICKER_V1\\n// " + qr_marker, 1)
    qr.write_text(q, encoding="utf-8")

print("Applied approved Theme Studio profile to IP/P2P add forms, XMEye QR details and QR scanner controls.")
print("Camera parsing, QR decoding, repository operations, P2P/DMSS/XMEye/RTSP engines and button actions are unchanged.")
