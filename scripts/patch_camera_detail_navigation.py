#!/usr/bin/env python3
from pathlib import Path

main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = main.read_text(encoding="utf-8")
MARKER = "CAMERA_DETAIL_NAVIGATION_ACCESS_V1"

if MARKER in s:
    print("Camera detail navigation fix already applied.")
    raise SystemExit(0)

old_select = """        fun selectNav(home:Boolean) {
            homeNav.background="""
new_select = """        fun selectNav(home:Boolean) {
            // Navigation is global: leave the camera detail screen before switching tabs.
            if (::detailOverlay.isInitialized && detailOverlay.visibility == View.VISIBLE) {
                closeCameraDetail()
            }
            homeNav.background="""
if old_select not in s:
    raise SystemExit("Navigation tab callback anchor not found")
s = s.replace(old_select, new_select, 1)

old_open = """        detailOverlay.visibility=View.VISIBLE
        detailLiveHandler.removeCallbacks(detailLivePoll)"""
new_open = """        detailOverlay.visibility=View.VISIBLE
        // The detail overlay is added after the home screen; keep the global
        // bottom navigation above it so its controls remain reachable.
        if (::mainNavBar.isInitialized) mainNavBar.bringToFront()
        detailLiveHandler.removeCallbacks(detailLivePoll)"""
if old_open not in s:
    raise SystemExit("Saved-camera detail opening anchor not found")
s = s.replace(old_open, new_open, 1)

s += "\n// " + MARKER + "\n"
main.write_text(s, encoding="utf-8")
print("Kept the bottom navigation above camera details and made Home/Settings close the detail before switching.")
