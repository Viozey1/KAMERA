#!/usr/bin/env python3
"""Produce the Android logo resources solely from the approved logo/logo.jpg.

The original artwork, colors, background and shadow are preserved. Only
proportional resizing and padding for Android's icon masks are allowed.
"""
from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "source/bulutkamera-work/app/src/main/res"
SOURCE = ROOT / "logo/logo.jpg"
# Matches the original JPEG's corner color; no replacement theme color.
ICON_BG = SPLASH_BG = "#F7FBFE"
SYSTEM_BAR = "#050F1D"
DENSITIES = (("mdpi", 1), ("hdpi", 1.5), ("xhdpi", 2), ("xxhdpi", 3), ("xxxhdpi", 4))


def find_source():
    files = sorted(p for p in SOURCE.parent.iterdir()
                   if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    if files != [SOURCE]:
        raise SystemExit("The only approved logo source must be logo/logo.jpg")
    return SOURCE


def load_original():
    with Image.open(find_source()) as opened:
        return ImageOps.exif_transpose(opened).convert("RGB")


def square_original(original, size, inner):
    """Keep all image content, including its background and shadow."""
    canvas = Image.new("RGB", (size, size), ICON_BG)
    pic = ImageOps.contain(original, (inner, inner), Image.Resampling.LANCZOS)
    canvas.paste(pic, ((size - pic.width) // 2, (size - pic.height) // 2))
    return canvas


def expected_images():
    original = load_original()
    # 656 px of the original 1024px JPEG in the 1152px splash canvas
    # keeps the visible cloud about 482px wide (the user's previous size).
    yield "drawable-xxxhdpi/logo_splash.png", square_original(original, 1152, 656)
    yield "drawable-nodpi/logo_inapp.png", original.copy()
    for density, k in DENSITIES:
        icon = square_original(original, round(48 * k), round(48 * k))
        yield f"mipmap-{density}/ic_launcher.png", icon
        yield f"mipmap-{density}/ic_launcher_round.png", icon.copy()
        # 84dp of the original in the 108dp adaptive canvas fits its
        # actual artwork inside Android's 66dp diameter safe zone.
        yield f"drawable-{density}/ic_launcher_foreground.png", square_original(
            original, round(108 * k), round(84 * k))


def expected_xml():
    adaptive = ('<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
                '    <background android:drawable="@color/logo_icon_background" />\n'
                '    <foreground android:drawable="@drawable/ic_launcher_foreground" />\n'
                '</adaptive-icon>\n')
    yield "mipmap-anydpi-v26/ic_launcher.xml", adaptive
    yield "mipmap-anydpi-v26/ic_launcher_round.xml", adaptive
    yield "values/bulut_theme_logo_colors.xml", (
        '<resources>\n'
        f'    <color name="logo_icon_background">{ICON_BG}</color>\n'
        f'    <color name="logo_splash_background">{SPLASH_BG}</color>\n'
        '</resources>\n')
    yield "drawable/logo_launch_background.xml", (
        '<layer-list xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <item android:drawable="@color/logo_splash_background" />\n'
        '    <item><bitmap android:src="@drawable/logo_splash" android:gravity="center" /></item>\n'
        '</layer-list>\n')
    styles_xml = (
        '<resources>\n'
        '    <style name="AppTheme" parent="@style/NormalAppTheme">\n'
        '        <item name="android:windowBackground">@color/logo_splash_background</item>\n'
        '        <item name="android:windowSplashScreenBackground">@color/logo_splash_background</item>\n'
        '        <item name="android:windowSplashScreenAnimatedIcon">@drawable/logo_splash</item>\n'
        '        <item name="android:forceDarkAllowed">false</item>\n'
        '        <item name="android:isLightTheme">false</item>\n'
        f'        <item name="android:statusBarColor">{SYSTEM_BAR}</item>\n'
        f'        <item name="android:navigationBarColor">{SYSTEM_BAR}</item>\n'
        '    </style>\n'
        '</resources>\n')
    yield "values-v31/bulut_theme_styles.xml", styles_xml
    yield "values-night-v31/bulut_theme_styles.xml", styles_xml


def main():
    for relative, im in expected_images():
        path = RES / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        im.save(path, optimize=True)
    for relative, xml in expected_xml():
        path = RES / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('<?xml version="1.0" encoding="utf-8"?>\n' + xml, encoding="utf-8")
    for old in ("drawable-nodpi/logo_splash.png", "drawable-nodpi/ic_launcher_foreground.png"):
        (RES / old).unlink(missing_ok=True)
    print("Logo assets generated from the unchanged logo/logo.jpg")


if __name__ == "__main__":
    main()
