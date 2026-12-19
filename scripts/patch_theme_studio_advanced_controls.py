#!/usr/bin/env python3
"""Add granular component-level controls to the approval-gated Theme Studio."""
from pathlib import Path

ROOT = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
core = ROOT / "BulutThemeStudio.kt"
ui = ROOT / "ThemeStudioActivity.kt"
if not core.exists() or not ui.exists():
    raise SystemExit("Advanced Theme Studio: generated Kotlin files not found")

s = core.read_text(encoding="utf-8")
repls = [
('    val motionEnabled: Boolean = true\n)', '''    val motionEnabled: Boolean = true,
    val buttonTextSizeSp: Int = 14,
    val buttonElevationDp: Int = 0,
    val cardPaddingDp: Int = 16,
    val iconSizeDp: Int = 44,
    val iconGlyphSizeSp: Int = 22,
    val inputRadiusDp: Int = 12,
    val menuRadiusDp: Int = 28,
    val menuItemHeightDp: Int = 72,
    val animationStyle: String = "subtle",
    val animationDurationMs: Int = 180,
    val componentStateStyle: String = "standard"
)'''),
('        j.put("motionEnabled", motionEnabled)\n', '''        j.put("motionEnabled", motionEnabled)
        j.put("buttonTextSizeSp", buttonTextSizeSp); j.put("buttonElevationDp", buttonElevationDp)
        j.put("cardPaddingDp", cardPaddingDp); j.put("iconSizeDp", iconSizeDp)
        j.put("iconGlyphSizeSp", iconGlyphSizeSp); j.put("inputRadiusDp", inputRadiusDp)
        j.put("menuRadiusDp", menuRadiusDp); j.put("menuItemHeightDp", menuItemHeightDp)
        j.put("animationStyle", animationStyle); j.put("animationDurationMs", animationDurationMs)
        j.put("componentStateStyle", componentStateStyle)
'''),
('                motionEnabled = j.optBoolean("motionEnabled", d.motionEnabled)\n', '''                motionEnabled = j.optBoolean("motionEnabled", d.motionEnabled),
                buttonTextSizeSp = j.optInt("buttonTextSizeSp", d.buttonTextSizeSp).coerceIn(10, 24),
                buttonElevationDp = j.optInt("buttonElevationDp", d.buttonElevationDp).coerceIn(0, 12),
                cardPaddingDp = j.optInt("cardPaddingDp", d.cardPaddingDp).coerceIn(8, 32),
                iconSizeDp = j.optInt("iconSizeDp", d.iconSizeDp).coerceIn(28, 72),
                iconGlyphSizeSp = j.optInt("iconGlyphSizeSp", d.iconGlyphSizeSp).coerceIn(12, 36),
                inputRadiusDp = j.optInt("inputRadiusDp", d.inputRadiusDp).coerceIn(0, 32),
                menuRadiusDp = j.optInt("menuRadiusDp", d.menuRadiusDp).coerceIn(0, 32),
                menuItemHeightDp = j.optInt("menuItemHeightDp", d.menuItemHeightDp).coerceIn(32, 72),
                animationStyle = str("animationStyle", d.animationStyle),
                animationDurationMs = j.optInt("animationDurationMs", d.animationDurationMs).coerceIn(0, 600),
                componentStateStyle = str("componentStateStyle", d.componentStateStyle)
'''),
('        require(ptzPanelStyle in setOf("surface", "transparent", "outlined", "glass"))\n', '''        require(ptzPanelStyle in setOf("surface", "transparent", "outlined", "glass"))
        require(animationStyle in setOf("none", "subtle", "spring", "fade"))
        require(componentStateStyle in setOf("minimal", "standard", "high-contrast"))
        require(buttonTextSizeSp in 10..24 && buttonElevationDp in 0..12)
        require(cardPaddingDp in 8..32 && iconSizeDp in 28..72 && iconGlyphSizeSp in 12..36)
        require(inputRadiusDp in 0..32 && menuRadiusDp in 0..32 && menuItemHeightDp in 32..72)
        require(animationDurationMs in 0..600)
'''),
('            textSize = 14f * profile.textScale\n            typeface = if (profile.fontWeight == "medium")', '            textSize = profile.buttonTextSizeSp.toFloat() * profile.textScale\n            typeface = if (profile.fontWeight == "medium")'),
('            background = shape\n            setOnClickListener { onClick() }\n', '''            background = shape
            elevation = dp(context, profile.buttonElevationDp).toFloat()
            alpha = when (profile.componentStateStyle) { "minimal" -> 0.90f; "high-contrast" -> 1f; else -> 0.97f }
            setOnClickListener {
                when (profile.animationStyle) {
                    "subtle" -> animate().scaleX(0.97f).scaleY(0.97f).setDuration(profile.animationDurationMs.toLong() / 2)
                        .withEndAction { animate().scaleX(1f).scaleY(1f).setDuration(profile.animationDurationMs.toLong() / 2).start() }.start()
                    "spring" -> animate().scaleX(0.94f).scaleY(0.94f).setDuration(profile.animationDurationMs.toLong() / 3)
                        .withEndAction { animate().scaleX(1f).scaleY(1f).setDuration(profile.animationDurationMs.toLong()).start() }.start()
                    "fade" -> animate().alpha(0.72f).setDuration(profile.animationDurationMs.toLong() / 2)
                        .withEndAction { animate().alpha(1f).setDuration(profile.animationDurationMs.toLong() / 2).start() }.start()
                }
                onClick()
            }
'''),
('            setPadding(dp(context, 16), dp(context, 14), dp(context, 16), dp(context, 14))', '            setPadding(dp(context, profile.cardPaddingDp), dp(context, profile.cardPaddingDp), dp(context, profile.cardPaddingDp), dp(context, profile.cardPaddingDp))'),
('                cornerRadius = dp(context, profile.buttonRadiusDp.coerceAtMost(18)).toFloat()', '                cornerRadius = dp(context, profile.inputRadiusDp).toFloat()'),
('            textSize = 16f * profile.textScale\n            setTextColor(BulutThemeColors.int(profile.text))\n', '            textSize = 16f * profile.textScale\n            minHeight = dp(context, profile.menuItemHeightDp)\n            setTextColor(BulutThemeColors.int(profile.text))\n'),
('                cornerRadius = dp(context, when (profile.menuStyle) {\n                    "pill" -> 28\n                    "compact" -> 6\n                    "cards" -> 14\n                    else -> 9\n                }).toFloat()', '                cornerRadius = dp(context, profile.menuRadiusDp).toFloat()'),
('            textSize = 22f\n', '            textSize = profile.iconGlyphSizeSp.toFloat()\n'),
('            minimumWidth = dp(context, 44)\n            minimumHeight = dp(context, 44)', '            minimumWidth = dp(context, profile.iconSizeDp)\n            minimumHeight = dp(context, profile.iconSizeDp)')
]
for old, new in repls:
    if old not in s:
        raise SystemExit("Advanced Theme Studio: core anchor missing: " + old[:90])
    s = s.replace(old, new, 1)
core.write_text(s, encoding="utf-8")

u = ui.read_text(encoding="utf-8")
anchor = '            addSection("Canlı örnek",'
if anchor not in u:
    raise SystemExit("Advanced Theme Studio: live preview insertion anchor missing")
section = '''            addSection("Bileşen kontrol merkezi", "Buton, kart, ikon, giriş alanı ve menüyü birbirinden bağımsız ince ayarla.") {
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Buton yazı boyutu · ${profile.buttonTextSizeSp} sp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 14; progress = profile.buttonTextSizeSp - 10
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) { if (fromUser) profile = profile.copy(buttonTextSizeSp = value + 10) }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Buton yükseltisi · ${profile.buttonElevationDp} dp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 12; progress = profile.buttonElevationDp
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) { if (fromUser) profile = profile.copy(buttonElevationDp = value) }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Kart iç boşluğu · ${profile.cardPaddingDp} dp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 24; progress = profile.cardPaddingDp - 8
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) { if (fromUser) profile = profile.copy(cardPaddingDp = value + 8) }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "İkon kutusu · ${profile.iconSizeDp} dp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 44; progress = profile.iconSizeDp - 28
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) { if (fromUser) profile = profile.copy(iconSizeDp = value + 28) }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "İkon sembol boyutu · ${profile.iconGlyphSizeSp} sp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 24; progress = profile.iconGlyphSizeSp - 12
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) { if (fromUser) profile = profile.copy(iconGlyphSizeSp = value + 12) }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Giriş alanı köşesi · ${profile.inputRadiusDp} dp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 32; progress = profile.inputRadiusDp
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) { if (fromUser) profile = profile.copy(inputRadiusDp = value) }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Menü köşesi · ${profile.menuRadiusDp} dp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 32; progress = profile.menuRadiusDp
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) { if (fromUser) profile = profile.copy(menuRadiusDp = value) }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Menü satır yüksekliği · ${profile.menuItemHeightDp} dp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 40; progress = profile.menuItemHeightDp - 32
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) { if (fromUser) profile = profile.copy(menuItemHeightDp = value + 32) }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Dokunma animasyonu", 13f, true, profile))
                optionRow(listOf("none", "subtle", "spring", "fade"), profile.animationStyle) {
                    profile = profile.copy(animationStyle = it); persistDraft(); render()
                }
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Animasyon süresi · ${profile.animationDurationMs} ms", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 600; progress = profile.animationDurationMs
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) { if (fromUser) profile = profile.copy(animationDurationMs = value) }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Bileşen durum kontrastı", 13f, true, profile))
                optionRow(listOf("minimal", "standard", "high-contrast"), profile.componentStateStyle) {
                    profile = profile.copy(componentStateStyle = it); persistDraft(); render()
                }
            }
'''
u = u.replace(anchor, section + anchor, 1)
ui.write_text(u, encoding="utf-8")
print("Installed granular component controls: button, card, icon, input, menu, animation and state contrast.")
print("Changes are limited to Theme Studio profile/components; camera engines and protocols are untouched.")
