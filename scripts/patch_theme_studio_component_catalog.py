#!/usr/bin/env python3
"""Expand Theme Studio's draft-only live preview into a native component catalogue."""
from pathlib import Path
JAVA = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
activity = JAVA / "ThemeStudioActivity.kt"
if not activity.exists():
    raise SystemExit("Component catalogue: ThemeStudioActivity.kt missing")
s = activity.read_text(encoding="utf-8")
marker = "BULUT_THEME_COMPONENT_CATALOG_V1"
if marker not in s:
    anchor = '            content.addView(action("Taslağı kaydet", profile) { persistDraft(); render() }, matchWrap())'
    if s.count(anchor) != 1:
        raise SystemExit("Component catalogue: save-draft insertion anchor missing or ambiguous")
    s = s.replace(anchor, '            addComponentCatalog()\n' + anchor, 1)
    method = r"""
    /** Native, draft-only samples for common app components and their interaction states. */
    private fun addComponentCatalog() {
        addSection("Bileşen tasarım kataloğu", "Aşağıdaki örnekler yalnızca taslağı gösterir; kamera işlevlerine veya gerçek ekranlara müdahale etmez.") {
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Buton durumları", 14f, true, profile))
            val buttonRow = LinearLayout(this@ThemeStudioActivity).apply { orientation = LinearLayout.HORIZONTAL }
            buttonRow.addView(BulutThemeComponents.button(this@ThemeStudioActivity, "Normal", {}, profile),
                LinearLayout.LayoutParams(0, -2, 1f).apply { marginEnd = dim(R.dimen.space_8) })
            buttonRow.addView(BulutThemeComponents.button(this@ThemeStudioActivity, "Devre dışı", {}, profile).apply { isEnabled = false },
                LinearLayout.LayoutParams(0, -2, 1f))
            addView(buttonRow, matchWrap())
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Metin hiyerarşisi", 14f, true, profile).apply {
                setPadding(0, dim(R.dimen.space_8), 0, dim(R.dimen.space_4))
            })
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Ekran başlığı · 22 sp", 22f, true, profile))
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Bölüm başlığı · 16 sp", 16f, true, profile))
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Açıklama metni · 13 sp", 13f, false, profile))
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Form ve seçim kontrolleri", 14f, true, profile).apply {
                setPadding(0, dim(R.dimen.space_8), 0, dim(R.dimen.space_4))
            })
            addView(BulutThemeComponents.textField(this@ThemeStudioActivity, "Örnek giriş alanı", profile), matchWrap())
            addView(android.widget.CheckBox(this@ThemeStudioActivity).apply {
                text = "Bildirimleri etkinleştir"; isChecked = true
                setTextColor(BulutThemeColors.int(profile.text))
                buttonTintList = android.content.res.ColorStateList.valueOf(BulutThemeColors.int(profile.primary))
            }, matchWrap())
            addView(android.widget.Switch(this@ThemeStudioActivity).apply {
                text = "Otomatik bağlanma"; isChecked = false
                setTextColor(BulutThemeColors.int(profile.text))
                thumbTintList = android.content.res.ColorStateList.valueOf(BulutThemeColors.int(profile.primary))
                trackTintList = android.content.res.ColorStateList.valueOf(BulutThemeColors.int(profile.outline))
            }, matchWrap())
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Yükleme ve durum", 14f, true, profile).apply {
                setPadding(0, dim(R.dimen.space_8), 0, dim(R.dimen.space_4))
            })
            addView(android.widget.ProgressBar(this@ThemeStudioActivity, null, android.R.attr.progressBarStyleHorizontal).apply {
                max = 100; progress = 68
                progressTintList = android.content.res.ColorStateList.valueOf(BulutThemeColors.int(profile.primary))
                progressBackgroundTintList = android.content.res.ColorStateList.valueOf(BulutThemeColors.int(profile.surfaceAlt))
            }, LinearLayout.LayoutParams(-1, dim(R.dimen.dimen_8_dp)))
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, "● Çevrimiçi     ◌ Bağlanıyor     ● Çevrimdışı", 12f, false, profile))
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Kamera kontrol araç çubuğu", 14f, true, profile).apply {
                setPadding(0, dim(R.dimen.space_8), 0, dim(R.dimen.space_4))
            })
            val cameraControls = LinearLayout(this@ThemeStudioActivity).apply {
                orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER
            }
            listOf("◀", "＋", "Ⅱ", "●", "⛶").forEach { glyph ->
                cameraControls.addView(BulutThemeComponents.button(this@ThemeStudioActivity, glyph, {}, profile),
                    LinearLayout.LayoutParams(0, dim(R.dimen.dimen_44_dp), 1f).apply { marginEnd = dim(R.dimen.space_4) })
            }
            addView(cameraControls, matchWrap())
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Kamera kartı ve uyarı yüzeyi", 14f, true, profile).apply {
                setPadding(0, dim(R.dimen.space_8), 0, dim(R.dimen.space_4))
            })
            val cameraCard = BulutThemeComponents.card(this@ThemeStudioActivity, profile)
            cameraCard.addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Salon · Kamera 01", 15f, true, profile))
            cameraCard.addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Bağlantı stabil · 1080p", 12f, false, profile))
            cameraCard.addView(BulutThemeComponents.button(this@ThemeStudioActivity, "Canlı görüntüyü aç", {}, profile), matchWrap())
            addView(cameraCard, matchWrap())
            addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Açılır pencere ve hap satırları", 14f, true, profile).apply {
                setPadding(0, dim(R.dimen.space_8), 0, dim(R.dimen.space_4))
            })
            val popupPreview = LinearLayout(this@ThemeStudioActivity).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(dim(R.dimen.space_16), dim(R.dimen.space_16), dim(R.dimen.space_16), dim(R.dimen.space_16))
                background = BulutThemeComponents.dialogSurface(this@ThemeStudioActivity, profile)
            }
            popupPreview.addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Kamera işlemleri", 20f, true, profile))
            popupPreview.addView(BulutThemeComponents.popupItem(this@ThemeStudioActivity,
                "QR Kod ile Ekle", "Cihaz üzerindeki QR kodu tara", {}, profile),
                LinearLayout.LayoutParams(-1, -2).apply { topMargin = dim(R.dimen.space_8) })
            popupPreview.addView(BulutThemeComponents.popupItem(this@ThemeStudioActivity,
                "RTSP bağlantı testi", "Kamera bağlantısını ve akış yanıtını denetle", {}, profile),
                LinearLayout.LayoutParams(-1, -2).apply { topMargin = dim(R.dimen.space_8) })
            addView(popupPreview, matchWrap())
            val notice = BulutThemeComponents.card(this@ThemeStudioActivity, profile)
            notice.addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Bilgi / onay penceresi örneği", 14f, true, profile))
            notice.addView(BulutThemeComponents.label(this@ThemeStudioActivity, "Bu alan, diyalog yüzeyinin ve açıklama metninin taslak görünümünü temsil eder.", 12f, false, profile))
            val noticeActions = LinearLayout(this@ThemeStudioActivity).apply { orientation = LinearLayout.HORIZONTAL }
            noticeActions.addView(BulutThemeComponents.button(this@ThemeStudioActivity, "Vazgeç", {}, profile),
                LinearLayout.LayoutParams(0, -2, 1f).apply { marginEnd = dim(R.dimen.space_8) })
            noticeActions.addView(BulutThemeComponents.button(this@ThemeStudioActivity, "Onayla", {}, profile),
                LinearLayout.LayoutParams(0, -2, 1f))
            notice.addView(noticeActions, matchWrap())
            addView(notice, matchWrap())
        }
    }
"""
    method_anchor = '    private fun addSection(title: String, subtitle: String, body: LinearLayout.() -> Unit) {'
    if s.count(method_anchor) != 1:
        raise SystemExit("Component catalogue: addSection method anchor missing or ambiguous")
    s = s.replace(method_anchor, method + "\n" + method_anchor, 1)
    s += "\n// " + marker + "\n"
    activity.write_text(s, encoding="utf-8")
print("Theme Studio native component catalogue installed (draft-only).")
