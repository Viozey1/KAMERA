from pathlib import Path

main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = main.read_text(encoding="utf-8")

# Keep this change isolated to the saved-camera detail fullscreen behavior.
field_anchor = "    private lateinit var detailViewer: FrameLayout"
if "private var detailPreviousRequestedOrientation" not in s:
    if field_anchor not in s:
        raise SystemExit("Camera detail viewer field anchor missing")
    s = s.replace(
        field_anchor,
        field_anchor + """
    private lateinit var detailBody: LinearLayout
    private var detailPreviousRequestedOrientation: Int? = null
    private var detailPreviousSystemUiVisibility: Int? = null""",
        1
    )

build_start = s.index("    private fun buildCameraDetailOverlay(")
build_end = s.index("    private fun setDetailFullscreen(", build_start)
build = s[build_start:build_end]
old_body = "        val body=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(dp(18),dp(12),dp(18),dp(12)) }"
new_body = "        val body=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(dp(18),dp(12),dp(18),dp(12)) }\n        detailBody=body"
if old_body in build:
    build = build.replace(old_body, new_body, 1)
elif "detailBody=body" not in build:
    raise SystemExit("Camera detail body declaration missing")

detail_attach = "detailOverlay.addView(body,FrameLayout.LayoutParams(-1,-1))"
if detail_attach not in build:
    raise SystemExit("Camera detail body attachment missing")
# The overlay is a full-screen surface: assign its background exactly once
# through BulutTheme when constructing it, never during fullscreen transitions.
if "BulutTheme.withScreenBackground(this, detailOverlay)" not in build:
    build = build.replace(
        detail_attach,
        "BulutTheme.withScreenBackground(this, detailOverlay)\\n        " + detail_attach,
        1,
    )
s = s[:build_start] + build + s[build_end:]

start = s.index("    private fun setDetailFullscreen(")
end = s.index("    private fun closeCameraDetail()", start)
new_method = '''    private fun setDetailFullscreen(enabled:Boolean, showControls:Boolean=false) {
        val entering = enabled && !detailFullscreen
        val exiting = !enabled && detailFullscreen

        if (entering) {
            detailPreviousRequestedOrientation = requestedOrientation
            detailPreviousSystemUiVisibility = window.decorView.systemUiVisibility
            requestedOrientation = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE
            window.decorView.systemUiVisibility = (
                View.SYSTEM_UI_FLAG_FULLSCREEN or
                View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or
                View.SYSTEM_UI_FLAG_LAYOUT_STABLE or
                View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or
                View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
            )
        } else if (exiting) {
            requestedOrientation = detailPreviousRequestedOrientation
                ?: android.content.pm.ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
            detailPreviousRequestedOrientation = null
            window.decorView.systemUiVisibility = detailPreviousSystemUiVisibility ?: View.SYSTEM_UI_FLAG_VISIBLE
            detailPreviousSystemUiVisibility = null
        }

        detailFullscreen=enabled
        detailFullscreenControlsVisible=enabled && showControls
        if(!::detailHeader.isInitialized) return

        val density = resources.displayMetrics.density
        fun dp(value:Int) = (value * density).toInt()

        // In fullscreen, detach the viewer from the weighted details column and
        // attach it directly to the screen-sized overlay. This guarantees that
        // the video surface is measured against the full landscape display.
        if (enabled && detailViewer.parent === detailBody) {
            detailBody.removeView(detailViewer)
            detailOverlay.addView(detailViewer, FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            ))
        } else if (!enabled && detailViewer.parent === detailOverlay) {
            detailOverlay.removeView(detailViewer)
            detailBody.addView(detailViewer, 1, LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f
            ).apply { bottomMargin = dp(10) })
        }

        if(!enabled) {
            detailHeader.visibility=View.VISIBLE
            detailControls.visibility=View.VISIBLE
            detailInfo.visibility=View.VISIBLE
            statusView.visibility=View.VISIBLE
            connectBtn.visibility=View.VISIBLE
            detailBody.setPadding(dp(18),dp(12),dp(18),dp(12))
            detailExpandButton.text="⛶"
        } else {
            val visible=if(showControls) View.VISIBLE else View.GONE
            detailHeader.visibility=visible
            detailControls.visibility=visible
            detailInfo.visibility=View.GONE
            statusView.visibility=visible
            connectBtn.visibility=View.GONE
            detailBody.setPadding(0,0,0,0)
            // Keep the recorder's existing rowCount/columnCount: four feeds remain four equal cells.
            detailExpandButton.text="×"
        }
        detailViewer.requestLayout()
        playerView.requestLayout()
        multiCameraGrid.requestLayout()
    }

'''
s = s[:start] + new_method + s[end:]
main.write_text(s, encoding="utf-8")
print("Fullscreen camera viewer now switches to landscape and restores the previous orientation on exit.")
