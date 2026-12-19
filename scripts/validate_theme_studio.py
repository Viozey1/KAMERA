#!/usr/bin/env python3
"""Static contract checks for the approval-gated Bulut Kamera Theme Studio."""
from pathlib import Path
import re

ui = Path("scripts/patch_theme_studio_ui.py").read_text(encoding="utf-8")
core = Path("scripts/patch_theme_studio.py").read_text(encoding="utf-8")
home = Path("scripts/patch_theme_studio_home.py").read_text(encoding="utf-8")

families = [
    "Bulut Cam Mavi", "Glass Premium", "Professional", "Neon Blue", "Minimal", "Dark Control",
    "Classic Blue", "Material", "Fluent", "Neumorphism", "Cyber", "Midnight",
    "Light Premium", "Soft Gradient", "Industrial", "High Contrast",
]
for name in families:
    if f'"{name}"' not in ui or f'"{name}" ->' not in ui:
        raise SystemExit(f"Theme Studio preset is listed without a profile mapping: {name}")

ui_contract = [
    "Buton görünümü", "Yazı tipi", "Renk paleti", "Diğer renk rolleri",
    "Yazı ve buton ölçüleri", "Kart ve ikon stili", "Navigasyon ve kamera düzeni",
    "Canlı örnek", "Giriş alanı ve menü tasarımı", "PTZ yön kontrolü", "ptzControlStyle", "ptzControlSizeDp", "ptzButtonRadiusDp", "ptzSpeedPercent", "ptzPanelStyle", "BulutThemeComponents.menuItem(this@ThemeStudioActivity", "BulutThemeComponents.textField", "BulutThemeComponents.icon",
    "profile.navigationStyle", "Bu tasarımı onayla ve kilitle", "Temanın kilidini aç",
]
for marker in ui_contract:
    if marker not in ui:
        raise SystemExit(f"Theme Studio UI control missing: {marker}")

core_contract = [
    "object BulutThemeStore", "fun saveDraft(", "fun approveDraft(",
    "fun unlockForEditing(", "fun active(", "object BulutThemeComponents",
    "fun button(", "fun menuItem(", "inputStyle", "menuStyle", "fun card(", "fun textField(", "fun icon(", "approved_locked", "ptzControlStyle",
    "backgroundGradientStart", "backgroundGradientEnd", "surfaceAlpha", "buttonOpacity", "fun dialogSurface(",
    "fun styleDialog(", "fun refreshDialogs(", "fun stylePopupMenu(",
]

# Central component gateway: new UI must have a themed factory instead of owning its own visual tokens.
component_gateway_contract = [
    "fun dialog(", "fun statusBadge(", "fun cameraControl(", "fun popupItem(",
    "BulutThemeColors.int(profile.surface)", "BulutThemeStore.active(context)",
    "dialog(popup, context, profile)", "menuItem(context, \"\", false, profile)",
]
for marker in component_gateway_contract:
    if marker not in core:
        raise SystemExit(f"Central theme component gateway missing: {marker}")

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
    "ThemeStudioActivity::class.java", "mainNavBar", "studioNav", "bulut-main-nav-bar",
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

advanced_script = Path("scripts/patch_theme_studio_advanced_controls.py").read_text(encoding="utf-8")
for marker in [
    "Bileşen kontrol merkezi", "buttonTextSizeSp", "buttonElevationDp",
    "cardPaddingDp", "iconSizeDp", "iconGlyphSizeSp",
    "inputRadiusDp", "menuRadiusDp", "menuItemHeightDp",
    "animationStyle", "animationDurationMs", "componentStateStyle",
]:
    if marker not in advanced_script:
        raise SystemExit(f"Advanced Theme Studio control missing: {marker}")
advanced_core = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/BulutThemeStudio.kt").read_text(encoding="utf-8")
for marker in [
    "val buttonTextSizeSp", "val cardPaddingDp", "val iconSizeDp",
    "val inputRadiusDp", "val menuRadiusDp", "val animationStyle",
    "profile.animationDurationMs", "profile.menuItemHeightDp",
]:
    if marker not in advanced_core:
        raise SystemExit(f"Advanced Theme Studio component implementation missing: {marker}")
advanced_ui = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/ThemeStudioActivity.kt").read_text(encoding="utf-8")
for marker in ["Bileşen kontrol merkezi", "Dokunma animasyonu", "Bileşen durum kontrastı"]:
    if marker not in advanced_ui:
        raise SystemExit(f"Advanced Theme Studio editor section missing: {marker}")
workflow_source = Path(".github/workflows/build-apk.yml").read_text(encoding="utf-8")
if "python3 scripts/patch_theme_studio_advanced_controls.py" not in workflow_source:
    raise SystemExit("Advanced Theme Studio patch is not wired into the APK workflow")

catalog_script = Path("scripts/patch_theme_studio_component_catalog.py").read_text(encoding="utf-8")
for marker in ["BULUT_THEME_COMPONENT_CATALOG_V1", "addComponentCatalog()", "Buton durumları", "Metin hiyerarşisi", "Form ve seçim kontrolleri", "Yükleme ve durum", "Kamera kontrol araç çubuğu", "Bilgi / onay penceresi örneği", "Açılır pencere ve hap satırları", "BulutThemeComponents.popupItem", "BulutThemeComponents.dialogSurface"]:
    if marker not in catalog_script:
        raise SystemExit(f"Theme Studio component catalogue contract missing: {marker}")

all_screens_script = Path("scripts/patch_theme_studio_all_screens.py").read_text(encoding="utf-8")
all_screen_contract = [
    "BULUT_THEME_ALL_SCREENS_V1", "BulutThemeStore.active(activity)",
    "BulutVisualSystem.refresh(this)", "menuStyle", "inputStyle",
    "MainActivity", "ThemeStudioActivity", "BulutQrCaptureActivity",
    "CameraBackupActivity", "RecordingLibraryActivity",
    "RtspDiagnosticsActivity", "OnvifPtzActivity",
    "BulutVisualSystem.apply(this)",
]
for marker in all_screen_contract:
    if marker not in all_screens_script:
        raise SystemExit(f"All-screen Theme Studio integration contract missing: {marker}")

manifest = Path("source/bulutkamera-work/app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
screen_activities = [
    "MainActivity", "ThemeStudioActivity", "BulutQrCaptureActivity",
    "CameraBackupActivity", "RecordingLibraryActivity",
    "RtspDiagnosticsActivity", "OnvifPtzActivity",
]
for activity in screen_activities:
    if f'android:name=".{activity}"' not in manifest:
        raise SystemExit(f"Theme Studio screen missing from manifest: {activity}")

# Every declared in-app Activity must enter the shared visual system. This makes adding
# a new screen without theme integration a CI failure rather than a review-time surprise.
declared_activities = re.findall(r'<activity\\b[^>]*android:name="\\.([A-Za-z0-9_]+)"', manifest)
for activity in declared_activities:
    source_path = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera") / f"{activity}.kt"
    if not source_path.exists():
        continue
    source_text = source_path.read_text(encoding="utf-8")
    if "BulutVisualSystem.apply(this)" not in source_text and "BulutVisualSystem.applyTo(this" not in source_text and "BulutVisualSystem.refresh(this)" not in source_text:
        raise SystemExit(f"New Activity bypasses the central theme gateway: {activity}.kt")
generated_visual = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/BulutVisualSystem.kt").read_text(encoding="utf-8")
for marker in ["fun refresh(activity: Activity)", "styleTree(activity: Activity, view: View, theme: BulutThemeProfile)", "BulutThemeColors.int(theme.primary)"]:
    if marker not in generated_visual:
        raise SystemExit(f"Generated all-screen theme layer missing: {marker}")
main_activity = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt").read_text(encoding="utf-8")
if "BulutVisualSystem.refresh(this)" not in main_activity:
    raise SystemExit("MainActivity does not refresh the approved theme after returning from Theme Studio")

camera_controls = Path("scripts/patch_theme_studio_camera_controls.py").read_text(encoding="utf-8")
for marker in [
    "BULUT_THEME_CAMERA_CONTROLS_V1", "applyCameraDetailControlTheme()",
    "bulut-camera-control", "BulutThemeStore.active(this)",
    "android.graphics.drawable.RippleDrawable",
]:
    if marker not in camera_controls:
        raise SystemExit(f"Real camera control theme contract missing: {marker}")
generated_camera = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt").read_text(encoding="utf-8")
for marker in ["BULUT_THEME_CAMERA_CONTROLS_V1", "captureCameraSnapshot()", "toggleMotionDetection()", "toggleScreenRecording()", "RecordingLibraryActivity::class.java"]:
    if marker not in generated_camera:
        raise SystemExit(f"Real camera controls or their existing actions missing: {marker}")
generated_visual = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/BulutVisualSystem.kt").read_text(encoding="utf-8")
if 'view.tag == "bulut-camera-control"' not in generated_visual:
    raise SystemExit("Shared theme traversal does not preserve custom camera-control styling")


# PTZ interaction modes are real ONVIF controls, not decorative samples.
ptz_patch = Path("scripts/patch_ptz_control_modes.py").read_text(encoding="utf-8")
for marker in [
    "BULUT_ONVIF_PTZ_CONTROL_MODES_V1",
    "8 yönlü tuş takımı", "Analog joystick", "Dairesel yön kontrolü",
    "Dokunmatik yön paneli", "Profesyonel konsol",
    "BulutThemeStore.active(this).ptzControlStyle", "ptzTheme.ptzSpeedPercent", "ptzTheme.ptzControlSizeDp", "ptzTheme.ptzButtonRadiusDp", "ptzTheme.ptzPanelStyle", "ACTION_UP", "ACTION_CANCEL", "move(true)", "speedBar",
]:
    if marker not in ptz_patch:
        raise SystemExit(f"ONVIF PTZ control-mode patch contract missing: {marker}")
workflow = Path(".github/workflows/build-apk.yml").read_text(encoding="utf-8")
if "python3 scripts/patch_ptz_control_modes.py" not in workflow:
    raise SystemExit("Selectable ONVIF PTZ control modes are not wired into the APK workflow")


icon_patch = Path("scripts/patch_theme_studio_icon_catalog.py").read_text(encoding="utf-8")
for marker in ["BULUT_ICON_CATALOG_V1", "İkon kütüphanesi", "Gezinme", "Kamera", "İşlemler", "Bağlantı", "Güvenlik", "profile.iconStyle", "profile.iconSizeDp"]:
    if marker not in icon_patch:
        raise SystemExit(f"Theme Studio icon catalogue missing: {marker}")
live_patch = Path("scripts/patch_theme_studio_live_palette.py").read_text(encoding="utf-8")
for marker in ["KEY_LIVE_PREVIEW", "THEME_STUDIO_FLOATING_WINDOW_V1", "Renk paleti", "BULUT_THEME_STUDIO_NAV_V1", "THEME_PREVIEW_CHANGED", "themePreviewReceiver"]:
    if marker not in live_patch:
        raise SystemExit(f"Live Theme Studio feature missing: {marker}")

finish_patch = Path("scripts/patch_theme_studio_finish.py").read_text(encoding="utf-8")
for marker in [
    "BULUT_THEME_STUDIO_NAV_V2", "studioNav", "BULUT_THEME_LIVE_TOKEN_APPLICATION_V1",
    "baseTextSizesSp", "buttonTextSizeSp", "buttonElevationDp", "cardPaddingDp",
    "iconGlyphSizeSp", "inputRadiusDp", "menuRadiusDp", "menuItemHeightDp",
    "BULUT_THEME_HEX_FIELD_V1", "BULUT_THEME_NAMED_PROFILES_V1", "BULUT_THEME_MOTION_APPLICATION_V1", "BULUT_THEME_DENSITY_AND_STATES_V1", "applyComponentState", "densityScale", "interactionAnimator", "StateListAnimator", "BULUT_THEME_NAV_LAYOUT_MODES_V1", "saveNamedProfile", "savedProfiles", "deleteNamedProfile", "BulutVisualSystem",
]:
    if marker not in finish_patch:
        raise SystemExit(f"Theme Studio final integration contract missing: {marker}")
if "python3 scripts/patch_theme_studio_finish.py" not in workflow_source:
    raise SystemExit("Theme Studio final integration patch is not wired into the APK workflow")


bugfix_script = Path("scripts/patch_theme_studio_bugfixes.py").read_text(encoding="utf-8")
for marker in [
    "BULUT_THEME_UI_BUGFIXES_V1", "BULUT_ADD_MENU_STABILITY_V1",
    "0.78f", "0.68f", "Canlı önizlemeyi kapat",
    "HSVToColor", "0..345 step 15", "colors.chunked(8)", "isDestroyed",
    "ONVIF PTZ kontrolü", "RTSP bağlantı testi", "QR Kod ile Ekle", "P2P ile ekle", "IP ile ekle",
    "Kamera işlemleri", "anchor.post { if (!isFinishing && !isDestroyed) action() }",
]:
    if marker not in bugfix_script:
        raise SystemExit(f"Theme Studio bugfix contract missing: {marker}")
if "python3 scripts/patch_theme_studio_bugfixes.py" not in workflow_source:
    raise SystemExit("Theme Studio bugfix patch is not wired into the APK workflow")

popup_patch = Path("scripts/patch_theme_studio_popups.py").read_text(encoding="utf-8")
for marker in ["BULUT_POPUP_THEME_V1", "BulutThemeComponents.dialog(", "stylePopupMenu(", "refreshDialogs(activity)", "AlertDialog"]:
    if marker not in popup_patch:
        raise SystemExit(f"Shared popup migration contract missing: {marker}")
if "python3 scripts/patch_theme_studio_popups.py" not in workflow_source:
    raise SystemExit("Shared popup theme patch is not wired into the APK workflow")

generated_studio = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/BulutThemeStudio.kt").read_text(encoding="utf-8")
for marker in ["backgroundGradientStart", "backgroundGradientEnd", "surfaceAlpha", "fun dialogSurface(", "fun popupItem(", "fun styleDialog(", "fun stylePopupMenu("]:
    if marker not in generated_studio:
        raise SystemExit(f"Generated popup component factory missing: {marker}")
for path in Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera").glob("*.kt"):
    source = path.read_text(encoding="utf-8")
    if "AlertDialog.Builder(" in source and ".show()" in source and "BULUT_POPUP_THEME_V1" not in source and "BulutThemeComponents.styleDialog" not in source:
        raise SystemExit(f"Dialog source bypasses the shared popup theme: {path.name}")
    if "PopupMenu(" in source and "stylePopupMenu" not in source:
        raise SystemExit(f"PopupMenu bypasses the shared popup theme: {path.name}")
generated_visual = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/BulutVisualSystem.kt").read_text(encoding="utf-8")
if "BULUT_POPUP_WINDOWS_THEME_V1" not in generated_visual or "BulutThemeComponents.refreshDialogs(activity)" not in generated_visual:
    raise SystemExit("Activity refresh/global layout does not refresh active popup windows")

print(f"Theme Studio static checks passed: {len(families)} preset families, "
      f"{len(ui_contract)} editor sections, input/menu variants, approval lock and shared component APIs.")
