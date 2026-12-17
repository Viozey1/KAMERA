from pathlib import Path

main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = main.read_text(encoding="utf-8")
marker = "        setContentView(screen)"
if "Bulut Kamera splash overlay" in s:
    print("Splash screen patch already present.")
else:
    if s.count(marker) != 1:
        raise SystemExit(f"Expected exactly one setContentView(screen), found {s.count(marker)}")
    splash = r"""        // Bulut Kamera splash overlay: full blue screen, centered app mark, 500 ms fade.
        val splashStatusBarColor = window.statusBarColor
        val splashNavigationBarColor = window.navigationBarColor
        val splashBlue = Color.rgb(35, 112, 220)
        window.statusBarColor = splashBlue
        window.navigationBarColor = splashBlue
        val splashOverlay = FrameLayout(this).apply {
            setBackgroundColor(splashBlue)
            elevation = 1000f
        }
        val splashIconSize = (176 * resources.displayMetrics.density).toInt()
        val splashIcon = android.widget.ImageView(this).apply {
            setImageResource(R.drawable.ic_launcher)
            scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
            contentDescription = "Bulut Kamera"
        }
        splashOverlay.addView(
            splashIcon,
            FrameLayout.LayoutParams(splashIconSize, splashIconSize, android.view.Gravity.CENTER)
        )
        screen.addView(splashOverlay, FrameLayout.LayoutParams(-1, -1))
        setContentView(screen)
        splashOverlay.post {
            splashOverlay.animate()
                .alpha(0f)
                .setDuration(500L)
                .withEndAction {
                    screen.removeView(splashOverlay)
                    window.statusBarColor = splashStatusBarColor
                    window.navigationBarColor = splashNavigationBarColor
                }
                .start()
        }"""
    s = s.replace(marker, splash, 1)
    main.write_text(s, encoding="utf-8")
    print("Splash overlay inserted into MainActivity.")
