#!/usr/bin/env python3
"""Static contract checks for the approval-gated Bulut Kamera Theme Studio."""
from pathlib import Path
import re

ui = Path("scripts/patch_theme_studio_ui.py").read_text(encoding="utf-8")
core = Path("scripts/patch_theme_studio.py").read_text(encoding="utf-8")
home = Path("scripts/patch_theme_studio_home.py").read_text(encoding="utf-8")

families = [
    "Glass Premium", "Professional", "Neon Blue", "Minimal", "Dark Control",
    "Classic Blue", "Material", "Fluent", "Neumorphism", "Cyber", "Midnight",
    "Light Premium", "Soft Gradient", "Industrial", "High Contrast",
]
for name in families:
    if f'"{name}"' not in ui or f'"{name}" ->' not in ui:
        raise SystemExit(f"Theme Studio preset is listed without a profile mapping: {name}")

ui_contract = [
    "Buton görünümü", "Yazı tipi", "Renk paleti", "Diğer renk rolleri",
    "Yazı ve buton ölçüleri", "Kart ve ikon stili", "Navigasyon ve kamera düzeni",
    "Canlı örnek", "Giriş alanı ve menü tasarımı", "BulutThemeComponents.menuItem(this@ThemeStudioActivity", "BulutThemeComponents.textField", "BulutThemeComponents.icon",
    "profile.navigationStyle", "Bu tasarımı onayla ve kilitle", "Temanın kilidini aç",
]
for marker in ui_contract:
    if marker not in ui:
        raise SystemExit(f"Theme Studio UI control missing: {marker}")

core_contract = [
    "object BulutThemeStore", "fun saveDraft(", "fun approveDraft(",
    "fun unlockForEditing(", "fun active(", "object BulutThemeComponents",
    "fun button(", "fun menuItem(", "inputStyle", "menuStyle", "fun card(", "fun textField(", "fun icon(", "approved_locked",
]
for marker in core_contract:
    if marker not in core:
        raise SystemExit(f"Theme Studio persistence/component contract missing: {marker}")

# Ensure the visible preset picker and profile factory stay in sync.
picker = re.search(r'optionRow\(listOf\((.*?)\), profile.name\)', ui, re.S)
if not picker:
    raise SystemExit("Theme Studio preset picker not found")
listed = set(re.findall(r'"([^"]+)"', picker.group(1)))
missing = set(families) - listed
if missing:
    raise SystemExit("Preset picker is missing: " + ", ".join(sorted(missing)))

home_contract = [
    'BulutThemeStore.active(this)', 'BulutThemeComponents.applySystemBars', 'activeHomeTheme.primary', 'activeHomeTheme.text', 'activeHomeTheme.textSecondary',
    'cameraGridColumns.coerceIn', 'theme.cardRadiusDp', 'theme.cardStyle', 'theme.iconStyle', 'theme.outline', 'theme.success', 'theme.surfaceAlt',
    'theme.textScale', 'buildCameraCard(profile: CameraProfile)',
]
for marker in home_contract:
    if marker not in home:
        raise SystemExit(f"Theme Studio home integration contract missing: {marker}")

library = Path("scripts/patch_theme_studio_library.py").read_text(encoding="utf-8")
library_contract = [
    "RecordingLibraryActivity.kt", "CameraBackupActivity.kt",
    "BulutThemeStore.active(this)", "theme.cardRadiusDp", "theme.textScale",
    "theme.danger", "BulutThemeComponents.applySystemBars",
    "AES-GCM/PBKDF2", "MediaStore queries",
]
for marker in library_contract:
    if marker not in library:
        raise SystemExit(f"Theme Studio library-screen integration contract missing: {marker}")

settings = Path("scripts/patch_theme_studio_settings.py").read_text(encoding="utf-8")
settings_contract = [
    "activeSettingsTheme", "settingsPanel", "homeNav", "settingsNav",
    "activeSettingsTheme.background", "activeSettingsTheme.primary",
    "activeSettingsTheme.textScale", "activeSettingsTheme.surfaceAlt",
]
for marker in settings_contract:
    if marker not in settings:
        raise SystemExit(f"Theme Studio Settings integration contract missing: {marker}")

# Verify existing Settings actions and navigation in the generated Android source,
# rather than incorrectly expecting unrelated handler names in the visual patch script.
main_activity = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt").read_text(encoding="utf-8")
settings_behavior_contract = [
    "checkForAppUpdate()", "CameraBackupActivity::class.java",
    "ThemeStudioActivity::class.java", "mainNavBar", "themeStudioSetting",
]
for marker in settings_behavior_contract:
    if marker not in main_activity:
        raise SystemExit(f"Settings behavior was not preserved in generated MainActivity: {marker}")

camera_entry = Path("scripts/patch_theme_studio_camera_entry.py").read_text(encoding="utf-8")
camera_entry_contract = [
    "BULUT_THEME_CAMERA_ENTRY_V1", "applyBulutThemeToCameraForm",
    "BulutThemeStore.active(this)", "profile.buttonStyle", "profile.textScale",
    "BULUT_THEME_QR_CAPTURE_V1", "BulutThemeComponents.applySystemBars",
    "BulutThemeColors.int(theme.primary)",
]
for marker in camera_entry_contract:
    if marker not in camera_entry:
        raise SystemExit(f"Theme Studio camera-entry integration contract missing: {marker}")

print(f"Theme Studio static checks passed: {len(families)} preset families, "
      f"{len(ui_contract)} editor sections, input/menu variants, approval lock and shared component APIs.")
