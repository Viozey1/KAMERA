#!/usr/bin/env python3
"""Bind Settings and bottom navigation to the active approved Theme Studio profile."""
from pathlib import Path

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = p.read_text(encoding="utf-8")
anchor = "        // Bulut floating bottom navigation\n        val settingsPanel = LinearLayout(this).apply {"
if s.count(anchor) != 1:
    raise SystemExit("Settings theme patch: unique settings panel anchor missing")
s = s.replace(anchor, "        // Bulut floating bottom navigation\n        val activeSettingsTheme = BulutThemeStore.active(this)\n        val settingsPanel = LinearLayout(this).apply {", 1)
repls = [
("intArrayOf(BulutDesignTokens.COLOR_BACKGROUND, BulutDesignTokens.COLOR_BACKGROUND, BulutDesignTokens.COLOR_BACKGROUND))\n                .apply { cornerRadius = BulutDesignTokens.DP_28*density; setStroke((BulutDesignTokens.DP_1*density).toInt(), BulutDesignTokens.COLOR_PRIMARY) }",
 "intArrayOf(BulutThemeColors.int(activeSettingsTheme.background), BulutThemeColors.int(activeSettingsTheme.background), BulutThemeColors.int(activeSettingsTheme.background)))\n                .apply { cornerRadius = activeSettingsTheme.cardRadiusDp*density; setStroke((BulutDesignTokens.DP_1*density).toInt(), BulutThemeColors.int(activeSettingsTheme.outline)) }"),
("text = \"Ayarlar\"; textSize = BulutDesignTokens.TEXT_SIZE_25_SP; setTextColor(BulutDesignTokens.COLOR_ON_SURFACE)",
 "text = \"Ayarlar\"; textSize = BulutDesignTokens.TEXT_SIZE_25_SP * activeSettingsTheme.textScale; setTextColor(BulutThemeColors.int(activeSettingsTheme.text))"),
("text = \"Bulut Kamera uygulama ayarları\"; textSize = BulutDesignTokens.TEXT_SIZE_13_SP\n            setTextColor(BulutDesignTokens.COLOR_PRIMARY)",
 "text = \"Bulut Kamera uygulama ayarları\"; textSize = BulutDesignTokens.TEXT_SIZE_13_SP * activeSettingsTheme.textScale\n            setTextColor(BulutThemeColors.int(activeSettingsTheme.textSecondary))"),
("text = \"↻   Güncellemeleri kontrol et\"; textSize = BulutDesignTokens.TEXT_SIZE_16_SP; setTextColor(BulutDesignTokens.COLOR_ON_SURFACE)",
 "text = \"↻   Güncellemeleri kontrol et\"; textSize = BulutDesignTokens.TEXT_SIZE_16_SP * activeSettingsTheme.textScale; setTextColor(BulutThemeColors.int(activeSettingsTheme.text))"),
("background = GradientDrawable().apply { setColor(BulutDesignTokens.COLOR_PRIMARY); cornerRadius=BulutDesignTokens.DP_18*density; setStroke((BulutDesignTokens.DP_1*density).toInt(),BulutDesignTokens.COLOR_PRIMARY) }",
 "background = GradientDrawable().apply { setColor(BulutThemeColors.int(activeSettingsTheme.primary)); cornerRadius=activeSettingsTheme.buttonRadiusDp*density; setStroke((BulutDesignTokens.DP_1*density).toInt(),BulutThemeColors.int(activeSettingsTheme.outline)) }"),
("setTextColor(BulutDesignTokens.COLOR_ON_SURFACE)\n            setPadding((BulutDesignTokens.DP_16*density).toInt(), (BulutDesignTokens.DP_17*density).toInt()",
 "setTextColor(BulutThemeColors.int(activeSettingsTheme.text))\n            setPadding((BulutDesignTokens.DP_16*density).toInt(), (BulutDesignTokens.DP_17*density).toInt()"),
("setColor(BulutDesignTokens.COLOR_PRIMARY); cornerRadius=BulutDesignTokens.DP_18*density\n                setStroke((BulutDesignTokens.DP_1*density).toInt(), BulutDesignTokens.COLOR_PRIMARY)",
 "setColor(BulutThemeColors.int(activeSettingsTheme.primary)); cornerRadius=activeSettingsTheme.buttonRadiusDp*density\n                setStroke((BulutDesignTokens.DP_1*density).toInt(), BulutThemeColors.int(activeSettingsTheme.outline))"),
("textSize = BulutDesignTokens.TEXT_SIZE_13_SP\n            setTextColor(BulutDesignTokens.COLOR_PRIMARY)",
 "textSize = BulutDesignTokens.TEXT_SIZE_13_SP * activeSettingsTheme.textScale\n            setTextColor(BulutThemeColors.int(activeSettingsTheme.textSecondary))"),
("text = packageManager.getPackageInfo(packageName, 0).versionName.orEmpty(); textSize = BulutDesignTokens.TEXT_SIZE_13_SP; setTextColor(BulutDesignTokens.COLOR_PRIMARY)",
 "text = packageManager.getPackageInfo(packageName, 0).versionName.orEmpty(); textSize = BulutDesignTokens.TEXT_SIZE_13_SP * activeSettingsTheme.textScale; setTextColor(BulutThemeColors.int(activeSettingsTheme.textSecondary))"),
("setColor(BulutDesignTokens.COLOR_PRIMARY); cornerRadius=BulutDesignTokens.DP_25*density\n                setStroke((BulutDesignTokens.DP_1*density).toInt(),BulutDesignTokens.COLOR_PRIMARY)",
 "setColor(BulutThemeColors.int(activeSettingsTheme.surfaceAlt)); cornerRadius=activeSettingsTheme.cardRadiusDp*density\n                setStroke((BulutDesignTokens.DP_1*density).toInt(),BulutThemeColors.int(activeSettingsTheme.outline))"),
("setColor(if(selected) BulutDesignTokens.COLOR_ONLINE else BulutDesignTokens.COLOR_TRANSPARENT)\n                    cornerRadius=BulutDesignTokens.DP_20*density",
 "setColor(if(selected) BulutThemeColors.int(activeSettingsTheme.primary) else BulutDesignTokens.COLOR_TRANSPARENT)\n                    cornerRadius=activeSettingsTheme.buttonRadiusDp*density"),
("setTextColor(if(selected) BulutDesignTokens.COLOR_ON_SURFACE else BulutDesignTokens.COLOR_ACCENT)",
 "setTextColor(if(selected) BulutThemeColors.int(activeSettingsTheme.text) else BulutThemeColors.int(activeSettingsTheme.textSecondary))"),
("homeNav.background=GradientDrawable().apply { setColor(if(home) BulutDesignTokens.COLOR_ONLINE else BulutDesignTokens.COLOR_TRANSPARENT); cornerRadius=BulutDesignTokens.DP_20*density }",
 "homeNav.background=GradientDrawable().apply { setColor(if(home) BulutThemeColors.int(activeSettingsTheme.primary) else BulutDesignTokens.COLOR_TRANSPARENT); cornerRadius=activeSettingsTheme.buttonRadiusDp*density }"),
("settingsNav.background=GradientDrawable().apply { setColor(if(!home) BulutDesignTokens.COLOR_ONLINE else BulutDesignTokens.COLOR_TRANSPARENT); cornerRadius=BulutDesignTokens.DP_20*density }",
 "settingsNav.background=GradientDrawable().apply { setColor(if(!home) BulutThemeColors.int(activeSettingsTheme.primary) else BulutDesignTokens.COLOR_TRANSPARENT); cornerRadius=activeSettingsTheme.buttonRadiusDp*density }"),
]
for old, new in repls:
    if old not in s:
        raise SystemExit("Settings theme patch anchor missing: " + old[:100].replace("\n", " "))
    s = s.replace(old, new, 1)
s = s.replace(
    "if (active) BulutDesignTokens.COLOR_ON_SURFACE else BulutDesignTokens.COLOR_PRIMARY",
    "if (active) BulutThemeColors.int(activeSettingsTheme.text) else BulutThemeColors.int(activeSettingsTheme.textSecondary)"
)
p.write_text(s, encoding="utf-8")
print("Applied active Theme Studio profile to Settings panel and bottom navigation.")
print("Update, backup, Theme Studio launch actions and tab navigation behavior remain unchanged.")
