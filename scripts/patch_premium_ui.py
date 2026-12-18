from pathlib import Path

base = Path("source/bulutkamera-work/app/src/main")
main = base / "java/com/bulut/kamera/MainActivity.kt"
s = main.read_text(encoding="utf-8")

old_style = """cornerRadius = 20f * density
                setColor(Color.argb(38,255,255,255))
                setStroke(density.toInt().coerceAtLeast(1), Color.argb(100,255,255,255))"""
new_style = """cornerRadius = 13f * density
                setColor(Color.rgb(18, 101, 197))
                setStroke((1 * density).toInt().coerceAtLeast(1), Color.rgb(67, 165, 238))"""

if old_style not in s:
    # Fail safely rather than changing unrelated UI code.
    raise SystemExit("Premium UI: expected shared button style was not found; no source changes made.")

s = s.replace(old_style, new_style, 1)
main.write_text(s, encoding="utf-8")
print("Applied compact premium-blue button styling; existing layout and click handlers preserved.")
