from pathlib import Path
import re

pkg = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
if not pkg.exists():
    raise SystemExit("Camera package not found")

helper = r'''package com.bulut.kamera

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

/** Shared restrained blue styling. No actions, IDs, positions or camera engines are changed. */
object BulutVisualSystem {
    private val styled = WeakHashMap<View, Boolean>()
    private val attached = WeakHashMap<Activity, Boolean>()

    fun apply(activity: Activity) {
        activity.window.statusBarColor = Color.rgb(5, 22, 48)
        activity.window.navigationBarColor = Color.rgb(8, 43, 91)
        val decor = activity.window.decorView
        if (attached[activity] != true) {
            attached[activity] = true
            decor.viewTreeObserver.addOnGlobalLayoutListener { styleTree(activity, decor) }
        }
        styleTree(activity, decor)
    }

    private fun dp(activity: Activity, value: Float): Float =
        value * activity.resources.displayMetrics.density

    private fun styleTree(activity: Activity, view: View) {
        if (styled[view] != true) {
            styled[view] = true
            when (view) {
                is EditText -> {
                    view.setTextColor(Color.rgb(226, 241, 255))
                    view.setHintTextColor(Color.rgb(127, 169, 211))
                    view.background = GradientDrawable().apply {
                        setColor(Color.rgb(5, 28, 62))
                        cornerRadius = dp(activity, 12f)
                        setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.rgb(35, 112, 190))
                    }
                    view.backgroundTintList = null
                }
                is CheckBox -> {
                    view.setTextColor(Color.rgb(218, 237, 255))
                    view.buttonTintList = ColorStateList.valueOf(Color.rgb(67, 165, 238))
                }
                is CompoundButton -> {
                    view.setTextColor(Color.rgb(218, 237, 255))
                    view.buttonTintList = ColorStateList.valueOf(Color.rgb(67, 165, 238))
                }
                is Button -> {
                    view.setTextColor(Color.rgb(235, 246, 255))
                    view.background = GradientDrawable(
                        GradientDrawable.Orientation.TOP_BOTTOM,
                        intArrayOf(Color.rgb(20, 103, 190), Color.rgb(10, 70, 142))
                    ).apply {
                        cornerRadius = dp(activity, 13f)
                        setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.rgb(49, 139, 213))
                    }
                    view.stateListAnimator = null
                }
                is TextView -> {
                    val c = view.currentTextColor
                    val r = Color.red(c)
                    val g = Color.green(c)
                    val b = Color.blue(c)
                    val neutral = (r > 210 && g > 210 && b > 210) || (r < 55 && g < 55 && b < 55)
                    if (neutral) view.setTextColor(Color.rgb(220, 238, 255))
                    if (view.isClickable && view.background != null) {
                        val lp = view.layoutParams
                        val circle = view.text.toString().trim() == "+" ||
                            (lp != null && lp.width > 0 && lp.height > 0 &&
                                kotlin.math.abs(lp.width - lp.height) < dp(activity, 8f)) ||
                            (view.width > dp(activity, 42f) &&
                                kotlin.math.abs(view.width - view.height) < dp(activity, 8f))
                        view.background = GradientDrawable(
                            GradientDrawable.Orientation.TOP_BOTTOM,
                            if (circle) intArrayOf(Color.rgb(67, 165, 238), Color.rgb(28, 112, 194))
                            else intArrayOf(Color.rgb(17, 91, 172), Color.rgb(9, 61, 126))
                        ).apply {
                            shape = if (circle) GradientDrawable.OVAL else GradientDrawable.RECTANGLE
                            if (!circle) cornerRadius = dp(activity, 12f)
                            setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.rgb(55, 145, 218))
                        }
                    }
                }
                else -> {
                    val bg = view.background
                    if (!containsVideoSurface(view)) {
                        when (bg) {
                            is GradientDrawable -> {
                                val copy = bg.mutate() as GradientDrawable
                                val colors = if (view.isClickable)
                                    intArrayOf(Color.rgb(15, 61, 119), Color.rgb(18, 82, 151))
                                else intArrayOf(Color.rgb(6, 27, 59), Color.rgb(9, 48, 96))
                                copy.colors = colors
                                copy.setStroke(dp(activity, 1f).toInt().coerceAtLeast(1),
                                    if (view.isClickable) Color.argb(150, 67, 165, 238)
                                    else Color.argb(95, 54, 126, 194))
                                if (view.isClickable) copy.cornerRadius = dp(activity, 16f)
                                view.background = copy
                            }
                            is ColorDrawable -> {
                                val c = bg.color
                                val light = Color.red(c) > 225 && Color.green(c) > 225 && Color.blue(c) > 225
                                if (light) view.setBackgroundColor(Color.rgb(7, 34, 73))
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
'''
(pkg / "BulutVisualSystem.kt").write_text(helper, encoding="utf-8")

patched = []
pattern = re.compile(r"class\s+\w+\s*:\s*[A-Za-z0-9_.]*(?:Activity|AppCompatActivity|ComponentActivity)\s*\(")
for path in pkg.glob("*.kt"):
    if path.name == "BulutVisualSystem.kt":
        continue
    source = path.read_text(encoding="utf-8")
    if not pattern.search(source):
        continue
    call = "BulutVisualSystem.apply(this)"
    if call in source:
        continue
    if "override fun onContentChanged()" in source:
        if "super.onContentChanged()" not in source:
            raise SystemExit("Existing onContentChanged lacks super call in " + path.name)
        source = source.replace("super.onContentChanged()", "super.onContentChanged()\n        " + call, 1)
    else:
        end = source.rfind("}")
        if end < 0:
            raise SystemExit("Activity class closing brace missing in " + path.name)
        method = "\n    override fun onContentChanged() {\n        super.onContentChanged()\n        " + call + "\n    }\n"
        source = source[:end] + method + source[end:]
    path.write_text(source, encoding="utf-8")
    patched.append(path.name)

if "MainActivity.kt" not in patched:
    raise SystemExit("MainActivity was not patched")
print("Installed shared blue visual system; patched activities: " + ", ".join(sorted(patched)))
