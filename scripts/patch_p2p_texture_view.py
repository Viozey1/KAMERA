from pathlib import Path

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = p.read_text()

# Only the Dahua channel-grid PlayerView is changed. IP and other player views
# keep their existing SurfaceView behavior.
marker = """            val tilePlayerView = PlayerView(this).apply {
                useController = false
                layoutParams = android.widget.FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, tileHeight
                )
            }"""
replacement = """            val tilePlayerView = PlayerView(this).apply {
                useController = false
                if (p2p) setSurfaceType(PlayerView.SURFACE_TYPE_TEXTURE_VIEW)
                layoutParams = android.widget.FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, tileHeight
                )
            }"""

count = s.count(marker)
if count != 1:
    raise SystemExit(f"Expected exactly one Dahua channel-grid PlayerView block, found {count}; no changes made.")

s = s.replace(marker, replacement, 1)
p.write_text(s)
print("P2P-only TextureView target applied; IP playback unchanged.")
