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
new_body = "        detailBody=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(dp(18),dp(12),dp(18),dp(12)) }"
if old_body in build:
    build = build.replace(old_body, new_body, 1)
elif "detailBody=LinearLayout(this)" not in build:
    raise SystemExit("Camera detail body declaration missing")

build = build.replace("body.addView(", "detailBody.addView(")
build = build.replace("detailOverlay.addView(body,FrameLayout.LayoutParams(-1,-1))",
                      "detailOverlay.addView(detailBody,FrameLayout.LayoutParams(-1,-1))")
if "detailOverlay.addView(detailBody" not in build:
    raise SystemExit("Camera detail body attachment missing")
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
        val viewerParams = detailViewer.layoutParams as? LinearLayout.LayoutParams

        if(!enabled) {
            detailHeader.visibility=View.VISIBLE
            detailControls.visibility=View.VISIBLE
            detailInfo.visibility=View.VISIBLE
            statusView.visibility=View.VISIBLE
            connectBtn.visibility=View.VISIBLE
            detailBody.setPadding(dp(18),dp(12),dp(18),dp(12))
            viewerParams?.let { it.bottomMargin=dp(10); detailViewer.layoutParams=it }
            detailOverlay.setBackground(GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.rgb(11,62,145),Color.rgb(18,101,197),Color.rgb(67,165,238))))
            detailExpandButton.text="⛶"
        } else {
            val visible=if(showControls) View.VISIBLE else View.GONE
            detailHeader.visibility=visible
            detailControls.visibility=visible
            detailInfo.visibility=View.GONE
            statusView.visibility=visible
            connectBtn.visibility=View.GONE
            detailBody.setPadding(0,0,0,0)
            viewerParams?.let { it.bottomMargin=0; detailViewer.layoutParams=it }
            // Keep the recorder's existing rowCount/columnCount: four feeds remain four equal cells.
            detailOverlay.setBackgroundColor(Color.BLACK)
            detailExpandButton.text="×"
        }
    }

'''
s = s[:start] + new_method + s[end:]
main.write_text(s, encoding="utf-8")
print("Fullscreen camera viewer now switches to landscape and restores the previous orientation on exit.")
