from pathlib import Path

p = Path('source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt')
s = p.read_text(encoding='utf-8')

anchor = '''        listOf(updateBtn, modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner, hostInput, portInput, rtspPathInput, channelInput,
            userInput, passInput, subCheck, discoverBtn, saveCameraBtn, savedCamerasView, multiViewBtn, multiCameraGrid, dvripTestBtn, connectBtn, statusView, playerView)
            .forEach { root.addView(it) }
'''
if 'text = "KAMERALARIM"' not in s:
    if anchor not in s:
        raise SystemExit('Root view assembly anchor missing')
    s = s.replace(anchor, anchor + '''        val cameraSectionHeader = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding((22 * resources.displayMetrics.density).toInt(), (18 * resources.displayMetrics.density).toInt(), 0, (8 * resources.displayMetrics.density).toInt())
            addView(TextView(this@MainActivity).apply {
                text = "KAMERALARIM"
                textSize = 12f
                letterSpacing = 0.12f
                setTextColor(Color.rgb(126, 181, 231))
                setTypeface(null, android.graphics.Typeface.BOLD)
            })
            addView(TextView(this@MainActivity).apply {
                text = "Cihazlarına hızlıca eriş"
                textSize = 21f
                setTextColor(Color.rgb(239, 247, 255))
                setTypeface(null, android.graphics.Typeface.BOLD)
                setPadding(0, (4 * resources.displayMetrics.density).toInt(), 0, 0)
            })
        }
        root.addView(cameraSectionHeader, root.indexOfChild(savedCamerasView))
''', 1)

old_screen = '''        window.statusBarColor = Color.rgb(11, 62, 145)
        window.navigationBarColor = Color.rgb(67, 165, 238)
        val screen = FrameLayout(this).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(11,62,145), Color.rgb(18,101,197), Color.rgb(67,165,238)))
        }
'''
new_screen = '''        window.statusBarColor = Color.rgb(5, 15, 29)
        window.navigationBarColor = Color.rgb(5, 15, 29)
        val screen = FrameLayout(this).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(6, 17, 32), Color.rgb(8, 25, 45), Color.rgb(10, 35, 61)))
        }
'''
if old_screen in s:
    s = s.replace(old_screen, new_screen, 1)
elif 'intArrayOf(Color.rgb(6, 17, 32), Color.rgb(8, 25, 45), Color.rgb(10, 35, 61))' not in s:
    raise SystemExit('Home canvas theme anchor missing')

s = s.replace('setColor(Color.argb(34,255,255,255)); cornerRadius=14f*density',
              'setColor(Color.rgb(13, 48, 82)); cornerRadius=15f*density; setStroke((1*density).toInt(), Color.rgb(34, 91, 139))', 1)
s = s.replace('text="Bulut Kamera"; textSize=22f; setTextColor(Color.WHITE)',
              'text="Bulut Kamera"; textSize=21f; setTextColor(Color.rgb(244,249,255))', 1)
s = s.replace('text="Güvenli kamera bağlantısı"; textSize=13f; setTextColor(Color.rgb(216,235,255))',
              'text="AKILLI GÖZETİM MERKEZİ"; textSize=10f; letterSpacing=0.10f; setTextColor(Color.rgb(133,177,216))', 1)
s = s.replace('setTextColor(Color.rgb(23,100,184))\n            background = GradientDrawable().apply { shape=GradientDrawable.OVAL; setColor(Color.rgb(245,250,255)) }',
              'setTextColor(Color.WHITE)\n            background = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(Color.rgb(47,174,255), Color.rgb(20,119,220))).apply { shape=GradientDrawable.OVAL; setStroke((1*density).toInt(), Color.rgb(125,211,255)) }', 1)

s = s.replace('setColor(Color.argb(222,9,24,48)); cornerRadius=28f*density\n                setStroke((1*density).toInt(),Color.argb(95,190,225,255))',
              'setColor(Color.rgb(8, 20, 36)); cornerRadius=25f*density\n                setStroke((1*density).toInt(),Color.rgb(31, 65, 99))', 1)
s = s.replace('Color.rgb(205,225,245)', 'Color.rgb(139, 166, 195)')
s = s.replace('Color.rgb(35,112,220)', 'Color.rgb(24, 132, 220)')
s = s.replace('FrameLayout.LayoutParams((236*density).toInt(),(70*density).toInt()',
              'FrameLayout.LayoutParams((252*density).toInt(),(66*density).toInt()', 1)

start = s.index('    private fun renderSavedCameras() {')
end = s.index('    private fun setLive(id: String, live: Boolean) {', start)
replacement = r'''    private fun renderSavedCameras() {
        if (!::savedCamerasView.isInitialized) return
        savedCamerasView.removeAllViews()
        val profiles = cameraRepository.all()
        if (::emptyHomeView.isInitialized) emptyHomeView.visibility = if (profiles.isEmpty()) View.VISIBLE else View.GONE
        val density = resources.displayMetrics.density
        fun dp(v: Int) = (v * density).toInt()
        savedCamerasView.setPadding(dp(18), dp(8), dp(18), dp(18))
        profiles.forEach { profile ->
            val card = buildCameraCard(profile)
            savedCamerasView.addView(card, LinearLayout.LayoutParams(-1, dp(94)).apply {
                bottomMargin = dp(12)
            })
        }
    }

    private fun buildCameraCard(profile: CameraProfile): View {
        val density = resources.displayMetrics.density
        fun dp(v: Int) = (v * density).toInt()
        val isConnected = getSharedPreferences("bulut_live", 0).getBoolean(profile.id, false)
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = android.view.Gravity.CENTER_VERTICAL
            setPadding(dp(13), dp(10), dp(13), dp(10))
            background = GradientDrawable().apply {
                setColor(Color.rgb(13, 31, 52))
                cornerRadius = 21f * density
                setStroke(dp(1), Color.rgb(31, 66, 101))
            }
            tag = "bulut-modern"
            elevation = 2f * density
            isClickable = true
            isFocusable = true
            setOnClickListener { openSavedCamera(profile) }
        }
        val iconTile = FrameLayout(this).apply {
            background = GradientDrawable().apply {
                setColor(Color.rgb(12, 53, 88))
                cornerRadius = 16f * density
                setStroke(dp(1), Color.rgb(30, 93, 143))
            }
            addView(TextView(this@MainActivity).apply {
                text = "◉"
                textSize = 29f
                gravity = android.view.Gravity.CENTER
                setTextColor(Color.rgb(74, 183, 255))
            }, FrameLayout.LayoutParams(-1, -1))
        }
        card.addView(iconTile, LinearLayout.LayoutParams(dp(58), dp(58)))

        val details = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = android.view.Gravity.CENTER_VERTICAL
            setPadding(dp(13), 0, dp(5), 0)
        }
        details.addView(TextView(this).apply {
            text = profile.name
            textSize = 15f
            setTextColor(Color.rgb(239, 247, 255))
            setTypeface(null, android.graphics.Typeface.BOLD)
            maxLines = 1
            ellipsize = android.text.TextUtils.TruncateAt.END
        })
        val meta = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = android.view.Gravity.CENTER_VERTICAL
            setPadding(0, dp(7), 0, 0)
        }
        meta.addView(View(this).apply {
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(if (isConnected) Color.rgb(60, 220, 145) else Color.rgb(118, 139, 160))
            }
        }, LinearLayout.LayoutParams(dp(7), dp(7)))
        meta.addView(TextView(this).apply {
            text = if (isConnected) "Bağlı" else "Bağlantı bekleniyor"
            textSize = 11f
            setTextColor(if (isConnected) Color.rgb(112, 231, 177) else Color.rgb(143, 166, 190))
            setPadding(dp(6), 0, dp(9), 0)
            maxLines = 1
        })
        meta.addView(TextView(this).apply {
            text = if (profile.isP2p) "P2P" else "IP  •  ${profile.brand}"
            textSize = 9f
            setTextColor(Color.rgb(133, 194, 235))
            setPadding(dp(7), dp(4), dp(7), dp(4))
            background = GradientDrawable().apply {
                setColor(Color.rgb(15, 48, 77))
                cornerRadius = 9f * density
                setStroke(dp(1), Color.rgb(31, 79, 117))
            }
        })
        details.addView(meta)
        card.addView(details, LinearLayout.LayoutParams(0, -1, 1f))

        val more = TextView(this).apply {
            text = "⋮"
            textSize = 25f
            gravity = android.view.Gravity.CENTER
            setTextColor(Color.rgb(133, 166, 198))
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
        card.addView(more, LinearLayout.LayoutParams(dp(34), dp(54)))
        return card
    }

'''
s = s[:start] + replacement + s[end:]

start = s.index('    private fun buildCameraDetailOverlay(')
end = s.index('    private val SNAPSHOT_CREATE_REQUEST', start)
segment = s[start:end]
segment = segment.replace('intArrayOf(Color.rgb(11,62,145),Color.rgb(18,101,197),Color.rgb(67,165,238))',
                          'intArrayOf(Color.rgb(6,17,32),Color.rgb(8,25,45),Color.rgb(10,35,61))')
segment = segment.replace('Color.rgb(42,139,208),Color.rgb(18,84,158),Color.rgb(4,27,67)',
                          'Color.rgb(13,43,70),Color.rgb(8,27,47),Color.rgb(3,13,25)')
segment = segment.replace('Color.argb(38,255,255,255)', 'Color.rgb(15,48,77)')
segment = segment.replace('Color.argb(55,255,255,255)', 'Color.rgb(18,62,98)')
segment = segment.replace('Color.argb(145,9,55,126),Color.argb(145,22,105,196),Color.argb(145,55,151,220)',
                          'Color.rgb(13,31,52),Color.rgb(15,42,68),Color.rgb(17,48,76)')
s = s[:start] + segment + s[end:]

# Bring the Settings tab into the same restrained visual language.
settings_start = s.index('        val settingsPanel = LinearLayout(this).apply')
settings_end = s.index('        screen.addView(settingsPanel,', settings_start)
settings_segment = s[settings_start:settings_end]
settings_segment = settings_segment.replace(
    'intArrayOf(Color.rgb(10,57,130), Color.rgb(18,101,197), Color.rgb(48,145,218))',
    'intArrayOf(Color.rgb(9,24,41), Color.rgb(12,35,57), Color.rgb(15,45,70))'
)
settings_segment = settings_segment.replace('Color.argb(110,255,255,255)', 'Color.rgb(31,65,99)')
settings_segment = settings_segment.replace('Color.argb(38,255,255,255)', 'Color.rgb(15,48,77)')
settings_segment = settings_segment.replace('Color.argb(90,255,255,255)', 'Color.rgb(31,79,117)')
s = s[:settings_start] + settings_segment + s[settings_end:]

# Preserve the deliberately authored camera-card colors from the generic runtime skin.
visual_file = p.parent / "BulutVisualSystem.kt"
if visual_file.exists():
    visual_source = visual_file.read_text(encoding="utf-8")
    style_anchor = "    private fun styleTree(activity: Activity, view: View) {\n"
    style_guard = '        if (view.tag == "bulut-modern") return\n'
    if style_guard not in visual_source:
        if style_anchor not in visual_source:
            raise SystemExit("Visual system styleTree anchor missing")
        visual_source = visual_source.replace(style_anchor, style_anchor + style_guard, 1)
        visual_file.write_text(visual_source, encoding="utf-8")


# Reimagined identity: graphite, mineral green and warm signal-lime.
# Applied after layout construction so every native screen shares one palette.
palette = {
    "Color.rgb(6, 17, 32)": "Color.rgb(15, 22, 20)",
    "Color.rgb(8, 25, 45)": "Color.rgb(20, 30, 26)",
    "Color.rgb(10, 35, 61)": "Color.rgb(26, 39, 33)",
    "Color.rgb(13, 31, 52)": "Color.rgb(29, 39, 34)",
    "Color.rgb(12, 53, 88)": "Color.rgb(38, 65, 52)",
    "Color.rgb(30, 93, 143)": "Color.rgb(90, 119, 92)",
    "Color.rgb(74, 183, 255)": "Color.rgb(199, 224, 131)",
    "Color.rgb(239, 247, 255)": "Color.rgb(241, 239, 224)",
    "Color.rgb(133, 166, 198)": "Color.rgb(156, 166, 145)",
    "Color.rgb(31, 66, 101)": "Color.rgb(61, 77, 64)",
    "Color.rgb(112, 231, 177)": "Color.rgb(199, 224, 131)",
    "Color.rgb(143, 166, 190)": "Color.rgb(156, 166, 145)",
    "Color.rgb(15, 48, 77)": "Color.rgb(38, 52, 43)",
    "Color.rgb(31, 79, 117)": "Color.rgb(67, 83, 67)",
    "Color.rgb(47,174,255)": "Color.rgb(191, 211, 120)",
    "Color.rgb(20,119,220)": "Color.rgb(112, 140, 82)",
    "Color.rgb(125,211,255)": "Color.rgb(220, 188, 119)",
    "Color.rgb(133, 194, 235)": "Color.rgb(190, 197, 164)",
    "Color.rgb(24, 132, 220)": "Color.rgb(112, 140, 82)",
    "Color.rgb(9,24,41)": "Color.rgb(15, 22, 20)",
    "Color.rgb(12,35,57)": "Color.rgb(20, 30, 26)",
    "Color.rgb(15,45,70)": "Color.rgb(26, 39, 33)",
}
for old_color, new_color in palette.items():
    s = s.replace(old_color, new_color)
s = s.replace("LinearLayout.LayoutParams(-1, dp(94))", "LinearLayout.LayoutParams(-1, dp(104))")
s = s.replace("LinearLayout.LayoutParams(dp(58), dp(58))", "LinearLayout.LayoutParams(dp(62), dp(62))")
s = s.replace('text = "AKILLI GÖZETİM MERKEZİ"', 'text = "BULUT  /  SECURITY"')
s = s.replace('text = "KAMERALARIM"', 'text = "MONİTÖR MERKEZİ"')

p.write_text(s, encoding='utf-8')
print('Applied Bulut Kamera midnight-blue UI: truthful one-row camera cards, clearer hierarchy, refined navigation/FAB and matching camera viewer surfaces.')
