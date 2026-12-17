from pathlib import Path

ROOT = Path("source/bulutkamera-work")
MAIN = ROOT / "app/src/main/java/com/bulut/kamera/MainActivity.kt"
LAYOUT = ROOT / "app/src/main/res/layout/p2p_texture_player_view.xml"

s = MAIN.read_text(encoding="utf-8")

marker = """            val tilePlayerView = PlayerView(this).apply {
                useController = false
                layoutParams = android.widget.FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, tileHeight
                )
            }"""
replacement = """            val tilePlayerView = (if (p2p) {
                layoutInflater.inflate(R.layout.p2p_texture_player_view, null) as PlayerView
            } else {
                PlayerView(this)
            }).apply {
                useController = false
                layoutParams = android.widget.FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, tileHeight
                )
            }"""

if "R.layout.p2p_texture_player_view" not in s:
    count = s.count(marker)
    if count != 1:
        raise SystemExit(f"Expected exactly one Dahua channel-grid PlayerView block, found {count}; no changes made.")
    s = s.replace(marker, replacement, 1)

# Fill the P2P preview frame without stretching: crop only the excess edges.
detail_anchor = '        detailTypeValue.text=if(profile.isP2p) "P2P" else "IP"'
detail_replacement = detail_anchor + """
        playerView.resizeMode = if (profile.isP2p)
            androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_ZOOM
        else androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FIT"""
if "playerView.resizeMode = if (profile.isP2p)" not in s:
    if s.count(detail_anchor) != 1:
        raise SystemExit("Expected one camera detail type assignment; no changes made.")
    s = s.replace(detail_anchor, detail_replacement, 1)

LAYOUT.parent.mkdir(parents=True, exist_ok=True)
LAYOUT.write_text("""<?xml version="1.0" encoding="utf-8"?>
<androidx.media3.ui.PlayerView xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    app:surface_type="texture_view"
    app:resize_mode="zoom"
    app:use_controller="false" />
""", encoding="utf-8")

MAIN.write_text(s, encoding="utf-8")
print("P2P Dahua channel tiles now use a real Media3 TextureView; IP playback is unchanged.")
