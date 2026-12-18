# Bulut Kamera launcher icon lock

Approved launcher artwork: `assets/bulut_kamera_app_icon.svg`

SHA-256: `0a0a8c7714a48d23885f1033c7302b6fbffa1c1617865a66e27c3b11c3207810`

The approved design keeps the rounded blue outer frame at full size and uses a smaller, centered white cloud-camera mark. The outer blue frame must not be inset, scaled down, or cropped.

The Android build converts this pinned SVG to the launcher drawable and installs it for both legacy and adaptive launcher icons. `scripts/patch_app_icon.py` verifies the exact SHA-256 and stops the build if the approved artwork changes.

Any future launcher-logo change requires the app owner's explicit approval and a deliberate update to the pinned hash. Camera/P2P, XMEye, QR, splash artwork, and other app behavior are outside this icon lock.
