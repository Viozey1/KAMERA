#!/usr/bin/env python3
"""Add the first native Theme Studio screen and expose it from Settings."""
from pathlib import Path

ROOT = Path("source/bulutkamera-work/app/src/main")
JAVA = ROOT / "java/com/bulut/kamera"
main = JAVA / "MainActivity.kt"
manifest = ROOT / "AndroidManifest.xml"
if not main.exists() or not manifest.exists():
    raise SystemExit("Theme Studio UI: Android entry files not found")

activity = r'''package com.bulut.kamera

import android.app.Activity
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.SeekBar
import android.widget.TextView

/** First native editor surface. Preview is draft-only until the user explicitly approves it. */
class ThemeStudioActivity : Activity() {
    private lateinit var content: LinearLayout
    private lateinit var profile: BulutThemeProfile
    private fun dim(id: Int): Int = resources.getDimensionPixelSize(id)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        profile = BulutThemeStore.draft(this)
        render()
    }

    private fun render() {
        // Keep the user's place when a choice rebuilds the editor views.
        val previousScrollY = if (::content.isInitialized) (content.parent as? ScrollView)?.scrollY ?: 0 else 0
        profile = BulutThemeStore.draft(this)
        val locked = BulutThemeStore.isLocked(this)
        val scroll = ScrollView(this)
        content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dim(R.dimen.space_16), dim(R.dimen.space_24), dim(R.dimen.space_16), dim(R.dimen.space_24))
            setBackgroundColor(BulutThemeColors.int(profile.background))
        }
        scroll.addView(content)
        setContentView(scroll)
        scroll.post { scroll.scrollTo(0, previousScrollY) }
        content.addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Bulut Kamera Studio", 24f, true, profile))
        content.addView(BulutThemeComponents.label(this@ThemeStudioActivity,
            if (locked) "Onaylı tema kilitli · Sürüm ${BulutThemeStore.revision(this)}"
            else "Taslak düzenleme · Henüz uygulamaya sabitlenmedi",
            13f, false, profile).apply { setPadding(0, dim(R.dimen.space_8), 0, dim(R.dimen.space_16)) })

        if (locked) {
            content.addView(BulutThemeComponents.card(this@ThemeStudioActivity, profile).apply {
                addView(BulutThemeComponents.label(this@ThemeStudioActivity,
                    "Tema onaylandı ve kilitlendi. Düzenleme yapmak için önce kilidi açmalısın.", 14f, false, profile))
                addView(action("Temanın kilidini aç", profile) {
                    BulutThemeStore.unlockForEditing(this@ThemeStudioActivity)
                    render()
                })
            }, matchWrap())
        } else {
            addSection("Hazır tasarım aileleri", "Bir başlangıç görünümü seç; sonra parçalarını kendin özelleştir.") {
                optionRow(listOf("Bulut Cam Mavi", "Glass Premium", "Professional", "Neon Blue", "Minimal", "Dark Control", "Classic Blue", "Material", "Fluent", "Neumorphism", "Cyber", "Midnight", "Light Premium", "Soft Gradient", "Industrial", "High Contrast"), profile.name) { name ->
                    profile = preset(name); persistDraft(); render()
                }
            }
            addSection("Buton görünümü", "Butonun yüzeyini ve şeklini ayrı ayrı belirle.") {
                optionRow(listOf("solid", "outline", "glass", "gradient", "soft"), profile.buttonStyle) {
                    profile = profile.copy(buttonStyle = it); persistDraft(); render()
                }
                optionRow(listOf("rounded", "pill", "square"), profile.buttonShape) {
                    profile = profile.copy(buttonShape = it); persistDraft(); render()
                }
            }
            addSection("Yazı tipi", "Sistem fontları; özel font dosyaları sonraki katalog aşamasında eklenecek.") {
                optionRow(listOf("sans-serif", "sans-serif-medium", "sans-serif-light", "serif", "monospace"), profile.fontFamily) {
                    profile = profile.copy(fontFamily = it); persistDraft(); render()
                }
                optionRow(listOf("normal", "medium", "bold"), profile.fontWeight) {
                    profile = profile.copy(fontWeight = it); persistDraft(); render()
                }
            }
            addSection("Renk paleti", "Ana vurgu rengini seç veya HEX renk kodunu gir.") {
                val swatches = listOf("#3D8BFF", "#00B8A9", "#8B5CF6", "#E87945", "#E34F79", "#D4A72C", "#FFFFFF")
                val row = LinearLayout(this@ThemeStudioActivity).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
                swatches.forEach { color ->
                    val swatch = View(this@ThemeStudioActivity).apply {
                        background = GradientDrawable().apply {
                            shape = GradientDrawable.OVAL
                            setColor(BulutThemeColors.int(color))
                            setStroke(dim(R.dimen.dimen_2_dp), BulutThemeColors.int(profile.outline))
                        }
                        contentDescription = "Vurgu rengi $color"
                        setOnClickListener {
                            profile = profile.copy(primary = color, accent = color)
                            persistDraft(); render()
                        }
                    }
                    row.addView(swatch, LinearLayout.LayoutParams(dim(R.dimen.dimen_32_dp), dim(R.dimen.dimen_32_dp)).apply {
                        marginEnd = dim(R.dimen.space_8)
                    })
                }
                addView(row)
                val colorInput = EditText(this@ThemeStudioActivity).apply {
                    setSingleLine(true); hint = "#RRGGBB"; setText(profile.primary)
                    setTextColor(BulutThemeColors.int(profile.text))
                    setHintTextColor(BulutThemeColors.int(profile.textSecondary))
                }
                addView(colorInput, matchWrap())
                addView(action("Özel rengi uygula", profile) {
                    runCatching {
                        val c = BulutThemeColors.normalise(colorInput.text.toString())
                        profile = profile.copy(primary = c, accent = c)
                        persistDraft(); render()
                    }.onFailure { colorInput.error = "Geçerli HEX renk kodu gir." }
                })
            }
            addSection("Diğer renk rolleri", "Arka plan, kart yüzeyi, metin ve kenarlık renklerini ayrı ayrı ayarla.") {
                addView(colorRoleEditor("Arka plan", profile.background) { value -> profile = profile.copy(background = value) })
                addView(colorRoleEditor("Gradyan başlangıç", profile.backgroundGradientStart) { value -> profile = profile.copy(backgroundGradientStart = value) })
                addView(colorRoleEditor("Gradyan bitiş", profile.backgroundGradientEnd) { value -> profile = profile.copy(backgroundGradientEnd = value) })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Cam yüzey saydamlığı · %${(profile.surfaceAlpha * 100).toInt()}", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 100; progress = (profile.surfaceAlpha * 100).toInt()
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) {
                            if (fromUser) profile = profile.copy(surfaceAlpha = value.coerceIn(0, 100) / 100f)
                        }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(colorRoleEditor("Kart yüzeyi", profile.surface) { value -> profile = profile.copy(surface = value) })
                addView(colorRoleEditor("İkincil yüzey", profile.surfaceAlt) { value -> profile = profile.copy(surfaceAlt = value) })
                addView(colorRoleEditor("Ana metin", profile.text) { value -> profile = profile.copy(text = value) })
                addView(colorRoleEditor("İkincil metin", profile.textSecondary) { value -> profile = profile.copy(textSecondary = value) })
                addView(colorRoleEditor("Kenarlık", profile.outline) { value -> profile = profile.copy(outline = value) })
            }
            addSection("Yazı ve buton ölçüleri", "Yazı ölçeğini, buton yüksekliğini ve köşe yuvarlaklığını ince ayarla.") {
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Yazı ölçeği: ${(profile.textScale * 100).toInt()}%", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 150; progress = (profile.textScale * 100).toInt()
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(seekBar: SeekBar?, value: Int, fromUser: Boolean) {
                            if (fromUser) profile = profile.copy(textScale = (value.coerceIn(75, 150) / 100f))
                        }
                        override fun onStartTrackingTouch(seekBar: SeekBar?) {}
                        override fun onStopTrackingTouch(seekBar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Buton köşesi: ${profile.buttonRadiusDp} dp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 36; progress = profile.buttonRadiusDp
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(seekBar: SeekBar?, value: Int, fromUser: Boolean) {
                            if (fromUser) profile = profile.copy(buttonRadiusDp = value)
                        }
                        override fun onStartTrackingTouch(seekBar: SeekBar?) {}
                        override fun onStopTrackingTouch(seekBar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Buton yüksekliği: ${profile.buttonHeightDp} dp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 72; progress = profile.buttonHeightDp
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(seekBar: SeekBar?, value: Int, fromUser: Boolean) {
                            if (fromUser) profile = profile.copy(buttonHeightDp = value.coerceIn(36, 72))
                        }
                        override fun onStartTrackingTouch(seekBar: SeekBar?) {}
                        override fun onStopTrackingTouch(seekBar: SeekBar?) { persistDraft(); render() }
                    })
                })
            }
            addSection("Kart ve ikon stili", "Kartların yüzeyini ve ikon ailesini belirle.") {
                optionRow(listOf("solid", "glass", "outlined", "soft", "elevated"), profile.cardStyle) {
                    profile = profile.copy(cardStyle = it); persistDraft(); render()
                }
                optionRow(listOf("outline", "filled", "rounded", "sharp", "duotone"), profile.iconStyle) {
                    profile = profile.copy(iconStyle = it); persistDraft(); render()
                }
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Kart köşesi: ${profile.cardRadiusDp} dp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 36; progress = profile.cardRadiusDp
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(seekBar: SeekBar?, value: Int, fromUser: Boolean) {
                            if (fromUser) profile = profile.copy(cardRadiusDp = value)
                        }
                        override fun onStartTrackingTouch(seekBar: SeekBar?) {}
                        override fun onStopTrackingTouch(seekBar: SeekBar?) { persistDraft(); render() }
                    })
                })
            }
            addSection("Navigasyon ve kamera düzeni", "Gezinme biçimini ve çoklu kamera ızgarasını seç.") {
                optionRow(listOf("bottom", "rail", "drawer", "tabs"), profile.navigationStyle) {
                    profile = profile.copy(navigationStyle = it); persistDraft(); render()
                }
                optionRow(listOf("1", "2", "3", "4"), profile.cameraGridColumns.toString()) {
                    profile = profile.copy(cameraGridColumns = it.toInt()); persistDraft(); render()
                }
                optionRow(listOf("compact", "comfortable", "spacious"), profile.screenDensity) {
                    profile = profile.copy(screenDensity = it); persistDraft(); render()
                }
            }
            addSection("Giriş alanı ve menü tasarımı", "Form alanlarını ve açılır/gezinti menüsü yüzeylerini birbirinden bağımsız özelleştir.") {
                optionRow(listOf("filled", "outlined", "soft", "minimal", "underline"), profile.inputStyle) {
                    profile = profile.copy(inputStyle = it); persistDraft(); render()
                }
                optionRow(listOf("list", "cards", "compact", "pill"), profile.menuStyle) {
                    profile = profile.copy(menuStyle = it); persistDraft(); render()
                }
            }
            addSection("PTZ yön kontrolü", "ONVIF kamerayı yönetirken kullanılacak kontrol düzenini seç. Onayladığında PTZ ekranında varsayılan olarak bu düzen açılır.") {
                optionRow(listOf("dpad", "joystick", "radial", "touch", "pro"), profile.ptzControlStyle) {
                    profile = profile.copy(ptzControlStyle = it); persistDraft(); render()
                }
                val ptzLabels = mapOf("dpad" to "8 yönlü tuş takımı", "joystick" to "Analog joystick", "radial" to "Dairesel yön kontrolü", "touch" to "Geniş dokunmatik panel", "pro" to "Profesyonel konsol")
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Seçili: ${ptzLabels[profile.ptzControlStyle] ?: profile.ptzControlStyle}", 12f, false, profile))
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Kontrol boyutu · ${profile.ptzControlSizeDp} dp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 48; progress = profile.ptzControlSizeDp - 48
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) { if (fromUser) profile = profile.copy(ptzControlSizeDp = value + 48) }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Tuş köşe yuvarlaklığı · ${profile.ptzButtonRadiusDp} dp", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 40; progress = profile.ptzButtonRadiusDp
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) { if (fromUser) profile = profile.copy(ptzButtonRadiusDp = value) }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Varsayılan hareket hızı · %${profile.ptzSpeedPercent}", 13f, false, profile))
                addView(SeekBar(this@ThemeStudioActivity).apply {
                    max = 90; progress = profile.ptzSpeedPercent - 10
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) { if (fromUser) profile = profile.copy(ptzSpeedPercent = value + 10) }
                        override fun onStartTrackingTouch(bar: SeekBar?) {}
                        override fun onStopTrackingTouch(bar: SeekBar?) { persistDraft(); render() }
                    })
                })
                optionRow(listOf("surface", "transparent", "outlined", "glass"), profile.ptzPanelStyle) {
                    profile = profile.copy(ptzPanelStyle = it); persistDraft(); render()
                }
            }
            addSection("Canlı örnek", "Bu alan, seçili taslakla gerçek Android View bileşenlerini gösterir; henüz diğer ekranlara uygulanmaz.") {
                val sampleCard = BulutThemeComponents.card(this@ThemeStudioActivity, profile)
                val heading = LinearLayout(this@ThemeStudioActivity).apply {
                    orientation = LinearLayout.HORIZONTAL
                    gravity = Gravity.CENTER_VERTICAL
                }
                heading.addView(BulutThemeComponents.icon(this@ThemeStudioActivity, "◉", profile),
                    LinearLayout.LayoutParams((dim(R.dimen.space_16) + dim(R.dimen.space_16) + dim(R.dimen.space_12)), (dim(R.dimen.space_16) + dim(R.dimen.space_16) + dim(R.dimen.space_12))).apply { marginEnd = dim(R.dimen.space_12) })
                val titleStack = LinearLayout(this@ThemeStudioActivity).apply { orientation = LinearLayout.VERTICAL }
                titleStack.addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Salon kamerası", 15f, true, profile))
                titleStack.addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Çevrimiçi · 1920 × 1080", 12f, false, profile))
                heading.addView(titleStack, LinearLayout.LayoutParams(-2, -2))
                sampleCard.addView(heading)
                sampleCard.addView(BulutThemeComponents.textField(this@ThemeStudioActivity, "Kamera adı veya IP adresi", profile), matchWrap())
                sampleCard.addView(BulutThemeComponents.button(this@ThemeStudioActivity, "Kamerayı aç", {}, profile), matchWrap())
                content.addView(sampleCard, matchWrap())

                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Menü öğesi önizlemesi · ${profile.menuStyle}", 12f, false, profile))
                val menuPreview = LinearLayout(this@ThemeStudioActivity).apply {
                    orientation = LinearLayout.VERTICAL
                    setPadding(dim(R.dimen.space_8), dim(R.dimen.space_8), dim(R.dimen.space_8), dim(R.dimen.space_8))
                    background = GradientDrawable().apply {
                        setColor(BulutThemeColors.int(profile.surfaceAlt))
                        cornerRadius = dim(R.dimen.space_12).toFloat()
                    }
                }
                menuPreview.addView(BulutThemeComponents.menuItem(this@ThemeStudioActivity, "Canlı görüntü", true, profile), matchWrap())
                menuPreview.addView(BulutThemeComponents.menuItem(this@ThemeStudioActivity, "Kayıtlar ve arşiv", false, profile), matchWrap())
                menuPreview.addView(BulutThemeComponents.menuItem(this@ThemeStudioActivity, "Kamera ayarları", false, profile), matchWrap())
                addView(menuPreview, matchWrap())

                val navPreview = LinearLayout(this@ThemeStudioActivity).apply {
                    orientation = if (profile.navigationStyle == "rail" || profile.navigationStyle == "drawer") LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
                    setPadding(dim(R.dimen.space_8), dim(R.dimen.space_8), dim(R.dimen.space_8), dim(R.dimen.space_8))
                    background = GradientDrawable().apply {
                        setColor(BulutThemeColors.int(profile.surfaceAlt))
                        cornerRadius = dim(R.dimen.space_12).toFloat()
                    }
                }
                listOf("⌂  Ana sayfa", "▣  Kameralar", "⚙  Ayarlar").forEachIndexed { index, label ->
                    val item = BulutThemeComponents.label(this@ThemeStudioActivity, label, 12f, index == 0, profile)
                    item.gravity = Gravity.CENTER
                    item.setPadding(dim(R.dimen.space_8), dim(R.dimen.space_8), dim(R.dimen.space_8), dim(R.dimen.space_8))
                    navPreview.addView(item, if (navPreview.orientation == LinearLayout.HORIZONTAL)
                        LinearLayout.LayoutParams(0, -2, 1f) else matchWrap())
                }
                addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Gezinme önizlemesi · ${profile.navigationStyle}", 12f, false, profile))
                addView(navPreview, matchWrap())
            }
            content.addView(action("Taslağı kaydet", profile) { persistDraft(); render() }, matchWrap())
            content.addView(action("Bu tasarımı onayla ve kilitle", profile) {
                persistDraft()
                BulutThemeStore.approveDraft(this@ThemeStudioActivity)
                render()
            }, matchWrap())
            content.addView(action("Taslağı onaylı temaya geri al", profile) {
                BulutThemeStore.discardDraft(this@ThemeStudioActivity); render()
            }, matchWrap())
        }
    }

    private fun addSection(title: String, subtitle: String, body: LinearLayout.() -> Unit) {
        val card = BulutThemeComponents.card(this@ThemeStudioActivity, profile).apply {
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, title, 17f, true, profile))
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, subtitle, 12f, false, profile).apply {
                setPadding(0, dim(R.dimen.space_4), 0, dim(R.dimen.space_12))
            })
            body()
        }
        content.addView(card, matchWrap().apply { bottomMargin = dim(R.dimen.space_12) })
    }

    private fun LinearLayout.optionRow(values: List<String>, selected: String, choose: (String) -> Unit) {
        values.chunked(2).forEach { pair ->
            val row = LinearLayout(this@ThemeStudioActivity).apply { orientation = LinearLayout.HORIZONTAL }
            pair.forEach { value ->
                val item = BulutThemeComponents.button(this@ThemeStudioActivity,
                    if (value == selected) "✓ $value" else value, { choose(value) }, profile)
                row.addView(item, LinearLayout.LayoutParams(0, -2, 1f).apply {
                    marginEnd = dim(R.dimen.space_8); bottomMargin = dim(R.dimen.space_8)
                })
            }
            addView(row, matchWrap())
        }
    }

    private fun action(label: String, theme: BulutThemeProfile, click: () -> Unit): TextView =
        BulutThemeComponents.button(this@ThemeStudioActivity, label, click, theme).apply {
            setPadding(dim(R.dimen.space_16), dim(R.dimen.space_12), dim(R.dimen.space_16), dim(R.dimen.space_12))
        }

    private fun colorRoleEditor(label: String, current: String, apply: (String) -> Unit): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, label, 13f, true, profile))
            val field = EditText(this@ThemeStudioActivity).apply {
                setSingleLine(true)
                hint = "#RRGGBB"
                setText(current)
                setTextColor(BulutThemeColors.int(profile.text))
                setHintTextColor(BulutThemeColors.int(profile.textSecondary))
            }
            addView(field, matchWrap())
            val swatches = listOf("#0B3D91", "#1565C0", "#2272E6", "#3FA2EE", "#6EC1FF", "#FFFFFF")
            val palette = LinearLayout(this@ThemeStudioActivity).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
            }
            swatches.forEach { color ->
                val chip = View(this@ThemeStudioActivity).apply {
                    background = GradientDrawable().apply {
                        shape = GradientDrawable.OVAL
                        setColor(BulutThemeColors.int(color))
                        setStroke(dim(R.dimen.dimen_2_dp), BulutThemeColors.int(profile.outline))
                    }
                    contentDescription = "$label $color"
                    setOnClickListener {
                        apply(color)
                        field.setText(color)
                        persistDraft()
                        render()
                    }
                }
                palette.addView(chip, LinearLayout.LayoutParams(dim(R.dimen.dimen_32_dp), dim(R.dimen.dimen_28_dp)).apply {
                    marginEnd = dim(R.dimen.space_8)
                })
            }
            addView(palette, matchWrap())
            addView(action("Rengi uygula", profile) {
                runCatching {
                    apply(BulutThemeColors.normalise(field.text.toString()))
                    persistDraft()
                    render()
                }.onFailure { field.error = "Geçerli HEX renk kodu gir." }
            }, matchWrap())
        }

    private fun persistDraft() {
        if (!BulutThemeStore.isLocked(this)) BulutThemeStore.saveDraft(this, profile)
    }

    private fun matchWrap() = LinearLayout.LayoutParams(-1, -2)

    private fun preset(name: String): BulutThemeProfile {
        val base = BulutThemeProfile()
        return when (name) {
            "Bulut Cam Mavi" -> base.copy(id = "bulut-cam-mavi", name = name,
                background = "#1565C0", backgroundGradientStart = "#0B3D91", backgroundGradientEnd = "#3FA2EE",
                surface = "#2A7BD0", surfaceAlt = "#0F2547", surfaceAlpha = 0.15f,
                primary = "#2272E6", accent = "#6EC1FF", text = "#FFFFFF", textSecondary = "#BFD6F5",
                outline = "#5C9BE0", success = "#3DDC84", danger = "#FF5A5F",
                buttonRadiusDp = 22, buttonHeightDp = 56, cardRadiusDp = 28, textScale = 1.0f,
                cameraGridColumns = 2, buttonStyle = "glass", buttonShape = "pill", cardStyle = "glass",
                navigationStyle = "bottom", menuStyle = "pill", inputStyle = "underline")
            "Glass Premium" -> base.copy(id = "glass-premium", name = name, surface = "#263B59", surfaceAlt = "#172B45", primary = "#56A8FF", accent = "#8AC8FF", cardStyle = "glass", buttonStyle = "glass")
            "Professional" -> base.copy(id = "professional", name = name, background = "#111820", surface = "#263440", surfaceAlt = "#1B2934", primary = "#39B8D5", accent = "#80D9E8", cardStyle = "outlined", buttonStyle = "solid")
            "Neon Blue" -> base.copy(id = "neon-blue", name = name, background = "#090D20", surface = "#171D3B", surfaceAlt = "#10162D", primary = "#627BFF", accent = "#8D9DFF", cardStyle = "glass", buttonStyle = "gradient")
            "Minimal" -> base.copy(id = "minimal", name = name, background = "#17202A", surface = "#293744", surfaceAlt = "#202D39", primary = "#80B9E8", accent = "#A8D3F5", cardStyle = "soft", buttonStyle = "soft")
            "Dark Control" -> base.copy(id = "dark-control", name = name, background = "#090B0E", surface = "#1C2228", surfaceAlt = "#141A20", primary = "#42A5F5", accent = "#80C8FF", cardStyle = "solid", buttonStyle = "outline")
            "Classic Blue" -> base.copy(id = "classic-blue", name = name, background = "#0B2266", surface = "#1A3F9E", surfaceAlt = "#102B72", primary = "#3D8BFF", accent = "#6CB8FF", cardStyle = "solid", buttonStyle = "rounded")
            "Material" -> base.copy(id = "material", name = name, background = "#101820", surface = "#243746", surfaceAlt = "#1A2A36", primary = "#4F9DDE", accent = "#9BCBEE", cardStyle = "elevated", buttonStyle = "solid", buttonShape = "rounded")
            "Fluent" -> base.copy(id = "fluent", name = name, background = "#111820", surface = "#202D3B", surfaceAlt = "#1A2632", primary = "#60A5FA", accent = "#A5D2FF", cardStyle = "outlined", buttonStyle = "soft")
            "Neumorphism" -> base.copy(id = "neumorphism", name = name, background = "#182330", surface = "#263748", surfaceAlt = "#203142", primary = "#72A9D8", accent = "#A4C8E8", cardStyle = "soft", buttonStyle = "soft")
            "Cyber" -> base.copy(id = "cyber", name = name, background = "#090D19", surface = "#171F35", surfaceAlt = "#111A2C", primary = "#00C2FF", accent = "#8A7CFF", cardStyle = "glass", buttonStyle = "gradient")
            "Midnight" -> base.copy(id = "midnight", name = name, background = "#080F20", surface = "#15233A", surfaceAlt = "#101C30", primary = "#477FE8", accent = "#83AFFF", cardStyle = "solid", buttonStyle = "solid")
            "Light Premium" -> base.copy(id = "light-premium", name = name, background = "#EAF1F8", surface = "#FFFFFF", surfaceAlt = "#DCE8F3", primary = "#2563EB", accent = "#4F8DF7", text = "#17263A", textSecondary = "#52657B", outline = "#B8C9DC", cardStyle = "elevated", buttonStyle = "solid")
            "Soft Gradient" -> base.copy(id = "soft-gradient", name = name, background = "#101D35", surface = "#253B5C", surfaceAlt = "#1B2F4C", primary = "#5B8DEF", accent = "#A78BFA", cardStyle = "glass", buttonStyle = "gradient")
            "Industrial" -> base.copy(id = "industrial", name = name, background = "#14191E", surface = "#2A333B", surfaceAlt = "#202930", primary = "#D18A43", accent = "#F0B66F", text = "#F5F3EF", textSecondary = "#C5C0B7", cardStyle = "outlined", buttonStyle = "solid")
            "High Contrast" -> base.copy(id = "high-contrast", name = name, background = "#000000", surface = "#171717", surfaceAlt = "#242424", primary = "#00A8FF", accent = "#FFFFFF", text = "#FFFFFF", textSecondary = "#E6E6E6", outline = "#FFFFFF", cardStyle = "outlined", buttonStyle = "solid")
            else -> base.copy(id = "classic-blue", name = "Classic Blue")
        }
    }
}
'''
(JAVA / "ThemeStudioActivity.kt").write_text(activity, encoding="utf-8")

source = main.read_text(encoding="utf-8")
anchor = "        settingsPanel.addView(backupSetting)\n"
if 'text = "✦   Tasarım Merkezi"' not in source:
    if anchor not in source:
        raise SystemExit("Theme Studio UI: settings-panel insertion anchor not found")
    entry = r'''        val themeStudioSetting = TextView(this).apply {
            text = "✦   Tasarım Merkezi"
            textSize = BulutDesignTokens.TEXT_SIZE_16_SP
            setTextColor(BulutDesignTokens.COLOR_ON_SURFACE)
            setPadding((BulutDesignTokens.DP_16*density).toInt(), (BulutDesignTokens.DP_17*density).toInt(), (BulutDesignTokens.DP_16*density).toInt(), (BulutDesignTokens.DP_17*density).toInt())
            background = GradientDrawable().apply {
                setColor(BulutDesignTokens.COLOR_PRIMARY)
                cornerRadius = BulutDesignTokens.DP_18*density
                setStroke((BulutDesignTokens.DP_1*density).toInt(), BulutDesignTokens.COLOR_PRIMARY)
            }
            setOnClickListener { startActivity(Intent(this@MainActivity, ThemeStudioActivity::class.java)) }
        }
        settingsPanel.addView(themeStudioSetting)
'''
    source = source.replace(anchor, anchor + entry, 1)
    main.write_text(source, encoding="utf-8")

manifest_source = manifest.read_text(encoding="utf-8")
activity_anchor = '        <activity android:name=".BulutQrCaptureActivity"'
if 'android:name=".ThemeStudioActivity"' not in manifest_source:
    if activity_anchor not in manifest_source:
        raise SystemExit("Theme Studio UI: manifest activity insertion anchor not found")
    manifest_source = manifest_source.replace(
        activity_anchor,
        '        <activity android:name=".ThemeStudioActivity" android:exported="false" />\n' + activity_anchor,
        1
    )
    manifest.write_text(manifest_source, encoding="utf-8")

print("Added native Theme Studio editor, Settings entry, and private Activity registration.")
print("Only Settings presentation/entry points and the new editor screen were changed.")
