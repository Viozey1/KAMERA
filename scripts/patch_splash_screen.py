from pathlib import Path

base = Path("source/bulutkamera-work/app/src/main")
drawable = base / "res/drawable"
drawable.mkdir(parents=True, exist_ok=True)
logo = """<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="512dp"
    android:height="512dp"
    android:viewportWidth="512"
    android:viewportHeight="512">
    <path
        android:fillColor="#A8E5FF"
        android:strokeColor="#075ED8"
        android:strokeWidth="12"
        android:strokeLineJoin="round"
        android:pathData="M130,358 C80,358 40,318 40,268 C40,218 78,178 128,176 C145,116 198,78 256,78 C320,78 370,122 385,180 C435,180 472,220 472,269 C472,319 432,358 382,358 Z" />
    <path
        android:fillColor="#075ED8"
        android:pathData="M170,198 L214,198 L232,174 L280,174 L298,198 L342,198 C359,198 372,211 372,228 L372,310 C372,327 359,340 342,340 L170,340 C153,340 140,327 140,310 L140,228 C140,211 153,198 170,198 Z" />
    <path
        android:fillColor="#DDF7FF"
        android:pathData="M256,218 A66,66 0,1 0,256 350 A66,66 0,1 0,256 218 Z" />
    <path
        android:fillColor="#1685E8"
        android:pathData="M256,234 A50,50 0,1 0,256 334 A50,50 0,1 0,256 234 Z" />
    <path
        android:fillColor="#DDF7FF"
        android:pathData="M322,220 L344,220 C352,220 358,226 358,234 C358,242 352,248 344,248 L322,248 C314,248 308,242 308,234 C308,226 314,220 322,220 Z" />
</vector>
"""
(drawable / "bulut_splash_logo.xml").write_text(logo, encoding="utf-8")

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
            setImageResource(R.drawable.bulut_splash_logo)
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
