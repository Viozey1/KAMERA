from pathlib import Path

main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = main.read_text(encoding="utf-8")

if "private fun applyBulutButtonStyle" not in s:
    anchor = "    private fun checkForAppUpdate() {"
    if anchor not in s:
        raise SystemExit("Button style insertion point missing")
    methods = r"""    private fun applyBulutButtonStyle(view: View) {
        val density = resources.displayMetrics.density
        if (view is Button) {
            view.background = GradientDrawable().apply {
                shape = GradientDrawable.RECTANGLE
                cornerRadius = 14f * density
                setColor(Color.rgb(35, 112, 220))
            }
            view.setTextColor(Color.WHITE)
            view.isAllCaps = false
            view.minHeight = (48 * density).toInt()
            view.setPadding((18 * density).toInt(), view.paddingTop, (18 * density).toInt(), view.paddingBottom)
            view.stateListAnimator = null
        }
        if (view is android.view.ViewGroup) {
            for (i in 0 until view.childCount) applyBulutButtonStyle(view.getChildAt(i))
        }
    }

    private fun installBulutButtonStyling() {
        window.decorView.viewTreeObserver.addOnGlobalLayoutListener {
            applyBulutButtonStyle(window.decorView)
        }
    }

"""
    s = s.replace(anchor, methods + anchor, 1)

if "        installBulutButtonStyling()" not in s:
    anchor = "    override fun onCreate(savedInstanceState: Bundle?) {"
    if anchor not in s:
        raise SystemExit("onCreate insertion point missing")
    s = s.replace(anchor, anchor + "\n        installBulutButtonStyling()", 1)

main.write_text(s, encoding="utf-8")
print("Applied Bulut blue rounded styling to activity buttons.")
