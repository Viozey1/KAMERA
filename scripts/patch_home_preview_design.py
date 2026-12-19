from pathlib import Path
import re

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
if not p.exists():
    raise SystemExit("MainActivity.kt missing before home screen patch")

s = p.read_text(encoding="utf-8")
original = s

# Remove the empty-home informational placeholder completely. It is not a
# camera-status feature; it only repeats the instruction to use the + button.
s = s.replace("    private lateinit var emptyHomeView: View\n\n", "")

s, removed = re.subn(
    r"\n\s*emptyHomeView\s*=\s*LinearLayout\(this\)\.apply\s*\{.*?\n\s*\}\n\s*screen\.addView\(emptyHomeView,\s*FrameLayout\.LayoutParams\(-1,-2,android\.view\.Gravity\.CENTER\)\)",
    "",
    s,
    count=1,
    flags=re.S,
)

s = re.sub(
    r"\n\s*if\s*\(::emptyHomeView\.isInitialized\)\s*emptyHomeView\.visibility\s*=\s*if\s*\(cameraRepository\.all\(\)\.isEmpty\(\)\)\s*View\.VISIBLE\s*else\s*View\.GONE",
    "",
    s,
    count=1,
)

if "emptyHomeView" in s:
    raise SystemExit("Home information placeholder references remain; refusing partial removal")

if s != original:
    p.write_text(s, encoding="utf-8")
    print("Removed the entire empty-home informational placeholder.")
else:
    print("Empty-home informational placeholder already absent.")
