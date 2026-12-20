#!/usr/bin/env python3
"""Finalize all generated Android appearance through the single BulutTheme source.

Feature generators may assemble screens before this finalizer, but raw visual
values must end up in BulutTheme.kt or res/values/bulut_theme.xml. Protected
camera transport, playback behavior and PlayerView sizing logic are preserved.
"""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PIPELINE = (
    "patch_modern_ui.py",
    "patch_approved_light_ui.py",
    "patch_design_system.py",
    "patch_reference_glass_everywhere.py",
    "consolidate_bulut_theme.py",
    "patch_force_single_bulut_theme.py",
    "patch_camera_flow_theme.py",
    "patch_onvif_ptz_theme.py",
    "patch_bulut_theme_extended_tokens.py",
    "enforce_single_screen_background.py",
)

def main() -> None:
    for name in PIPELINE:
        if name == "enforce_single_screen_background.py":
            # Run this final gate after the add menu has been canonicalized below.
            continue
        script = ROOT / name
        if not script.is_file():
            raise SystemExit(f"BulutTheme pipeline is incomplete: missing {script}")
        print(f"\n=== BulutTheme finalizer: {name} ===", flush=True)
        subprocess.run([sys.executable, str(script)], check=True, cwd=Path.cwd())

    # Canonicalize the add menu only after all feature generators have run.
    # This prevents later feature patches from restoring a private Button renderer.
    main_activity = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
    if not main_activity.is_file():
        raise SystemExit(f"MainActivity source is missing: {main_activity}")
    main_source = main_activity.read_text(encoding="utf-8")
    menu_start = main_source.find("    private fun showBulutAddMenu(")
    menu_end = main_source.find("    private fun showAddCameraScreen(", menu_start)
    if menu_start < 0 or menu_end <= menu_start:
        raise SystemExit("Final BulutTheme menu composition anchors are missing")
    canonical_menu = """    private fun showBulutAddMenu(anchor: View) {
        val sheet = BulutTheme.newSheet(this, "Kamera ekle")
        BulutTheme.addItem(this, sheet, "Wi-Fi ağında kamera ara", "Aynı yerel ağa bağlı ONVIF kameraları bul") {
            discoverBtn.performClick()
        }
        BulutTheme.addItem(this, sheet, "IP ile ekle", "Yerel ağdaki IP kamerayı ekle") {
            showAddCameraIpScreen()
        }
        BulutTheme.addItem(this, sheet, "RTSP ile ekle", "RTSP adresi, portu ve yayın yoluyla ekle") {
            showAddCameraIpScreen(rtspMode = true)
        }
        BulutTheme.addItem(this, sheet, "P2P ile ekle", "Seri numarasıyla uzaktan bağlantı") {
            showAddCameraP2pScreen()
        }
        BulutTheme.addItem(this, sheet, "QR kodunu tara", "Kameranın veya kayıt cihazının QR kodunu okut; istersen galeriden seç") {
            startQrCameraScan()
        }
        BulutTheme.addItem(this, sheet, "PTZ kontrolü", "ONVIF destekli hareketli kamerayı yönet") {
            startActivity(Intent(this, OnvifPtzActivity::class.java).apply {
                putExtra("host", hostInput.text.toString().trim())
                putExtra("port", "80")
                putExtra("username", userInput.text.toString().trim())
                putExtra("password", passInput.text.toString())
            })
        }
        BulutTheme.addCancel(this, sheet, "Vazgeç")
        BulutTheme.show(this, sheet)
    }

"""
    main_source = main_source[:menu_start] + canonical_menu + main_source[menu_end:]
    # Keep the floating + action visible on the home screen; window-focus is
    # transient during first layout and must not hide the only add-camera entry point.
    old_fab_visibility = 'val wanted = if (detailOverlay.visibility != View.VISIBLE && homeScroll.visibility == View.VISIBLE && screen.hasWindowFocus()) View.VISIBLE else View.GONE'
    new_fab_visibility = 'val wanted = if (detailOverlay.visibility != View.VISIBLE && homeScroll.visibility == View.VISIBLE) View.VISIBLE else View.GONE'
    if old_fab_visibility in main_source:
        main_source = main_source.replace(old_fab_visibility, new_fab_visibility, 1)
    elif new_fab_visibility not in main_source:
        raise SystemExit("Final BulutTheme menu: floating + visibility rule anchor missing")
    if 'setOnClickListener { showBulutAddMenu(this) }' not in main_source:
        raise SystemExit("Final BulutTheme menu: floating + button is not connected to canonical menu")
    main_activity.write_text(main_source, encoding="utf-8")
    print("Final add-menu composition includes Wi-Fi, IP, P2P and QR; floating + remains visible on home.", flush=True)

    # Apply the final full-screen background pass after canonicalizing the menu,
    # so it never has to interpret or rewrite a legacy local menu renderer.
    background_gate = ROOT / "enforce_single_screen_background.py"
    if not background_gate.is_file():
        raise SystemExit(f"BulutTheme pipeline is incomplete: missing {background_gate}")
    print("\\n=== BulutTheme finalizer: enforce_single_screen_background.py ===", flush=True)
    subprocess.run([sys.executable, str(background_gate)], check=True, cwd=Path.cwd())

    # Keep camera-add form preparation non-mutating. Reparenting EditTexts into
    # dynamically-created TextInputLayouts during Dialog construction caused both
    # IP and P2P forms to fail before the Dialog became visible on some devices.
    # styleTree already styles EditText directly through the canonical BulutTheme.
    theme_path = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/BulutTheme.kt")
    theme_source = theme_path.read_text(encoding="utf-8")
    prepare_old = """    fun prepareInputs(activity: Activity, root: View): View {
        wrapTextInputs(activity, root)
        styleTree(activity, root)
        return root
    }"""
    prepare_new = """    fun prepareInputs(activity: Activity, root: View): View {
        // Do not mutate/reparent the view hierarchy while a camera form Dialog is being built.
        styleTree(activity, root)
        return root
    }"""
    if prepare_old in theme_source:
        theme_source = theme_source.replace(prepare_old, prepare_new, 1)
    elif prepare_new not in theme_source:
        raise SystemExit("BulutTheme safe input preparation anchor missing; refusing unsafe build")
    theme_path.write_text(theme_source, encoding="utf-8")

    # RTSP uses the same validated IP form, with a distinct title; keep the
    # existing profile/transport implementation unchanged.
    ip_signature = '    private fun showAddCameraIpScreen(initialHost: String = "") {'
    ip_signature_new = '    private fun showAddCameraIpScreen(initialHost: String = "", rtspMode: Boolean = false) {'
    if ip_signature in main_source:
        main_source = main_source.replace(ip_signature, ip_signature_new, 1)
        main_source = main_source.replace('text="IP kamera ekle";', 'text=if (rtspMode) "RTSP kamera ekle" else "IP kamera ekle";', 1)
        main_activity.write_text(main_source, encoding="utf-8")
    elif ip_signature_new not in main_source:
        raise SystemExit("IP/RTSP form signature anchor missing; refusing build")

    # Last-resort normalization after EVERY appearance generator has run.
    # Build escape markers from character codes to avoid Python/regex escaping bugs.
    theme = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/BulutTheme.kt")
    if not theme.is_file():
        raise SystemExit(f"Canonical BulutTheme Kotlin file is missing: {theme}")
    slash_n = chr(92) + "n"
    crlf = chr(13) + chr(10)
    lf = chr(10)
    source = theme.read_text(encoding="utf-8")
    repaired = []
    for line in source.splitlines(keepends=True):
        if line.lstrip().startswith("const val "):
            ending = crlf if line.endswith(crlf) else lf if line.endswith(lf) else ""
            body = line[:-len(ending)] if ending else line
            if body.endswith(slash_n):
                body = body[:-len(slash_n)]
            line = body + ending
        repaired.append(line)
    source = "".join(repaired)
    bad = [n for n, line in enumerate(source.splitlines(), 1)
           if line.lstrip().startswith("const val ")
           and line.rstrip(crlf + lf).endswith(slash_n)]
    if bad:
        raise SystemExit("Final BulutTheme normalization failed; literal backslash-n remains on lines: " + ", ".join(map(str, bad)))
    theme.write_text(source, encoding="utf-8")
    print("Final BulutTheme Kotlin newline normalization passed.", flush=True)
    print("\\nBulutTheme finalization completed. Run audit_design_system.py and verify_reference_glass.py next.")

if __name__ == "__main__":
    main()
