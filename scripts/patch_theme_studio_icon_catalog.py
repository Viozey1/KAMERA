from pathlib import Path
ROOT=Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
ui=ROOT/"ThemeStudioActivity.kt"
if not ui.exists(): raise SystemExit("Icon catalogue: ThemeStudioActivity.kt missing")
s=ui.read_text(encoding="utf-8")
if "BULUT_ICON_CATALOG_V1" in s:
    print("Icon catalogue already installed.")
    raise SystemExit(0)
anchor='            addSection("Canlı örnek",'
if anchor not in s: raise SystemExit("Icon catalogue insertion point missing")
section='''            addSection("İkon kütüphanesi", "İkon ailesini seç ve farklı kullanım alanlarındaki örnekleri canlı incele.") {
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "İkon ailesi", 13f, true, profile))
                optionRow(listOf("outline", "filled", "rounded", "sharp", "duotone"), profile.iconStyle) {
                    profile = profile.copy(iconStyle = it); persistDraft(); render()
                }
                val groups = listOf(
                    "Gezinme" to listOf("⌂", "☰", "‹", "›", "⌕", "⋮"),
                    "Kamera" to listOf("◎", "◉", "▣", "▤", "◫", "◌"),
                    "İşlemler" to listOf("+", "−", "✓", "×", "↻", "⚙"),
                    "Bağlantı" to listOf("⌁", "⇄", "⌖", "◍", "⊙", "⌘"),
                    "Güvenlik" to listOf("◇", "◆", "♢", "⚑", "⌑", "◈")
                )
                groups.forEach { (groupName, glyphs) ->
                    addView(BulutThemeComponents.label(this@ThemeStudioActivity, groupName, 12f, true, profile))
                    val row = LinearLayout(this@ThemeStudioActivity).apply {
                        orientation = LinearLayout.HORIZONTAL
                        gravity = Gravity.CENTER_VERTICAL
                    }
                    glyphs.forEach { glyph ->
                        row.addView(BulutThemeComponents.icon(this@ThemeStudioActivity, glyph, profile),
                            LinearLayout.LayoutParams(0, -2, 1f).apply { setMargins(3, 4, 3, 4) })
                    }
                    addView(row, matchWrap())
                }
                addView(BulutThemeComponents.label(this@ThemeStudioActivity,
                    "İkon boyutu: ${profile.iconSizeDp} dp · Sembol: ${profile.iconGlyphSizeSp} sp", 12f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 44; progress = profile.iconSizeDp - 28
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) {
                            if (fromUser) profile = profile.copy(iconSizeDp = value + 28)
                        }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 24; progress = profile.iconGlyphSizeSp - 12
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) {
                            if (fromUser) profile = profile.copy(iconGlyphSizeSp = value + 12)
                        }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
            }
'''
s=s.replace(anchor,section+anchor,1)
s+='\n// BULUT_ICON_CATALOG_V1\n'
ui.write_text(s,encoding="utf-8")
print("Installed categorized icon catalogue and global icon family/size preview.")
