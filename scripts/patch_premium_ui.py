from pathlib import Path
import re

base = Path("source/bulutkamera-work/app/src/main")
main = base / "java/com/bulut/kamera/MainActivity.kt"
s = main.read_text(encoding="utf-8")

# Final visual pass: keep all existing view positions and click handlers.
# Only refine the shared button surface; camera/QR/P2P/XMEye logic is untouched.
old_style = """cornerRadius = 20f * density
                setColor(Color.argb(38,255,255,255))
                setStroke(density.toInt().coerceAtLeast(1), Color.argb(100,255,255,255))"""
s2, n = s.replace(old_style, replacement, 1), 1 if old_style in s else 0

replacement = """cornerRadius = 13f * density
                setColor(Color.rgb(18, 101, 197))
                setStroke((1 * density).toInt().coerceAtLeast(1), Color.rgb(67, 165, 238))"""
s2, n = re.subn(pattern, replacement, s, count=1)
if n != 1:
    raise SystemExit("Premium UI: shared button style anchor not found; refusing a blind edit.")

# Maintain readable, compact controls without changing dimensions or listeners.
if "view.setTextColor(Color.WHITE)" not in s2:
    raise SystemExit("Premium UI: expected button text color hook missing.")
main.write_text(s2, encoding="utf-8")

bubble = base / "res/drawable/bulut_bubble.xml"
if bubble.exists():
    bubble.write_text("""<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#1265C5"/>
    <stroke android:width="1dp" android:color="#43A5EE"/>
    <corners android:radius="13dp"/>
</shape>
""", encoding="utf-8")

print("Applied compact blue button styling; layout and click behavior preserved.")
