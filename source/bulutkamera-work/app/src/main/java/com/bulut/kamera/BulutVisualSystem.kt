package com.bulut.kamera

import android.app.Activity
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.GradientDrawable
import android.content.res.ColorStateList
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.CheckBox
import android.widget.CompoundButton
import android.widget.EditText
import android.widget.TextView
import java.util.WeakHashMap

/** Shared light-blue presentation only. Camera engines and view actions are not changed. */
object BulutVisualSystem {
    private val styled = WeakHashMap<View, Boolean>()
    private val attached = WeakHashMap<Activity, Boolean>()

    fun apply(activity: Activity) {
        activity.window.statusBarColor = Color.rgb(239, 246, 253)
        activity.window.navigationBarColor = Color.WHITE
        activity.window.decorView.systemUiVisibility = activity.window.decorView.systemUiVisibility or
            View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR or View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
        val decor = activity.window.decorView
        if (attached[activity] != true) {
            attached[activity] = true
            decor.viewTreeObserver.addOnGlobalLayoutListener { styleTree(activity, decor) }
        }
        styleTree(activity, decor)
    }

    fun applyTo(activity: Activity, root: View) {
        styleTree(activity, root)
    }

    private fun dp(activity: Activity, value: Float): Float =
        value * activity.resources.displayMetrics.density

    private fun styleTree(activity: Activity, view: View) {
        if (view.tag == "bulut-video-overlay") return
        if (styled[view] != true) {
            styled[view] = true
            when (view) {
                is EditText -> {
                    view.setTextColor(Color.rgb(18, 54, 92))
                    view.setHintTextColor(Color.rgb(111, 137, 164))
                    view.background = GradientDrawable().apply {
                        setColor(Color.WHITE)
                        cornerRadius = dp(activity, 12f)
                        setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.rgb(190, 215, 240))
                    }
                    view.backgroundTintList = null
                }
                is CheckBox -> {
                    view.setTextColor(Color.rgb(25, 61, 98))
                    view.buttonTintList = ColorStateList.valueOf(Color.rgb(36, 139, 225))
                }
                is CompoundButton -> {
                    view.setTextColor(Color.rgb(25, 61, 98))
                    view.buttonTintList = ColorStateList.valueOf(Color.rgb(36, 139, 225))
                }
                is Button -> {
                    view.setTextColor(Color.WHITE)
                    view.background = GradientDrawable(
                        GradientDrawable.Orientation.TOP_BOTTOM,
                        intArrayOf(Color.rgb(36, 139, 225), Color.rgb(18, 105, 194))
                    ).apply {
                        cornerRadius = dp(activity, 13f)
                        setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.rgb(91, 169, 231))
                    }
                    view.stateListAnimator = null
                }
                is TextView -> {
                    val lightText = Color.luminance(view.currentTextColor) > 0.58f
                    val activeNav = (view.parent as? View)?.tag == "bulut-nav-active"
                    if (activeNav) {
                        view.setTextColor(Color.WHITE)
                    } else if (view.isClickable && view.background != null) {
                        val circle = view.text.toString().trim() == "+"
                        view.setTextColor(if (circle) Color.WHITE else Color.rgb(18, 54, 92))
                        view.background = GradientDrawable(
                            GradientDrawable.Orientation.TOP_BOTTOM,
                            if (circle) intArrayOf(Color.rgb(45, 151, 235), Color.rgb(17, 105, 195))
                            else intArrayOf(Color.rgb(231, 243, 255), Color.rgb(220, 237, 253))
                        ).apply {
                            shape = if (circle) GradientDrawable.OVAL else GradientDrawable.RECTANGLE
                            if (!circle) cornerRadius = dp(activity, 12f)
                            setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.rgb(190, 215, 240))
                        }
                    } else if (lightText) {
                        view.setTextColor(Color.rgb(18, 54, 92))
                    }
                }
                else -> {
                    val bg = view.background
                    if (!containsVideoSurface(view) || view.tag == "bulut-main-screen") {
                        when (bg) {
                            is GradientDrawable -> {
                                if (view.tag == "bulut-nav-active") {
                                    val active = bg.mutate() as GradientDrawable
                                    active.setColor(Color.rgb(34, 132, 218))
                                    active.setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.rgb(91, 169, 231))
                                    view.background = active
                                } else if (view.tag != "bulut-nav") {
                                    val copy = bg.mutate() as GradientDrawable
                                    copy.colors = if (view.isClickable)
                                        intArrayOf(Color.rgb(231, 243, 255), Color.rgb(220, 237, 253))
                                    else intArrayOf(Color.WHITE, Color.rgb(242, 248, 255))
                                    copy.setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.rgb(195, 218, 241))
                                    if (view.isClickable) copy.cornerRadius = dp(activity, 16f)
                                    view.background = copy
                                }
                            }
                            is ColorDrawable -> {
                                if (Color.luminance(bg.color) < 0.32f && view.tag != "bulut-nav") {
                                    view.setBackgroundColor(Color.rgb(239, 246, 253))
                                }
                            }
                        }
                    }
                }
            }
        }
        if (view is ViewGroup) {
            for (i in 0 until view.childCount) styleTree(activity, view.getChildAt(i))
        }
    }

    private fun containsVideoSurface(view: View): Boolean {
        val name = view.javaClass.name
        if (name.contains("SurfaceView") || name.contains("TextureView") ||
            name.contains("PlayerView") || name.contains("AspectRatioFrameLayout")) return true
        if (view is ViewGroup) {
            for (i in 0 until view.childCount) {
                if (containsVideoSurface(view.getChildAt(i))) return true
            }
        }
        return false
    }
}
