from pathlib import Path
p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = p.read_text(encoding="utf-8")
marker = "SETTINGS_VERSION_LABEL_ONLY_V1"
if marker in s:
    print("Settings version label already patched.")
    raise SystemExit(0)
old = 'text = "Uygulama  •  Bulut Kamera"; textSize = 13f; setTextColor(Color.rgb(215,237,255))'
new = 'text = "Sürüm: " + packageManager.getPackageInfo(packageName, 0).versionName.orEmpty(); textSize = 13f; setTextColor(Color.rgb(215,237,255))'
if old not in s:
    raise SystemExit("Settings footer label anchor not found; refusing to modify another screen.")
s = s.replace(old, new, 1)
s += "\n// " + marker + "\n"
p.write_text(s, encoding="utf-8")
print("Replaced only the Settings footer app title with the installed version name.")
