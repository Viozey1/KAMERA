#!/usr/bin/env python3
from pathlib import Path

main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = main.read_text(encoding="utf-8")
MARKER = "CAMERA_VIEWER_ASPECT_RATIO_FIX_V1"
if MARKER in s:
    raise SystemExit("Camera viewer sizing fix already applied")

old_viewer = '''        detailViewer=FrameLayout(this).apply {
            background=GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.rgb(42,139,208),Color.rgb(18,84,158),Color.rgb(4,27,67)))
            clipToOutline=true
        }'''
new_viewer = '''        detailViewer=object : FrameLayout(this) {
            override fun onMeasure(widthMeasureSpec:Int, heightMeasureSpec:Int) {
                val measuredWidth = View.MeasureSpec.getSize(widthMeasureSpec)
                if (!detailFullscreen && parent === detailBody && measuredWidth > 0) {
                    // Keep the normal playback window at a true 16:9 ratio.
                    // Fullscreen measurement is left to the screen-sized parent.
                    val targetHeight = (measuredWidth * 9f / 16f).toInt()
                    super.onMeasure(
                        widthMeasureSpec,
                        View.MeasureSpec.makeMeasureSpec(targetHeight, View.MeasureSpec.EXACTLY)
                    )
                } else {
                    super.onMeasure(widthMeasureSpec, heightMeasureSpec)
                }
            }
        }.apply {
            background=GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.rgb(42,139,208),Color.rgb(18,84,158),Color.rgb(4,27,67)))
            clipToOutline=true
        }'''
if old_viewer not in s:
    raise SystemExit("Camera viewer FrameLayout anchor missing")
s = s.replace(old_viewer, new_viewer, 1)

old_height = '''        val viewerHeight = maxOf(dp(190), minOf((resources.displayMetrics.heightPixels*0.48f).toInt(),
            (resources.displayMetrics.widthPixels-dp(36))*10/16))
        body.addView(detailViewer,LinearLayout.LayoutParams(-1,viewerHeight).apply { bottomMargin=dp(18) })'''
new_height = '''        // Height is measured by detailViewer itself from its actual available width.
        // This avoids stale screen-metric dimensions after rotation or fullscreen exit.
        body.addView(detailViewer,LinearLayout.LayoutParams(-1,ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            bottomMargin=dp(18)
        })'''
if old_height not in s:
    raise SystemExit("Camera viewer fixed-height calculation anchor missing")
s = s.replace(old_height, new_height, 1)

old_restore = '''            detailBody.addView(detailViewer, 1, LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f
            ).apply { bottomMargin = dp(10) })'''
new_restore = '''            detailBody.addView(detailViewer, 1, LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { bottomMargin = dp(18) })'''
if old_restore not in s:
    raise SystemExit("Fullscreen viewer restore layout anchor missing")
s = s.replace(old_restore, new_restore, 1)

# Explicitly preserve aspect ratio in every individual camera tile, for both IP and P2P.
old_tile = '''            }).apply {
                useController = false
                layoutParams = android.widget.FrameLayout.LayoutParams('''
new_tile = '''            }).apply {
                useController = false
                resizeMode = androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FIT
                layoutParams = android.widget.FrameLayout.LayoutParams('''
if old_tile not in s:
    raise SystemExit("Per-channel PlayerView sizing anchor missing")
s = s.replace(old_tile, new_tile, 1)

# The single-camera player must also stay FIT even when the user enters via another flow.
old_player = '''        playerView = PlayerView(this).apply {
            useController = false
            layoutParams = LinearLayout.LayoutParams('''
new_player = '''        playerView = PlayerView(this).apply {
            useController = false
            resizeMode = androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FIT
            layoutParams = LinearLayout.LayoutParams('''
if old_player not in s:
    raise SystemExit("Single-camera PlayerView initialization anchor missing")
s = s.replace(old_player, new_player, 1)

s += "\n// " + MARKER + "\n"
main.write_text(s, encoding="utf-8")
print("Restored true 16:9 camera viewer sizing and FIT scaling; fullscreen exit no longer stretches the viewer.")
