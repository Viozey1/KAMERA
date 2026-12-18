# Bulut Kamera launcher icon lock

Approved launcher artwork is pinned in the repository:
- Full app icon PNG: `assets/bulut_kamera_app_icon.png` (Git blob SHA-1: `5b4f25d10cfdd6cce80aeac84ebe2017403c6f3e`)
- Editable vector master: `assets/bulut_kamera_app_icon.svg` (SHA-256: `0a0a8c7714a48d23885f1033c7302b6fbffa1c1617865a66e27c3b11c3207810`)

The approved design keeps the rounded blue outer frame at full size and uses a smaller, centered white cloud-camera mark. The outer blue frame must not be inset, scaled down, or cropped.

The Android build verifies the exact PNG Git blob hash before installing it as both `android:icon` and `android:roundIcon`. Any change to the pinned artwork stops the build until the owner explicitly approves a new lock.

The Android 12+ system splash and the in-app opening screen use only the white cloud-camera vector on a solid Bulut Kamera theme-blue background; they do not use the Android robot or the full blue-square launcher tile.

Any future logo change requires the app owner's explicit approval. Camera/P2P, XMEye, QR, splash timing, and other app behavior are outside the launcher-icon lock.
