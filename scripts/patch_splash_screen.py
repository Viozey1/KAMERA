from pathlib import Path
import hashlib
import cairosvg

EXPECTED_SHA256 = "098400a5635834516efc724bb1a685cd65d8e23fd9060ef2a8647962a5fbc1c9"
base = Path("source/bulutkamera-work/app/src/main")
source = Path("assets/bulut_kamera_splash.svg")
if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != EXPECTED_SHA256:
    raise SystemExit("LOGO LOCK: splash logo differs from the approved launcher logo.")
drawable = base / "res/drawable-nodpi"
drawable.mkdir(parents=True, exist_ok=True)
# Transparent, high-resolution cloud-camera symbol only; no outer app tile.
cairosvg.svg2png(url=str(source), write_to=str(drawable / "bulut_splash_logo.png"),
                 output_width=1024, output_height=1024)

main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = main.read_text(encoding="utf-8")
marker = "        setContentView(screen)"
if "Bulut Kamera splash overlay" in s:
    print("Splash screen patch already present.")
else:
    if s.count(marker) != 1:
        raise SystemExit(f"Expected exactly one setContentView(screen), found {s.count(marker)}")
    splash = r"""        // Bulut Kamera splash overlay: full theme-blue screen, centered locked cloud-camera mark.
        val splashStatusBarColor = window.statusBarColor
        val splashNavigationBarColor = window.navigationBarColor
        val splashBlue = Color.rgb(35, 112, 220)
        window.statusBarColor = splashBlue
        window.navigationBarColor = splashBlue
        val splashOverlay = FrameLayout(this).apply {
            setBackgroundColor(splashBlue)
            elevation = 1000f
        }
        val splashIconSize = (220 * resources.displayMetrics.density).toInt()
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
    print("Installed centered locked cloud-camera splash logo on a full theme-blue background.")
