from pathlib import Path
import hashlib
import cairosvg

EXPECTED_GIT_BLOB_SHA = "63014ef1e38d0f49f2b7df3eac856e3c18ad40ac"
base = Path("source/bulutkamera-work/app/src/main")
source = Path("assets/bulut_kamera_splash.svg")
if not source.is_file():
    raise SystemExit("LOGO LOCK: approved splash SVG is missing.")
data = source.read_bytes()
actual_git_sha = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\\0" + data).hexdigest()
if actual_git_sha != EXPECTED_GIT_BLOB_SHA:
    raise SystemExit("LOGO LOCK: approved splash artwork changed without approval.")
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
