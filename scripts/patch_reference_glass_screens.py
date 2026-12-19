#!/usr/bin/env python3
"""Apply the "Kamera ekle" reference glass look to every native SCREEN (not only popups).

Runs right after scripts/patch_reference_glass_everywhere.py. It only adds a new Kotlin file
(BulutReferenceScreens.kt) and one call line next to every existing
\`BulutVisualSystem.apply(this)\`. All colours / sizes are read from the existing resources
(res/values/bulut_reference_glass.xml), nothing is hard-coded in the screens.

Untouched on purpose:
  * MainActivity.showBulutAddMenu (reference popup lives in its own Dialog window, outside the activity tree)
  * camera video surfaces and sibling overlay controls (SurfaceView / TextureView / PlayerView)
  * QR / P2P / DMSS / XMEye / RTSP / ONVIF / recording code, click handlers, texts, order
  * frozen theme scripts (this file name is not in the freeze list)

Idempotent: guarded by BULUT_REFERENCE_SCREENS_V1.
"""
from pathlib import Path

MARK = "BULUT_REFERENCE_SCREENS_V1"
KT = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
RES = Path("source/bulutkamera-work/app/src/main/res")

if not KT.exists():
    raise SystemExit("Reference screens: generated Kotlin package not found")
if not (RES / "values/bulut_reference_glass.xml").exists():
    raise SystemExit("Reference screens: run patch_reference_glass_everywhere.py first")

KOTLIN = r'''package com.bulut.kamera

import android.app.Activity
import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.GradientDrawable
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.CompoundButton
import android.widget.EditText
import android.widget.ProgressBar
import android.widget.Spinner
import android.widget.TextView
import androidx.core.content.ContextCompat
import java.util.WeakHashMap

/**
 * BULUT_REFERENCE_SCREENS_V1
 * Gives every screen the "Kamera ekle" look: 3 colour TL_BR gradient background, translucent
 * white pill cards / buttons / inputs with a thin light stroke, white titles and #D7EDFF details.
 * Values come from res/values/bulut_reference_glass.xml. Video surfaces and the controls that
 * sit next to them are never touched. Only appearance changes, never behaviour.
 */
object BulutReferenceScreens {
    private const val TITLE_MIN_SP = 16f
    private const val CIRCLE_TOLERANCE_DP = 8f
    private const val CIRCLE_MIN_DP = 42f
    private const val FULL_WIDTH = 0.95f
    private const val FULL_HEIGHT = 0.9f

    private val styled = WeakHashMap<View, Boolean>()
    private val attached = WeakHashMap<Activity, Boolean>()

    fun apply(activity: Activity) {
        if (attached[activity] != true) {
            attached[activity] = true
            activity.window.setBackgroundDrawable(screenDrawable(activity))
            activity.window.decorView.viewTreeObserver.addOnGlobalLayoutListener { styleScreen(activity) }
        }
        styleScreen(activity)
    }

    private fun color(context: Context, id: Int): Int = ContextCompat.getColor(context, id)

    fun screenDrawable(context: Context): GradientDrawable =
        GradientDrawable(
            GradientDrawable.Orientation.TL_BR,
            intArrayOf(
                color(context, R.color.bulut_ref_gradient_start),
                color(context, R.color.bulut_ref_gradient_mid),
                color(context, R.color.bulut_ref_gradient_end)
            )
        )

    private fun glass(context: Context, oval: Boolean): GradientDrawable =
        if (!oval) BulutReferenceGlass.itemDrawable(context)
        else GradientDrawable().apply {
            shape = GradientDrawable.OVAL
            setColor(color(context, R.color.bulut_ref_item_fill))
            setStroke(
                context.resources.getDimension(R.dimen.bulut_ref_stroke).toInt().coerceAtLeast(1),
                color(context, R.color.bulut_ref_item_stroke)
            )
        }

    private fun styleScreen(activity: Activity) {
        val content = activity.findViewById<ViewGroup>(android.R.id.content) ?: return
        for (i in 0 until content.childCount) {
            styleView(activity, content.getChildAt(i), 0, content.width, content.height)
        }
    }

    private fun styleView(activity: Activity, view: View, depth: Int, rootW: Int, rootH: Int) {
        if (view.width > 0 && styled[view] != true) {
            styled[view] = true
            if (depth == 0) styleRoot(activity, view)
            else if (!isProtected(view)) styleWidget(activity, view, rootW, rootH)
        }
        if (view is ViewGroup) {
            for (i in 0 until view.childCount) {
                styleView(activity, view.getChildAt(i), depth + 1, rootW, rootH)
            }
        }
    }

    private fun styleRoot(activity: Activity, view: View) {
        if (containsVideo(view)) return
        val bg = view.background
        if (bg == null || bg is ColorDrawable || bg is GradientDrawable) {
            view.background = screenDrawable(activity)
        }
    }

    private fun styleWidget(activity: Activity, view: View, rootW: Int, rootH: Int) {
        val white = color(activity, R.color.bulut_ref_text)
        val detail = color(activity, R.color.bulut_ref_detail)
        when (view) {
            is EditText -> {
                view.background = glass(activity, false)
                view.backgroundTintList = null
                view.setTextColor(white)
                view.setHintTextColor(detail)
            }
            is CompoundButton -> view.setTextColor(white)
            is Button -> {
                view.background = glass(activity, false)
                view.setTextColor(white)
                view.stateListAnimator = null
            }
            is Spinner -> view.background = glass(activity, false)
            is TextView -> {
                val c = view.currentTextColor
                val light = Color.red(c) > 200 && Color.green(c) > 200 && Color.blue(c) > 200
                val sp = view.textSize / activity.resources.displayMetrics.density
                if (light) view.setTextColor(if (sp >= TITLE_MIN_SP) white else detail)
                if (view.isClickable && view.background != null) {
                    view.background = glass(activity, isCircle(activity, view, view.text?.toString()))
                }
            }
            is ProgressBar -> {
                val tint = ColorStateList.valueOf(white)
                view.progressTintList = tint
                view.indeterminateTintList = tint
            }
            else -> {
                val bg = view.background
                if (view.isClickable && bg is GradientDrawable) {
                    view.background = glass(activity, bg.shape == GradientDrawable.OVAL)
                } else if (view is ViewGroup && bg is ColorDrawable && Color.alpha(bg.color) == 255 &&
                    view.width >= rootW * FULL_WIDTH && view.height >= rootH * FULL_HEIGHT
                ) {
                    // Solid full-screen layer would hide the gradient; the window gradient shows through.
                    view.background = null
                }
            }
        }
    }

    private fun isCircle(context: Context, view: View, text: String?): Boolean {
        val density = context.resources.displayMetrics.density
        val tolerance = CIRCLE_TOLERANCE_DP * density
        val lp = view.layoutParams
        return text?.trim() == "+" ||
            (lp != null && lp.width > 0 && lp.height > 0 && kotlin.math.abs(lp.width - lp.height) < tolerance) ||
            (view.width > CIRCLE_MIN_DP * density && kotlin.math.abs(view.width - view.height) < tolerance)
    }

    private fun isVideo(view: View): Boolean {
        val name = view.javaClass.name
        return name.contains("SurfaceView") || name.contains("TextureView") ||
            name.contains("PlayerView") || name.contains("AspectRatioFrameLayout")
    }

    private fun containsVideo(view: View): Boolean {
        if (isVideo(view)) return true
        if (view is ViewGroup) {
            for (i in 0 until view.childCount) if (containsVideo(view.getChildAt(i))) return true
        }
        return false
    }

    /** A view is protected when it is, or holds, a video surface, or sits next to one (overlay controls). */
    private fun isProtected(view: View): Boolean {
        if (containsVideo(view)) return true
        val parent = view.parent as? ViewGroup ?: return false
        for (i in 0 until parent.childCount) if (isVideo(parent.getChildAt(i))) return true
        return false
    }
}
'''

target = KT / "BulutReferenceScreens.kt"
target.write_text(KOTLIN, encoding="utf-8")
print("wrote " + target.name)

CALL = "BulutVisualSystem.apply(this)"
NEW_CALL = "BulutReferenceScreens.apply(this)"
hooked = []
for path in sorted(KT.glob("*.kt")):
    if path.name in ("BulutVisualSystem.kt", "BulutReferenceScreens.kt"):
        continue
    src = path.read_text(encoding="utf-8")
    if NEW_CALL in src or CALL not in src:
        if NEW_CALL in src:
            hooked.append(path.name)
        continue
    src = src.replace(CALL, CALL + "\n        " + NEW_CALL, 1)
    path.write_text(src, encoding="utf-8")
    hooked.append(path.name)

if "MainActivity.kt" not in hooked:
    raise SystemExit("Reference screens: BulutVisualSystem.apply(this) hook not found in MainActivity.kt")

vs = KT / "BulutReferenceScreens.kt"
vs.write_text(vs.read_text(encoding="utf-8") + "\n// " + MARK + "\n", encoding="utf-8")
print("hooked into: " + ", ".join(hooked))
print("Reference screen look installed. Reference popup, camera engines and click handlers untouched.")
