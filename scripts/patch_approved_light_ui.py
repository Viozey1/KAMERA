from pathlib import Path

BASE = Path("source/bulutkamera-work/app/src/main")
PKG = BASE / "java/com/bulut/kamera"

helper_path = PKG / "BulutVisualSystem.kt"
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
import android.widget.ProgressBar
import android.widget.LinearLayout
import com.google.android.material.textfield.TextInputLayout
import android.text.TextWatcher
import android.text.Editable
import java.util.WeakHashMap

/** Shared dark-blue presentation only. Camera engines and view actions are not changed. */
object BulutVisualSystem {
    private val styled = WeakHashMap<View, Boolean>()
    private val attached = WeakHashMap<Activity, Boolean>()

    fun apply(activity: Activity) {
        activity.window.statusBarColor = Color.rgb(11, 34, 102)
        activity.window.navigationBarColor = Color.rgb(11, 34, 102)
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

    fun applyTo(activity: Activity, root: View) {
        prepareInputs(activity, root)
    }

    fun prepareInputs(activity: Activity, root: View): View {
        wrapTextInputs(activity, root)
        styleTree(activity, root)
        return root
    }

    fun wrapSingleInput(activity: Activity, input: EditText): View {
        val holder = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        holder.addView(input, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT
        ))
        return prepareInputs(activity, holder)
    }

    fun setLoading(button: Button, loading: Boolean, idleText: String = "Bağlan", loadingText: String = "Bağlanılıyor...") {
        button.isEnabled = !loading
        button.text = if (loading) loadingText else idleText
        if (loading) {
            val drawable = ProgressBar(button.context, null, android.R.attr.progressBarStyleSmall).indeterminateDrawable?.mutate()
            drawable?.setTint(Color.WHITE)
            val activity = button.context as? Activity
            val size = activity?.let { dp(it, 16f).toInt() } ?: 48
            drawable?.setBounds(0, 0, size, size)
            button.compoundDrawablePadding = activity?.let { dp(it, 8f).toInt() } ?: 16
            button.setCompoundDrawables(drawable, null, null, null)
        } else {
            button.setCompoundDrawables(null, null, null, null)
        }
    }

    fun statusCard(activity: Activity, messageView: TextView): View {
        val density = activity.resources.displayMetrics.density
        fun px(value: Float) = (value * density).toInt()
        val card = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = android.view.Gravity.CENTER_VERTICAL
            setPadding(px(12f), px(10f), px(12f), px(10f))
            background = GradientDrawable().apply {
                setColor(Color.argb(217, 26, 63, 158))
                cornerRadius = px(12f).toFloat()
                setStroke(px(1f).coerceAtLeast(1), Color.argb(77, 77, 163, 255))
            }
        }
        val icon = TextView(activity).apply {
            text = "ⓘ"
            textSize = 18f
            setTextColor(Color.rgb(108, 184, 255))
        }
        messageView.apply {
            textSize = 12f
            setTextColor(Color.rgb(184, 204, 245))
            maxLines = 2
            ellipsize = android.text.TextUtils.TruncateAt.END
        }
        val detail = TextView(activity).apply {
            text = "Detay"
            textSize = 12f
            setTextColor(Color.rgb(108, 184, 255))
            setPadding(px(10f), px(4f), 0, px(4f))
            visibility = View.GONE
            isClickable = true
            isFocusable = true
        }
        card.addView(icon, LinearLayout.LayoutParams(px(24f), -2))
        card.addView(messageView, LinearLayout.LayoutParams(0, -2, 1f).apply { leftMargin = px(8f) })
        card.addView(detail)
        var expanded = false
        detail.setOnClickListener {
            expanded = !expanded
            messageView.maxLines = if (expanded) Int.MAX_VALUE else 2
            detail.text = if (expanded) "Daha az" else "Detay"
        }
        fun refresh() {
            val value = messageView.text?.toString().orEmpty()
            card.visibility = if (value.isBlank()) View.GONE else View.VISIBLE
            val error = value.contains("hata", true) || value.contains("başarısız", true) || value.contains("failed", true)
            (card.background as? GradientDrawable)?.setStroke(
                px(1f).coerceAtLeast(1),
                if (error) Color.rgb(255, 59, 59) else Color.argb(77, 77, 163, 255)
            )
            messageView.post {
                detail.visibility = if (value.length > 84 || messageView.lineCount > 2) View.VISIBLE else View.GONE
            }
        }
        messageView.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = refresh()
            override fun afterTextChanged(s: Editable?) = Unit
        })
        refresh()
        return card
    }

    private fun wrapTextInputs(activity: Activity, view: View) {
        if (view is TextInputLayout || view !is ViewGroup) return
        var index = 0
        while (index < view.childCount) {
            val child = view.getChildAt(index)
            if (child is EditText && child.parent !is TextInputLayout) {
                val oldParams = child.layoutParams
                val originalHint = child.hint
                val wrapper = TextInputLayout(activity).apply {
                    boxBackgroundMode = TextInputLayout.BOX_BACKGROUND_FILLED
                    setBoxBackgroundColor(BulutTheme.COLOR_SURFACE)
                    setBoxCornerRadii(dp(activity, 12f), dp(activity, 12f), dp(activity, 12f), dp(activity, 12f))
                    setBoxStrokeColorStateList(ColorStateList(
                        arrayOf(intArrayOf(android.R.attr.state_focused), intArrayOf()),
                        intArrayOf(BulutTheme.COLOR_ACCENT, BulutTheme.COLOR_OUTLINE)
                    ))
                    setDefaultHintTextColor(ColorStateList.valueOf(BulutTheme.COLOR_ON_SURFACE_VARIANT))
                    hint = originalHint
                }
                val variation = child.inputType and android.text.InputType.TYPE_MASK_VARIATION
                val password = variation == android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD ||
                    variation == android.text.InputType.TYPE_TEXT_VARIATION_WEB_PASSWORD ||
                    variation == android.text.InputType.TYPE_NUMBER_VARIATION_PASSWORD
                if (password) {
                    wrapper.endIconMode = TextInputLayout.END_ICON_PASSWORD_TOGGLE
                    wrapper.setEndIconTintList(ColorStateList.valueOf(BulutTheme.COLOR_ACCENT))
                }
                view.removeViewAt(index)
                child.hint = null
                child.background = null
                wrapper.addView(child, ViewGroup.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT
                ))
                view.addView(wrapper, index, oldParams)
            } else if (child is ViewGroup) {
                wrapTextInputs(activity, child)
            }
            index++
        }
    }

    private fun dp(activity: Activity, value: Float): Float =
        value * activity.resources.displayMetrics.density

    private fun styleTree(activity: Activity, view: View) {
        if (view.tag == "bulut-video-overlay" || (view !is TextView && (view.background as? GradientDrawable)?.shape == GradientDrawable.OVAL)) return
        if (styled[view] != true) {
            styled[view] = true
            when (view) {
                is EditText -> {
                    view.setTextColor(Color.WHITE)
                    view.setHintTextColor(Color.rgb(184, 204, 245))
                    if (view.parent is TextInputLayout) {
                        view.background = null
                        view.backgroundTintList = null
                    } else {
                        view.background = GradientDrawable().apply {
                            setColor(Color.rgb(26, 63, 158))
                            cornerRadius = dp(activity, 12f)
                            setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.argb(77, 77, 163, 255))
                        }
                        view.backgroundTintList = null
                    }
                }
                is CheckBox -> {
                    view.setTextColor(Color.WHITE)
                    view.buttonTintList = ColorStateList.valueOf(Color.rgb(61, 139, 255))
                }
                is CompoundButton -> {
                    view.setTextColor(Color.WHITE)
                    view.buttonTintList = ColorStateList.valueOf(Color.rgb(61, 139, 255))
                }
                is Button -> {
                    view.setTextColor(Color.WHITE)
                    view.background = GradientDrawable(
                        GradientDrawable.Orientation.TOP_BOTTOM,
                        intArrayOf(Color.rgb(61, 139, 255), Color.rgb(18, 105, 194))
                    ).apply {
                        cornerRadius = dp(activity, 13f)
                        setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.rgb(108, 184, 255))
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
                        view.setTextColor(if (circle) Color.WHITE else Color.WHITE)
                        view.background = GradientDrawable(
                            GradientDrawable.Orientation.TOP_BOTTOM,
                            if (circle) intArrayOf(Color.rgb(61, 139, 255), Color.rgb(108, 184, 255))
                            else intArrayOf(Color.argb(217, 26, 63, 158), Color.argb(217, 26, 63, 158))
                        ).apply {
                            shape = if (circle) GradientDrawable.OVAL else GradientDrawable.RECTANGLE
                            if (!circle) cornerRadius = dp(activity, 12f)
                            setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.argb(77, 77, 163, 255))
                        }
                    } else {
                        view.setTextColor(Color.WHITE)
                    }
                }
                else -> {
                    val bg = view.background
                    if (!containsVideoSurface(view) || view.tag == "bulut-main-screen") {
                        when (bg) {
                            is GradientDrawable -> {
                                if (view.tag == "bulut-nav-active") {
                                    val active = bg.mutate() as GradientDrawable
                                    active.setColor(Color.rgb(61, 139, 255))
                                    active.setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.rgb(108, 184, 255))
                                    view.background = active
                                } else if (view.tag != "bulut-nav" && view.tag != "bulut-main-screen") {
                                    val copy = bg.mutate() as GradientDrawable
                                    copy.colors = if (view.isClickable)
                                        intArrayOf(Color.rgb(26, 63, 158), Color.rgb(26, 63, 158))
                                    else intArrayOf(Color.rgb(26, 63, 158), Color.rgb(26, 63, 158))
                                    copy.setStroke(dp(activity, 1f).toInt().coerceAtLeast(1), Color.argb(77, 77, 163, 255))
                                    if (view.isClickable) copy.cornerRadius = dp(activity, 16f)
                                    view.background = copy
                                }
                            }
                            is ColorDrawable -> {
                                if (Color.luminance(bg.color) < 0.32f && view.tag != "bulut-nav") {
                                    view.setBackgroundColor(Color.rgb(11, 34, 102))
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
'''
# Keep connection-button and status-card behavior outside the theme owner.
behavior_start = helper.index("    fun setLoading(")
behavior_end = helper.index("    private fun wrapTextInputs(", behavior_start)
behavior_methods = helper[behavior_start:behavior_end]
helper = helper[:behavior_start] + helper[behavior_end:]
behavior = """package com.bulut.kamera

import android.app.Activity
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.text.TextWatcher
import android.text.Editable

/** Non-theme UI state helpers; kept separate from BulutTheme. */
object BulutUiBehavior {
    private fun dp(activity: Activity, value: Float): Float =
        value * activity.resources.displayMetrics.density

""" + behavior_methods + """}
"""
(PKG / "BulutUiBehavior.kt").write_text(behavior, encoding="utf-8")

helper_path.write_text(helper, encoding="utf-8")

main_path = PKG / "MainActivity.kt"
if not main_path.exists():
    raise SystemExit("MainActivity.kt missing")
m = main_path.read_text(encoding="utf-8")

old = '''        detailOverlay=FrameLayout(this).apply {
            visibility=View.GONE
            background=GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(6,17,32),Color.rgb(8,25,45),Color.rgb(10,35,61)))
        }'''
new = '''        detailOverlay=FrameLayout(this).apply {
            tag = "bulut-video-overlay"
            visibility=View.GONE
            background=GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(6,17,32),Color.rgb(8,25,45),Color.rgb(10,35,61)))
        }'''
if old not in m:
    raise SystemExit("Camera detail overlay anchor missing")
m = m.replace(old, new, 1)

m = m.replace('''        val screen = FrameLayout(this).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,''', '''        val screen = FrameLayout(this).apply {
            tag = "bulut-main-screen"
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,''', 1)

# Tag nav items by locating their builder rather than relying on formatting-sensitive source text.
nav_builder = m.index("fun navItem(")
nav_return = m.index("return LinearLayout(this).apply {", nav_builder)
nav_line_end = m.index("\n", nav_return)
m = m[:nav_line_end + 1] + '                tag = if (selected) "bulut-nav-active" else "bulut-nav"\n' + m[nav_line_end + 1:]
select_anchor = "            homeScroll.visibility=if(home) View.VISIBLE else View.GONE"
if select_anchor not in m:
    raise SystemExit("Home/Settings selection anchor missing")
m = m.replace(select_anchor, '''            homeNav.tag = if (home) "bulut-nav-active" else "bulut-nav"
            settingsNav.tag = if (!home) "bulut-nav-active" else "bulut-nav"
            fun tintNav(item: LinearLayout, active: Boolean) {
                for (i in 0 until item.childCount) (item.getChildAt(i) as? TextView)?.setTextColor(
                    if (active) Color.WHITE else Color.rgb(91, 116, 145)
                )
            }
            tintNav(homeNav, home)
            tintNav(settingsNav, !home)
''' + select_anchor, 1)

for dark, light in [
    ('intArrayOf(Color.rgb(9,55,126), Color.rgb(22,105,196), Color.rgb(55,151,220))', 'intArrayOf(Color.rgb(239,246,253), Color.rgb(230,241,252), Color.rgb(220,235,250))'),
    ('intArrayOf(Color.rgb(9,55,126),Color.rgb(22,105,196),Color.rgb(55,151,220))', 'intArrayOf(Color.rgb(239,246,253),Color.rgb(230,241,252),Color.rgb(220,235,250))'),
    ('Color.argb(34,255,255,255)', 'Color.rgb(247,251,255)'),
    ('Color.argb(90,255,255,255)', 'Color.rgb(190,215,240)'),
    ('Color.rgb(215,237,255)', 'Color.rgb(91,116,145)'),
]:
    m = m.replace(dark, light)
for method, next_method in [
    ('private fun showBulutAddMenu(', 'private fun showAddCameraScreen('),
    ('private fun showAddCameraIpScreen(', 'private fun showAddCameraP2pScreen('),
    ('private fun showAddCameraP2pScreen(', 'private fun saveCameraProfile(')
]:
    if method in m and next_method in m:
        a, b = m.index(method), m.index(next_method, m.index(method))
        m = m[:a] + m[a:b].replace('setTextColor(Color.WHITE)', 'setTextColor(Color.rgb(18, 54, 92))') + m[b:]

m = m.replace('text = "KAMERALARIM"', 'text = "KAMERALAR"')
m = m.replace('text = "Cihazlarına hızlıca eriş"', 'text = "Kamera görüntüleri"')
m = m.replace("        d.setContentView(panel)\n        d.window?.setBackgroundDrawableResource(android.R.color.transparent)",
              "        d.setContentView(panel)\n        BulutVisualSystem.applyTo(this, panel)\n        d.window?.setBackgroundDrawableResource(android.R.color.transparent)", 1)
m = m.replace("        d.setContentView(box)\n        d.window?.setBackgroundDrawableResource(android.R.color.transparent)",
              "        d.setContentView(box)\n        BulutVisualSystem.applyTo(this, box)\n        d.window?.setBackgroundDrawableResource(android.R.color.transparent)")
m = m.replace("        d.setContentView(ScrollView(this).apply { addView(box) });",
              "        BulutVisualSystem.applyTo(this, box)\n        d.setContentView(ScrollView(this).apply { addView(box) });")

render_start = m.index("    private fun renderSavedCameras() {")
render_end = m.index("    private fun setLive(id: String, live: Boolean) {", render_start)
grid_functions = r'''    private fun renderSavedCameras() {
        if (!::savedCamerasView.isInitialized) return
        savedCamerasView.removeAllViews()
        val profiles = cameraRepository.all()
        if (::emptyHomeView.isInitialized) emptyHomeView.visibility = if (profiles.isEmpty()) View.VISIBLE else View.GONE
        val density = resources.displayMetrics.density
        fun dp(v: Int) = (v * density).toInt()
        savedCamerasView.orientation = LinearLayout.VERTICAL
        savedCamerasView.setPadding(dp(14), dp(8), dp(14), dp(18))
        profiles.chunked(2).forEach { pair ->
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = android.view.Gravity.TOP
            }
            pair.forEachIndexed { index, profile ->
                val card = buildCameraCard(profile)
                row.addView(card, LinearLayout.LayoutParams(0, dp(154), 1f).apply {
                    if (index == 0) rightMargin = dp(6) else leftMargin = dp(6)
                })
            }
            if (pair.size == 1) row.addView(View(this), LinearLayout.LayoutParams(0, dp(154), 1f))
            savedCamerasView.addView(row, LinearLayout.LayoutParams(-1, dp(154)).apply {
                bottomMargin = dp(10)
            })
        }
    }

    private fun buildCameraCard(profile: CameraProfile): View {
        val density = resources.displayMetrics.density
        fun dp(v: Int) = (v * density).toInt()
        val isConnected = getSharedPreferences("bulut_live", 0).getBoolean(profile.id, false)
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = android.view.Gravity.TOP
            setPadding(dp(12), dp(12), dp(12), dp(10))
            background = GradientDrawable().apply {
                setColor(Color.WHITE)
                cornerRadius = 18f * density
                setStroke(dp(1), Color.rgb(195, 218, 241))
            }
            elevation = 2f * density
            isClickable = true
            isFocusable = true
            setOnClickListener { openSavedCamera(profile) }
        }
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = android.view.Gravity.CENTER_VERTICAL
        }
        val iconTile = FrameLayout(this).apply {
            background = GradientDrawable().apply {
                setColor(Color.rgb(231, 243, 255))
                cornerRadius = 14f * density
                setStroke(dp(1), Color.rgb(195, 218, 241))
            }
            addView(TextView(this@MainActivity).apply {
                text = "◉"
                textSize = 25f
                gravity = android.view.Gravity.CENTER
                setTextColor(Color.rgb(22, 119, 223))
            }, FrameLayout.LayoutParams(-1, -1))
        }
        header.addView(iconTile, LinearLayout.LayoutParams(dp(46), dp(46)))
        header.addView(View(this), LinearLayout.LayoutParams(0, 1, 1f))
        val more = TextView(this).apply {
            text = "⋮"
            textSize = 24f
            gravity = android.view.Gravity.CENTER
            setTextColor(Color.rgb(91, 116, 145))
            contentDescription = "${profile.name} seçenekleri"
            setOnClickListener { anchor ->
                PopupMenu(this@MainActivity, anchor).apply {
                    menu.add(if (profile.isFavorite) "Favorilerden çıkar" else "Favorilere ekle")
                    menu.add("Sil")
                    setOnMenuItemClickListener { item ->
                        when (item.title.toString()) {
                            "Favorilere ekle", "Favorilerden çıkar" -> {
                                cameraRepository.setFavorite(profile.id, !profile.isFavorite)
                                renderSavedCameras()
                            }
                            "Sil" -> android.app.AlertDialog.Builder(this@MainActivity, R.style.BulutDialog)
                                .setTitle("Kamerayı sil")
                                .setMessage("${profile.name} kayıtlı kameralardan silinsin mi?")
                                .setNegativeButton("Vazgeç", null)
                                .setPositiveButton("Sil") { _, _ ->
                                    cameraRepository.delete(profile.id)
                                    renderSavedCameras()
                                }.show()
                        }
                        true
                    }
                    show()
                }
            }
        }
        header.addView(more, LinearLayout.LayoutParams(dp(30), dp(44)))
        card.addView(header, LinearLayout.LayoutParams(-1, dp(46)))
        card.addView(TextView(this).apply {
            text = profile.name
            textSize = 14f
            setTextColor(Color.rgb(18, 54, 92))
            setTypeface(null, android.graphics.Typeface.BOLD)
            maxLines = 1
            ellipsize = android.text.TextUtils.TruncateAt.END
            setPadding(0, dp(11), 0, 0)
        })
        val meta = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = android.view.Gravity.CENTER_VERTICAL
            setPadding(0, dp(8), 0, 0)
        }
        meta.addView(View(this).apply {
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(if (isConnected) Color.rgb(28, 177, 119) else Color.rgb(137, 155, 176))
            }
        }, LinearLayout.LayoutParams(dp(7), dp(7)))
        meta.addView(TextView(this).apply {
            text = if (isConnected) "Bağlı" else "Çevrimdışı"
            textSize = 10f
            setTextColor(if (isConnected) Color.rgb(20, 137, 92) else Color.rgb(103, 125, 150))
            setPadding(dp(5), 0, dp(5), 0)
            maxLines = 1
        })
        meta.addView(TextView(this).apply {
            text = if (profile.isP2p) "P2P" else "IP"
            textSize = 9f
            setTextColor(Color.rgb(22, 119, 223))
            setPadding(dp(6), dp(3), dp(6), dp(3))
            background = GradientDrawable().apply {
                setColor(Color.rgb(231, 243, 255))
                cornerRadius = 7f * density
            }
        })
        card.addView(meta)
        return card
    }

'''
m = m[:render_start] + grid_functions + m[render_end:]
# Use the shared loading-button behavior only during an actual connection attempt.
mark_anchor = "    private fun markLive() {"
if mark_anchor not in m:
    raise SystemExit("markLive anchor missing")
m = m.replace(mark_anchor, mark_anchor + '\n        BulutUiBehavior.setLoading(connectBtn, false, "Bağlan")\n        connectBtn.text = "Durdur"', 1)
start_anchor = "    private fun startPlayback() {"
start_index = m.index(start_anchor)
stop_index = m.index("    private fun stopPlayback(", start_index)
start_body = m[start_index:stop_index]
if 'connectBtn.text = "Durdur"' not in start_body:
    raise SystemExit("startPlayback button anchor missing")
start_body = start_body.replace('connectBtn.text = "Durdur"', 'BulutUiBehavior.setLoading(connectBtn, true, "Bağlan", "Bağlanılıyor...")', 1)
m = m[:start_index] + start_body + m[stop_index:]
m = m.replace('connectBtn.text = "Baglan"', 'BulutUiBehavior.setLoading(connectBtn, false, "Baglan")')
m = m.replace('connectBtn.text = "Bağlan"', 'BulutUiBehavior.setLoading(connectBtn, false, "Bağlan")')

m = m.replace("dvripTestBtn, connectBtn, statusView, playerView)", "dvripTestBtn, connectBtn, BulutUiBehavior.statusCard(this, statusView), playerView)", 1)
# Keep the app mark and title fully visible on narrow and scaled displays.
m = m.replace(
    'labels.addView(TextView(this@MainActivity).apply { text="Bulut Kamera"; textSize = BulutTheme.TEXT_SIZE_21_SP; setTextColor(BulutTheme.COLOR_ON_SURFACE_VARIANT); setTypeface(null, android.graphics.Typeface.BOLD) })',
    'labels.addView(TextView(this@MainActivity).apply { text="Bulut Kamera"; textSize = BulutTheme.TEXT_SIZE_21_SP; includeFontPadding = false; maxLines = 1; ellipsize = android.text.TextUtils.TruncateAt.END; setTextColor(BulutTheme.COLOR_ON_SURFACE); setTypeface(null, android.graphics.Typeface.BOLD) })',
    1
)
m = m.replace(
    'labels.addView(TextView(this@MainActivity).apply { text="AKILLI GÖZETİM MERKEZİ"; textSize = BulutTheme.TEXT_SIZE_10_SP; letterSpacing=0.10f; setTextColor(BulutTheme.COLOR_ACCENT) })',
    'labels.addView(TextView(this@MainActivity).apply { text="AKILLI GÖZETİM MERKEZİ"; textSize = BulutTheme.TEXT_SIZE_10_SP; includeFontPadding = false; maxLines = 1; ellipsize = android.text.TextUtils.TruncateAt.END; letterSpacing=0.10f; setTextColor(BulutTheme.COLOR_ACCENT) })',
    1
)
m = m.replace('            addView(labels)\n        }\n        (updateBtn.parent as? ViewGroup)?.removeView(updateBtn)',
              '            addView(labels, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))\n        }\n        (updateBtn.parent as? ViewGroup)?.removeView(updateBtn)', 1)
m = m.replace(
    'labels.addView(TextView(this@MainActivity).apply { text="Bulut Kamera"; textSize=21f; setTextColor(Color.rgb(244,249,255)); setTypeface(null, android.graphics.Typeface.BOLD) })',
    'labels.addView(TextView(this@MainActivity).apply { text="Bulut Kamera"; textSize=21f; includeFontPadding=false; maxLines=1; ellipsize=android.text.TextUtils.TruncateAt.END; setTextColor(Color.WHITE); setTypeface(null, android.graphics.Typeface.BOLD) })',
    1
)
m = m.replace(
    'labels.addView(TextView(this@MainActivity).apply { text="AKILLI GÖZETİM MERKEZİ"; textSize=10f; letterSpacing=0.10f; setTextColor(Color.rgb(133,177,216)) })',
    'labels.addView(TextView(this@MainActivity).apply { text="AKILLI GÖZETİM MERKEZİ"; textSize=10f; includeFontPadding=false; maxLines=1; ellipsize=android.text.TextUtils.TruncateAt.END; letterSpacing=0.10f; setTextColor(Color.rgb(108,184,255)) })',
    1
)
m = m.replace('.setView(fields)', '.setView(BulutVisualSystem.prepareInputs(this, fields))')
m = m.replace('.setView(password)', '.setView(BulutVisualSystem.wrapSingleInput(this, password))')
m = m.replace('.setView(nameInput)', '.setView(BulutVisualSystem.wrapSingleInput(this, nameInput))')
m = m.replace(
    'setPadding(24, 8, 24, 8)',
    'setPadding((BulutTheme.DP_24 * resources.displayMetrics.density).toInt(), (BulutTheme.DP_8 * resources.displayMetrics.density).toInt(), (BulutTheme.DP_24 * resources.displayMetrics.density).toInt(), (BulutTheme.DP_8 * resources.displayMetrics.density).toInt())'
)
m = m.replace(
    'setPadding(4, 0, 4, pad / 2)',
    'setPadding((BulutTheme.DP_4 * resources.displayMetrics.density).toInt(), 0, (BulutTheme.DP_4 * resources.displayMetrics.density).toInt(), pad / 2)'
)
m = m.replace(
    'setPadding(4, 4, 4, 8)',
    'setPadding((BulutTheme.DP_4 * resources.displayMetrics.density).toInt(), (BulutTheme.DP_4 * resources.displayMetrics.density).toInt(), (BulutTheme.DP_4 * resources.displayMetrics.density).toInt(), (BulutTheme.DP_8 * resources.displayMetrics.density).toInt())'
)
m = m.replace(
    'setMargins(3, 3, 3, 3)',
    'setMargins((BulutTheme.DP_3 * resources.displayMetrics.density).toInt(), (BulutTheme.DP_3 * resources.displayMetrics.density).toInt(), (BulutTheme.DP_3 * resources.displayMetrics.density).toInt(), (BulutTheme.DP_3 * resources.displayMetrics.density).toInt())'
)
m = m.replace(
    'setMargins(1, 1, 1, 1)',
    'setMargins((BulutTheme.DP_1 * resources.displayMetrics.density).toInt(), (BulutTheme.DP_1 * resources.displayMetrics.density).toInt(), (BulutTheme.DP_1 * resources.displayMetrics.density).toInt(), (BulutTheme.DP_1 * resources.displayMetrics.density).toInt())'
)
m = m.replace(
    'LinearLayout.LayoutParams(0, 1, 1f)',
    'LinearLayout.LayoutParams(0, (BulutTheme.DP_1 * resources.displayMetrics.density).toInt(), 1f)'
)
main_path.write_text(m, encoding="utf-8")

for name in ["CameraBackupActivity.kt", "RecordingLibraryActivity.kt"]:
    p = PKG / name
    if not p.exists():
        raise SystemExit(f"{name} missing")
    t = p.read_text(encoding="utf-8")
    t = t.replace('intArrayOf(Color.rgb(10,57,130), Color.rgb(18,101,197), Color.rgb(48,145,218))',
                  'intArrayOf(Color.rgb(239,246,253), Color.rgb(230,241,252), Color.rgb(220,235,250))')
    t = t.replace('intArrayOf(Color.rgb(10,57,130),Color.rgb(18,101,197),Color.rgb(48,145,218))',
                  'intArrayOf(Color.rgb(239,246,253),Color.rgb(230,241,252),Color.rgb(220,235,250))')
    t = t.replace('Color.rgb(220,239,255)', 'Color.rgb(64,91,121)')
    t = t.replace('0xffdceeff.toInt()', '0xff405b79.toInt()')
    t = t.replace('Color.argb(42,255,255,255)', 'Color.rgb(255,255,255)')
    t = t.replace('Color.argb(90,255,255,255)', 'Color.rgb(195,218,241)')
    t = t.replace('Color.argb(110,255,255,255)', 'Color.rgb(195,218,241)')
    t = t.replace('setTextColor(-1)', 'setTextColor(Color.rgb(18,54,92))')
    t = t.replace('AlertDialog.Builder(this@RecordingLibraryActivity)',
                  'AlertDialog.Builder(this@RecordingLibraryActivity, R.style.BulutDialog)')
    t = t.replace('.setView(input)', '.setView(BulutVisualSystem.wrapSingleInput(this, input))')
    p.write_text(t, encoding="utf-8")

values = BASE / "res/values/bulut_dialog.xml"
if not values.exists():
    raise SystemExit("Bulut dialog style resource missing")
x = values.read_text(encoding="utf-8")
x = x.replace('<item name="android:textColorPrimary">#FFFFFF</item>', '<item name="android:textColorPrimary">#12365C</item>')
x = x.replace('<item name="android:textColorSecondary">#D7EDFF</item>', '<item name="android:textColorSecondary">#5B7491</item>')
x = x.replace('<item name="android:colorAccent">#9DD8FF</item>', '<item name="android:colorAccent">#1677DF</item>')
x = x.replace('<item name="android:textColor">#FFFFFF</item>', '<item name="android:textColor">#12365C</item>')
values.write_text(x, encoding="utf-8")

dialog_bg = BASE / "res/drawable/bulut_dialog_bg.xml"
if not dialog_bg.exists():
    raise SystemExit("Bulut dialog background missing")
x = dialog_bg.read_text(encoding="utf-8").replace("#09377E", "#EFF6FD").replace("#1669C4", "#E6F1FC").replace("#3797DC", "#DCEBFA")
dialog_bg.write_text(x, encoding="utf-8")

bubble = BASE / "res/drawable/bulut_bubble.xml"
if bubble.exists():
    x = bubble.read_text(encoding="utf-8").replace("#26FFFFFF", "#E7F2FD").replace("#64FFFFFF", "#B7D5F2")
    bubble.write_text(x, encoding="utf-8")

onvif = PKG / "OnvifPtzActivity.kt"
if onvif.exists():
    x = onvif.read_text(encoding="utf-8").replace(
        'android.app.AlertDialog.Builder(this).setTitle("Mevcut konumu kaydet")',
        'android.app.AlertDialog.Builder(this, R.style.BulutDialog).setTitle("Mevcut konumu kaydet")'
    )
    x = x.replace('.setView(input)', '.setView(BulutVisualSystem.wrapSingleInput(this, input))')
    onvif.write_text(x, encoding="utf-8")

manifest = BASE / "AndroidManifest.xml"
if not manifest.exists():
    raise SystemExit("AndroidManifest.xml missing")
manifest_text = manifest.read_text(encoding="utf-8")
manifest_text = manifest_text.replace(
    "@style/Theme.Material3.DayNight.NoActionBar",
    "@style/Theme.Material3.Light.NoActionBar"
)
manifest.write_text(manifest_text, encoding="utf-8")

print("Applied approved light-blue UI to all native screens, custom dialogs, and equal two-column home camera tiles.")
