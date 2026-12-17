from pathlib import Path
p = Path("source/bulutkamera-work/app/src/main/res/values-v31/bulut_splash.xml")
s = p.read_text(encoding="utf-8")
s = s.replace('<item name="android:postSplashScreenTheme">@style/Theme.Material3.DayNight.NoActionBar</item>', '')
p.write_text(s, encoding="utf-8")
print("Removed the unsupported platform postSplashScreenTheme attribute.")
