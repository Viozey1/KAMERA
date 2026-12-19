#!/usr/bin/env python3
"""Apply the active Theme Studio profile to recording and backup screens only."""
from pathlib import Path
BASE = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
recording = BASE / "RecordingLibraryActivity.kt"
s = recording.read_text(encoding="utf-8")
repls = [
("        val d=resources.displayMetrics.density\n", "        val theme = BulutThemeStore.active(this)\n        val d=resources.displayMetrics.density\n"),
("background=GradientDrawable(GradientDrawable.Orientation.TL_BR,\n                intArrayOf(BulutDesignTokens.COLOR_ON_SURFACE_VARIANT,BulutDesignTokens.COLOR_ON_SURFACE_VARIANT,BulutDesignTokens.COLOR_ON_SURFACE_VARIANT))", "setBackgroundColor(BulutThemeColors.int(theme.background))"),
("textSize = BulutDesignTokens.TEXT_SIZE_22_SP;setTextColor(BulutDesignTokens.COLOR_PRIMARY)", "textSize = BulutDesignTokens.TEXT_SIZE_22_SP * theme.textScale;setTextColor(BulutThemeColors.int(theme.primary))"),
("textSize = BulutDesignTokens.TEXT_SIZE_13_SP;setTextColor(0xff405b79.toInt())", "textSize = BulutDesignTokens.TEXT_SIZE_13_SP * theme.textScale;setTextColor(BulutThemeColors.int(theme.textSecondary))"),
("        root.addView(list);setContentView(ScrollView(this).apply{addView(root)})\n        load()", "        root.addView(list);setContentView(ScrollView(this).apply{addView(root)})\n        BulutThemeComponents.applySystemBars(this, theme)\n        load()"),
("        list.removeAllViews()\n        val d=resources.displayMetrics.density", "        list.removeAllViews()\n        val theme = BulutThemeStore.active(this)\n        val d=resources.displayMetrics.density"),
("text=\"Kayıtlar okunamadı: \"+(e.message?: \"hata\");setTextColor(BulutDesignTokens.COLOR_PRIMARY)", "text=\"Kayıtlar okunamadı: \"+(e.message?: \"hata\");setTextColor(BulutThemeColors.int(theme.danger))"),
("textSize = BulutDesignTokens.TEXT_SIZE_14_SP;setTextColor(BulutDesignTokens.COLOR_PRIMARY)", "textSize = BulutDesignTokens.TEXT_SIZE_14_SP * theme.textScale;setTextColor(BulutThemeColors.int(theme.textSecondary))"),
("    private fun row(name:String,date:Long,size:Long,duration:Long,uri:Uri,dp:(Int)->Int){\n        val card=LinearLayout(this).apply{", "    private fun row(name:String,date:Long,size:Long,duration:Long,uri:Uri,dp:(Int)->Int){\n        val theme = BulutThemeStore.active(this)\n        val card=LinearLayout(this).apply{"),
("background=GradientDrawable().apply{setColor(BulutDesignTokens.COLOR_ON_SURFACE);cornerRadius=dp(BulutDesignTokens.DP_16).toFloat();setStroke(dp(BulutDesignTokens.DP_1),BulutDesignTokens.COLOR_ON_SURFACE_VARIANT)}", "background=GradientDrawable().apply{setColor(BulutThemeColors.int(theme.surface));cornerRadius=dp(theme.cardRadiusDp).toFloat();setStroke(dp(BulutDesignTokens.DP_1),BulutThemeColors.int(theme.outline))}"),
("text=name;textSize = BulutDesignTokens.TEXT_SIZE_14_SP;setTextColor(BulutDesignTokens.COLOR_PRIMARY)", "text=name;textSize = BulutDesignTokens.TEXT_SIZE_14_SP * theme.textScale;setTextColor(BulutThemeColors.int(theme.text))"),
("textSize = BulutDesignTokens.TEXT_SIZE_12_SP;setTextColor(0xff405b79.toInt())", "textSize = BulutDesignTokens.TEXT_SIZE_12_SP * theme.textScale;setTextColor(BulutThemeColors.int(theme.textSecondary))"),
("text=\"▶ Oynat\";setTextColor(BulutDesignTokens.COLOR_PRIMARY)", "text=\"▶ Oynat\";setTextColor(BulutThemeColors.int(theme.primary))"),
("text=\"Paylaş\";setTextColor(BulutDesignTokens.COLOR_PRIMARY)", "text=\"Paylaş\";setTextColor(BulutThemeColors.int(theme.primary))"),
("text=\"Sil\";setTextColor(0xffffdddd.toInt())", "text=\"Sil\";setTextColor(BulutThemeColors.int(theme.danger))"),
("        BulutVisualSystem.apply(this)", "        BulutThemeComponents.applySystemBars(this)"),
]
for old,new in repls:
 if old not in s: raise SystemExit(f"Recording theme patch anchor missing: {old[:90]!r}")
 s=s.replace(old,new,1)
recording.write_text(s,encoding="utf-8")
backup=BASE/"CameraBackupActivity.kt"
s=backup.read_text(encoding="utf-8")
repls=[
("        val d = resources.displayMetrics.density\n","        val theme = BulutThemeStore.active(this)\n        val d = resources.displayMetrics.density\n"),
("background = GradientDrawable(GradientDrawable.Orientation.TL_BR,\n                intArrayOf(BulutDesignTokens.COLOR_ON_SURFACE_VARIANT, BulutDesignTokens.COLOR_ON_SURFACE_VARIANT, BulutDesignTokens.COLOR_ON_SURFACE_VARIANT))","setBackgroundColor(BulutThemeColors.int(theme.background))"),
("text = \"Kamera yedeği\"; textSize = BulutDesignTokens.TEXT_SIZE_24_SP; setTextColor(BulutDesignTokens.COLOR_ON_SURFACE)","text = \"Kamera yedeği\"; textSize = BulutDesignTokens.TEXT_SIZE_24_SP * theme.textScale; setTextColor(BulutThemeColors.int(theme.text))"),
("textSize = BulutDesignTokens.TEXT_SIZE_14_SP; setTextColor(BulutDesignTokens.COLOR_PRIMARY)","textSize = BulutDesignTokens.TEXT_SIZE_14_SP * theme.textScale; setTextColor(BulutThemeColors.int(theme.textSecondary))"),
("text = label; isAllCaps = false; setTextColor(BulutDesignTokens.COLOR_ON_SURFACE)","text = label; isAllCaps = false; textSize = 14f * theme.textScale; setTextColor(BulutThemeColors.int(theme.text))"),
("setColor(BulutDesignTokens.COLOR_ON_SURFACE); cornerRadius = dp(BulutDesignTokens.DP_16).toFloat()\n                    setStroke(dp(BulutDesignTokens.DP_1), BulutDesignTokens.COLOR_ON_SURFACE_VARIANT)","setColor(BulutThemeColors.int(theme.primary)); cornerRadius = dp(theme.buttonRadiusDp).toFloat()\n                    setStroke(dp(BulutDesignTokens.DP_1), BulutThemeColors.int(theme.outline))"),
("textSize = BulutDesignTokens.TEXT_SIZE_12_SP; setTextColor(BulutDesignTokens.COLOR_PRIMARY)","textSize = BulutDesignTokens.TEXT_SIZE_12_SP * theme.textScale; setTextColor(BulutThemeColors.int(theme.textSecondary))"),
("        setContentView(root)\n","        setContentView(root)\n        BulutThemeComponents.applySystemBars(this, theme)\n"),
]
for old,new in repls:
 if old not in s: raise SystemExit(f"Backup theme patch anchor missing: {old[:90]!r}")
 s=s.replace(old,new,1)
s=s.replace("inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD\n","inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD\n            setTextColor(BulutThemeColors.int(BulutThemeStore.active(this@CameraBackupActivity).text))\n            setHintTextColor(BulutThemeColors.int(BulutThemeStore.active(this@CameraBackupActivity).textSecondary))\n",1)
backup.write_text(s,encoding="utf-8")
print("Applied active Theme Studio colors, typography, surfaces, button styling, and system bars to recording and encrypted-backup screens.")
print("MediaStore queries, playback/share/delete actions, backup format, AES-GCM/PBKDF2, import/export flows remain unchanged.")
