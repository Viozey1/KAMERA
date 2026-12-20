#!/usr/bin/env python3
"""CI gate for the reference blue-glass look + theme file freeze.

Usage:
  python3 scripts/verify_reference_glass.py              # generated-source gate + freeze check
  python3 scripts/verify_reference_glass.py --freeze     # freeze check only (works without generated sources)
  python3 scripts/verify_reference_glass.py --update-lock  # deliberate human action: re-record theme file hashes

Gate (runs on the generated Android sources after every patch):
  * reference resources, BulutDialog, alertDialogTheme, popup menu and snackbar styles are wired
  * BulutTheme.kt is the only Kotlin theme object and the IP/P2P add sheets use it
  * NEW raw Dialog(...), PopupWindow(...), BottomSheetDialog(...), MaterialAlertDialogBuilder(...),
    Date/TimePickerDialog(...) or an AlertDialog.Builder with a style other than R.style.BulutDialog
    fail the build. Build new popups with BulutTheme.newSheet(...). A file that
    must keep a deliberate exception carries the comment BULUT_REFERENCE_GLASS_OK.

Freeze: the theme scripts are recorded in scripts/theme_freeze.lock.json. Any later change fails
the build until a person runs --update-lock and commits the new lock.
"""
from pathlib import Path
import hashlib
import json
import re
import sys

SCRIPTS = Path("scripts")
LOCK = SCRIPTS / "theme_freeze.lock.json"
ROOT = Path("source/bulutkamera-work/app/src/main")
KT = ROOT / "java/com/bulut/kamera"
RES = ROOT / "res"
OK_MARK = "BULUT_REFERENCE_GLASS_OK"

# Baseline of raw constructs that exist today (reference popup + IP and P2P add sheets).
RAW_DIALOG_BASELINE = {"MainActivity.kt": 3}
FORBIDDEN = {
    "PopupWindow": r"(?<![A-Za-z])PopupWindow\(",
    "BottomSheetDialog": r"BottomSheetDialog\(",
    "MaterialAlertDialogBuilder": r"MaterialAlertDialogBuilder\(",
    "DatePickerDialog": r"(?<![A-Za-z])DatePickerDialog\(",
    "TimePickerDialog": r"(?<![A-Za-z])TimePickerDialog\(",
}
RAW_DIALOG = re.compile(r"(?<![A-Za-z])Dialog\(")
BUILDER = re.compile(r"AlertDialog\.Builder\(([^()]*(?:\([^()]*\))?[^()]*)\)")


def frozen_files():
    patterns = ["patch_modern_ui.py", "patch_home_preview_design.py", "patch_preview_camera_ui.py",
                "patch_preview_exact_parity.py", "patch_design_system.py", "patch_approved_light_ui.py",
                "patch_ui_polish.py", "patch_force_single_bulut_theme.py", "audit_design_system.py", "verify_bulut_theme_gate.py",
                "patch_reference_glass_everywhere.py",
                "consolidate_bulut_theme.py", "patch_camera_flow_theme.py",
                "centralize_bulut_theme.py", "patch_bulut_theme_extended_tokens.py", "enforce_single_screen_background.py", "bulut_theme_tokens.json",
                "verify_theme_generator_ownership.py", "verify_theme_preflight.py", "verify_reference_glass.py",
                # UI generators whose output is normalized by patch_design_system.py.
                "patch_camera_backup.py", "patch_channel_fullscreen.py", "patch_landscape_fullscreen.py",
                "patch_user_corrections.py", "patch_dmss_profile_and_form_buttons.py",
                "patch_camera_player_fill.py", "patch_camera_viewer_sizing.py", "patch_multibrand.py",
                "patch_camera_detail_navigation.py", "patch_settings_version_label.py",
                "patch_remote_ui.py", "patch_requested_features.py",
                "patch_auto_channels.py", "patch_p2p_profiles.py",
                "patch_screen_recording.py", "patch_ptz_control_modes.py",
                "patch_p2p_diagnostics.py", "patch_generic_rtsp_diagnostics.py",
                "patch_camera_snapshot.py", "patch_motion_detection.py",
                "patch_onvif_ptz.py", "patch_onvif_ptz_theme.py", "patch_onvif_presets.py",
                "patch_qr_gallery_picker.py", "patch_qr_auto_add.py",
                "patch_qr_universal_formats.py", "patch_xmeye_funsdk_qr.py"]
    found = set()
    for pattern in patterns:
        found.update(p for p in SCRIPTS.glob(pattern) if p.is_file())
    return sorted(found)


def digest(path: Path) -> str:
    # Match GitHub's immutable blob identifier so lock values can be checked
    # directly against the repository's current file objects.
    data = path.read_bytes()
    return hashlib.sha1(f"blob {len(data)}\0".encode("utf-8") + data).hexdigest()


def freeze_check() -> list:
    errors = []
    if not LOCK.exists():
        return ["scripts/theme_freeze.lock.json is missing; run: python3 scripts/verify_reference_glass.py --update-lock"]
    recorded = json.loads(LOCK.read_text(encoding="utf-8")).get("files", {})
    current = {str(p): digest(p) for p in frozen_files()}
    for name, h in current.items():
        if name not in recorded:
            errors.append(f"new theme file not in freeze lock: {name}")
        elif recorded[name] != h:
            errors.append(f"theme file changed after freeze: {name}")
    for name in recorded:
        if name not in current:
            errors.append(f"frozen theme file removed: {name}")
    return errors


SAFE_UI_FILES = {
    "BulutUiBehavior.kt", "CameraBackupActivity.kt",
    "RecordingLibraryActivity.kt", "OnvifPtzActivity.kt",
    "BulutQrCaptureActivity.kt", "RtspDiagnosticsActivity.kt",
    "XmeyeFunSdkConnection.kt",
}
PROTECTED_UI_NAME = re.compile(
    r"(?:Live|Monitor|Viewer|Player|Stream|Playback|MultiView|SplitView|CameraPreview)",
    re.IGNORECASE,
)

def discover_safe_ui_paths():
    paths = {KT / name for name in SAFE_UI_FILES if (KT / name).is_file()}
    for path in KT.rglob("*.kt"):
        if path.name == "MainActivity.kt":
            continue
        if not path.name.endswith(("Activity.kt", "Fragment.kt")):
            continue
        if PROTECTED_UI_NAME.search(path.stem):
            continue
        paths.add(path)
    return sorted(paths)

MAIN_SAFE_METHODS = {
    "handleQrCameraCode", "addRtspCameraFromQr", "buildCameraCard", "showCameraCardOptions",
    "showBulutAddMenu", "renderSavedCameras",
    "showAddCameraIpScreen", "showAddCameraP2pScreen",
    "buildCameraDetailOverlay", "setDetailFullscreen", "openChannelFullscreen",
    "startMultiCameraPlayback", "startDahuaChannelGrid",
}

def kotlin_block_end(source: str, opening: int) -> int:
    depth = 0
    quote = None
    escaped = False
    line_comment = False
    block_comment = False
    i = opening
    while i < len(source):
        ch = source[i]
        nxt = source[i + 1] if i + 1 < len(source) else ""
        if line_comment:
            if ch == "\n": line_comment = False
        elif block_comment:
            if ch == "*" and nxt == "/": block_comment = False; i += 1
        elif quote:
            if escaped: escaped = False
            elif ch == "\\": escaped = True
            elif ch == quote: quote = None
        elif ch == "/" and nxt == "/": line_comment = True; i += 1
        elif ch == "/" and nxt == "*": block_comment = True; i += 1
        elif ch in ('"', "'"): quote = ch
        elif ch == "{": depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0: return i + 1
        i += 1
    raise SystemExit("Unbalanced Kotlin method while verifying safe theme surfaces")

def main_safe_chunks(source: str):
    spans = []
    for name in MAIN_SAFE_METHODS:
        match = re.search(r"(?m)^    private fun " + re.escape(name) + r"\s*\(", source)
        if match:
            opening = source.find("{", match.start())
            if opening >= 0:
                spans.append((match.start(), kotlin_block_end(source, opening)))
    # Include detail/fullscreen chrome and the visual construction portions of multi-camera
    # grids. Stream calls and PlayerView resize modes remain unchanged; only literal values
    # for colors, text, radii and dimensions are replaced with equal-valued theme tokens.
    layout_start = source.find("        val pad = (16 * resources.displayMetrics.density).toInt()")
    layout_end = source.find("            .forEach { root.addView(it) }", layout_start)
    if layout_start >= 0 and layout_end > layout_start:
        spans.append((layout_start, layout_end + len("            .forEach { root.addView(it) }")))
    start = source.find("        window.statusBarColor =")
    end = source.find("                buildCameraDetailOverlay(screen, root)", start)
    if start >= 0 and end > start: spans.append((start, end))
    header_start = source.find("        val cameraSectionHeader =")
    header_end = source.find("        root.addView(cameraSectionHeader", header_start)
    if header_start >= 0 and header_end > header_start:
        line_end = source.find("\n", header_end)
        spans.append((header_start, line_end if line_end >= 0 else len(source)))
    live_start = source.find("    private val detailLivePoll = object : Runnable {")
    live_end = source.find("    private var detailFullscreen", live_start)
    if live_start >= 0 and live_end > live_start:
        spans.append((live_start, live_end))
    # Settings is safe UI: include the generated backup card and version footer,
    # but do not extend into the live monitor/detail playback composition.
    backup_start = source.find("        val backupSetting = TextView(this).apply {")
    backup_end = source.find("        settingsPanel.addView(backupSetting)", backup_start)
    if backup_start >= 0 and backup_end > backup_start:
        line_end = source.find("\n", backup_end)
        spans.append((backup_start, line_end if line_end >= 0 else len(source)))
    version_anchor = 'text = packageManager.getPackageInfo(packageName, 0).versionName.orEmpty(); textSize = 13f; setTextColor(Color.rgb(215,237,255))'
    version_start = source.find(version_anchor)
    if version_start >= 0:
        line_start = source.rfind("\n", 0, version_start) + 1
        line_end = source.find("\n", version_start)
        spans.append((line_start, line_end if line_end >= 0 else len(source)))
    spans.sort()
    merged = []
    for a, b in spans:
        if merged and a < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else: merged.append((a, b))
    return [source[a:b] for a, b in merged]

def raw_appearance(chunk: str) -> bool:
    patterns = (
        r"(?:android\.graphics\.)?Color\.(?:rgb|argb|parseColor|WHITE|BLACK|TRANSPARENT)\b",
        r"textSize\s*=\s*\d+(?:\.\d+)?f\b",
        r"cornerRadius\s*=\s*\d+(?:\.\d+)?f\b",
        r"\bdp\(\s*\d+\s*\)",
        r"\bpx\(\s*\d+(?:\.\d+)?f?\s*\)",
        r"(?<![\w.])\d+f?\s*\*\s*(?:resources\.displayMetrics\.)?density\b",
    )
    patterns += (
        r"(?:setColor|setTextColor|setBackgroundColor|backgroundTintList|paint\.color|\.color)\s*(?:=|\()\s*(?:ColorStateList\.valueOf\()?0x[0-9A-Fa-f]{6,8}\b",
        r"setStroke\s*\([^,]+,\s*0x[0-9A-Fa-f]{6,8}\b",
        r"setTextColor\s*\(\s*-1\s*\)",
        r"(?:paint\.)?textSize\s*=\s*\d+(?:\.\d+)?f?\b",
        r"setTextSize\s*\([^)]*\b\d+(?:\.\d+)?f?\b",
    )
    return any(re.search(pattern, chunk) for pattern in patterns)

def gate_check() -> list:
    errors = []
    must_exist = [
        RES / "values/bulut_theme.xml",
        RES / "drawable/bulut_ref_panel_bg.xml",
        RES / "drawable/bulut_ref_dialog_bg.xml", RES / "drawable/bulut_ref_item_bg.xml",
        RES / "drawable/bulut_ref_popup_bg.xml", RES / "drawable/bulut_ref_snackbar_bg.xml",
        KT / "BulutTheme.kt", KT / "BulutUiBehavior.kt",
    ]
    for path in must_exist:
        if not path.exists():
            errors.append(f"missing reference file: {path}")
    if errors:
        return errors
    for duplicate in ("colors.xml", "dimens.xml", "styles.xml", "themes.xml",
                      "bulut_dialog.xml", "bulut_reference_glass.xml"):
        if (RES / "values" / duplicate).exists():
            errors.append(f"duplicate theme resource file remains: values/{duplicate}; use bulut_theme.xml")
    for duplicate in ("bulut_dialog_bg.xml", "bulut_bubble.xml"):
        if (RES / "drawable" / duplicate).exists():
            errors.append(f"obsolete duplicate theme drawable remains: drawable/{duplicate}; use the reference glass assets")
    theme_values = (RES / "values/bulut_theme.xml").read_text(encoding="utf-8")
    colors = theme_values
    dimens = theme_values
    for token in ("bulut_ref_gradient_start", "bulut_ref_gradient_mid", "bulut_ref_gradient_end",
                  "bulut_ref_item_fill", "bulut_ref_item_stroke", "bulut_ref_detail"):
        if f'name="{token}"' not in colors:
            errors.append(f"central colors.xml is missing {token}")
    for token in ("bulut_ref_panel_radius", "bulut_ref_item_radius", "bulut_ref_panel_padding",
                  "bulut_ref_item_gap", "bulut_ref_dialog_inset", "bulut_ref_stroke",
                  "bulut_ref_button_min_height", "bulut_ref_button_padding_h", "bulut_ref_bottom_offset"):
        if f'name="{token}"' not in dimens:
            errors.append(f"central dimens.xml is missing {token}")
    if errors:
        return errors

    wiring = {
        RES / "values/bulut_theme.xml": [
            "@drawable/bulut_ref_dialog_bg", "@drawable/bulut_ref_item_bg",
            'name="android:alertDialogTheme">@style/BulutDialog',
            "@drawable/bulut_ref_popup_bg", "@drawable/bulut_ref_snackbar_bg",
        ],
    }
    for path, needles in wiring.items():
        text = path.read_text(encoding="utf-8")
        for needle in needles:
            if needle not in text:
                errors.append(f"{path.name}: reference wiring missing: {needle}")

    for kt in sorted(KT.rglob("*.kt")):
        text = kt.read_text(encoding="utf-8")
        if kt.name == "BulutTheme.kt":
            continue  # the single canonical theme owns shared Dialog construction
        rel = kt.name
        raw = len(RAW_DIALOG.findall(text))
        allowed = RAW_DIALOG_BASELINE.get(rel, 0)
        if raw > allowed:
            errors.append(f"{rel}: {raw - allowed} new raw Dialog(...); use BulutTheme.newSheet(...)")
        for label, pattern in FORBIDDEN.items():
            if re.search(pattern, text):
                errors.append(f"{rel}: {label} is not allowed; use BulutTheme or add {OK_MARK}")
        for match in BUILDER.finditer(text):
            args = match.group(1)
            if "," in args and "R.style.BulutDialog" not in args:
                errors.append(f"{rel}: AlertDialog.Builder with a style other than R.style.BulutDialog")

    main = (KT / "MainActivity.kt").read_text(encoding="utf-8")
    if "BulutTheme.stylePanel(" not in main:
        errors.append("MainActivity: IP/P2P add sheets do not use BulutTheme.stylePanel")
    add_menu_start = main.find("private fun showBulutAddMenu(")
    if add_menu_start < 0:
        errors.append("MainActivity: canonical add-menu composition is missing")
    else:
        add_menu_open = main.find("{", add_menu_start)
        if add_menu_open < 0:
            errors.append("MainActivity: canonical add-menu body is missing")
            add_menu = ""
        else:
            add_menu_end = kotlin_block_end(main, add_menu_open)
            add_menu = main[add_menu_start:add_menu_end]
        for renderer in ("BulutTheme.newSheet(", "BulutTheme.addItem(", "BulutTheme.addCancel(", "BulutTheme.show("):
            if renderer not in add_menu:
                errors.append("MainActivity add menu bypasses canonical BulutTheme composition: " + renderer)
        if re.search(r"Button\s*\(|styleButton\s*\(", add_menu):
            errors.append("MainActivity add menu must use BulutTheme.addItem glass rows, not Button/styleButton")
        if '"QR kodunu tara"' not in add_menu or "startQrCameraScan()" not in add_menu:
            errors.append("MainActivity add menu is missing the QR scanner action")
        if '"RTSP ile ekle"' not in add_menu or "showAddCameraIpScreen(rtspMode = true)" not in add_menu:
            errors.append("MainActivity add menu is missing the dedicated RTSP action")
        if '"PTZ kontrolü"' not in add_menu or "OnvifPtzActivity::class.java" not in add_menu:
            errors.append("MainActivity add menu is missing the ONVIF PTZ action")
    if 'setOnClickListener { showBulutAddMenu(this) }' not in main:
        errors.append("MainActivity floating + button is not connected to the canonical add menu")
    if "screen.hasWindowFocus()" in main and "val wanted = if (detailOverlay.visibility != View.VISIBLE && homeScroll.visibility == View.VISIBLE && screen.hasWindowFocus())" in main:
        errors.append("MainActivity floating + visibility must not depend on transient window focus")
    header_start = main.find("        val cameraSectionHeader =")
    header_end = main.find("        root.addView(cameraSectionHeader", header_start)
    if header_start >= 0 and header_end > header_start:
        header = main[header_start:header_end]
        if re.search(r"Color\.(?:rgb|argb)\(|textSize\s*=\s*\d+(?:\.\d+)?f|\bdp\(\s*\d+\s*\)", header):
            errors.append("MainActivity: home section header still owns raw theme values")
    if re.search(r"intArrayOf\(BulutTheme\.COLOR_ON_SURFACE_VARIANT,\s*BulutTheme\.COLOR_ON_SURFACE_VARIANT", main):
        errors.append("MainActivity: a light solid popup panel is still present")
    theme_source = (KT / "BulutTheme.kt").read_text(encoding="utf-8")
    behavior_source = (KT / "BulutUiBehavior.kt").read_text(encoding="utf-8")
    if "fun setLoading(" not in behavior_source:
        errors.append("BulutUiBehavior.kt must own connection loading state only")
    required_theme_renderers = ("fun prepareInputs(", "fun wrapSingleInput(",
                                "fun newSheet(", "fun addItem(", "fun addCancel(", "fun show(",
                                "fun stylePanel(", "fun styleMenuItem(")
    for marker in required_theme_renderers:
        if marker not in theme_source:
            errors.append("BulutTheme is missing canonical renderer/composition method: " + marker)
    prepare_match = re.search(r"fun prepareInputs\([^)]*\): View \{(.*?)\n    \}", theme_source, re.S)
    if not prepare_match or "wrapTextInputs(" in prepare_match.group(1):
        errors.append("BulutTheme.prepareInputs must style existing inputs without reparenting or mutating the form view hierarchy")
    if any(marker in behavior_source for marker in ("GradientDrawable", "setTextColor(", "setBackgroundColor(", "setTint(")):
        errors.append("BulutUiBehavior contains appearance code outside BulutTheme")
    objects = re.findall(r"(?m)^object\s+(\w+)\s*\{", theme_source)
    if objects != ["BulutTheme"]:
        errors.append("BulutTheme.kt must contain exactly one top-level object: BulutTheme")
    for legacy in ("BulutVisualSystem.kt", "BulutReferenceGlass.kt", "BulutDesignTokens.kt"):
        if (KT / legacy).exists():
            errors.append(f"legacy theme source remains: {legacy}")
    studio_files = [p for p in KT.rglob("*") if p.is_file() and "theme_studio" in p.name.lower()]
    if studio_files:
        errors.append("Theme Studio source files remain: " + ", ".join(p.name for p in studio_files))
    for protected in ("OnvifPtzActivity.kt", "RecordingLibraryActivity.kt"):
        target = KT / protected
        if target.exists() and re.search(r"\\b0x[0-9a-fA-F]{8}\\b|setTextColor\\s*\\(\\s*-1\\s*\\)", target.read_text(encoding="utf-8")):
            errors.append(f"{protected}: appearance literals bypass BulutTheme")

    # XMEye SDK connection behavior stays in its own class, but its native status
    # TextView must use the same visual token owner as every other safe UI surface.
    xmeye = KT / "XmeyeFunSdkConnection.kt"
    if xmeye.exists():
        xmeye_source = xmeye.read_text(encoding="utf-8")
        if re.search(r"Color\.(?:rgb|argb|WHITE|BLACK|TRANSPARENT)\b|textSize\s*=\s*\d+(?:\.\d+)?f", xmeye_source):
            errors.append("XmeyeFunSdkConnection.kt: status view appearance bypasses BulutTheme")
    if re.search(r"\bBulut(?:VisualSystem|ReferenceGlass)\.", main):
        errors.append("MainActivity still calls a legacy theme object instead of BulutTheme")
    # Full hard gate for every non-monitoring UI surface whose appearance is
    # meant to be owned by BulutTheme. Live-monitor/detail methods and split-view
    # grids are deliberately excluded from MainActivity scanning.
    for target in discover_safe_ui_paths():
        if raw_appearance(target.read_text(encoding="utf-8")):
            errors.append(f"{target.relative_to(KT)}: raw appearance values bypass BulutTheme")
    if raw_appearance("\n".join(main_safe_chunks(main))):
        errors.append("MainActivity: safe home/add-camera UI contains raw appearance values outside BulutTheme")

    # MainActivity mixes UI with playback and camera transport. The scanned multi-view
    # methods retain their existing stream calls and PlayerView sizing values; the gate
    # ensures only the appearance/layout literals in those methods are centralized.

    return errors


def main(argv) -> int:
    if "--update-lock" in argv:
        files = {str(p): digest(p) for p in frozen_files()}
        LOCK.write_text(json.dumps({"note": "Theme files are frozen. Re-record only on purpose.",
                                    "files": files}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Recorded {len(files)} frozen theme files in {LOCK}")
        return 0
    errors = freeze_check()
    if "--freeze" not in argv:
        if not ROOT.exists():
            errors.append("generated Android sources not found; run the patch pipeline first or use --freeze")
        else:
            errors += gate_check()
    if errors:
        print("Reference glass verification FAILED:")
        for e in errors:
            print(" - " + e)
        return 1
    print("Reference glass verification passed: one BulutTheme object and reference popups.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
