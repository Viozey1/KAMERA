#!/usr/bin/env python3
"""logo/ klasorundeki TEK jpg/png'den tum Android logo kaynaklarini uretir. Kaynak gorsel degistirilmez.

- Ana ekran ikonu: uygulama iciyle ayni arka plani silinmis logo, Bulut acik mavi zeminde.
- Acilis ve uygulama ici: arka plani silinmis seffaf kopya.
"""
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "source" / "bulutkamera-work" / "app" / "src" / "main" / "res"
SPLASH_BG = "#F8FBFF"    # ana sayfa gecisinin (beyaz -> #F2F8FF) orta tonu
SYSTEM_BAR = "#050F1D"   # ana sayfadaki durum/gezinme cubugu rengi
ICON_BG = "#EFF6FD"       # BulutTokens.bg; ayarlar ekranindaki logo zemini
HARD = 14                # bu kadar yakin renk = kesin arka plan
SOFT = 110               # golge / kenar gecisi icin ust sinir
DENSITIES = (("mdpi", 1), ("hdpi", 1.5), ("xhdpi", 2), ("xxhdpi", 3), ("xxxhdpi", 4))


def find_source():
    files = sorted(p for p in (ROOT / "logo").iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    if len(files) != 1:
        raise SystemExit(f"logo/ klasorunde tam 1 adet jpg/png olmali, bulunan: {[p.name for p in files]}")
    return files[0]


def transparent_mark(rgba):
    if rgba.getpixel((0, 0))[3] == 0:          # PNG zaten seffaf
        return rgba.crop(rgba.getchannel("A").getbbox())
    rgb = rgba.convert("RGB")
    bg = rgb.getpixel((0, 0))
    r, g, b = ImageChops.difference(rgb, Image.new("RGB", rgb.size, bg)).split()
    diff = ImageChops.lighter(ImageChops.lighter(r, g), b)
    w, h = rgb.size

    def connected(limit):
        m = diff.point(lambda v: 255 if v <= limit else 0)
        for pt in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
            if m.getpixel(pt) == 255:
                ImageDraw.floodfill(m, pt, 128)
        return m.point(lambda v: 255 if v == 128 else 0)

    outer = connected(SOFT)                    # arka plan + golge + yumusak kenar
    # Logo govdesi: dis alanin disinda kalan, en buyuk parca (golge boylece elenir)
    body = outer.point(lambda v: 0 if v else 255)
    body = body.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    best, best_n, label = None, 0, 1
    for y in range(0, h, 16):
        for x in range(0, w, 16):
            if body.getpixel((x, y)) == 255:
                ImageDraw.floodfill(body, (x, y), label)
                n = body.histogram()[label]
                if n > best_n:
                    best, best_n = label, n
                label += 1
    if best is None:
        raise SystemExit("Logo arka plandan ayrilamadi.")
    core = body.point(lambda v: 255 if v == best else 0)
    # Kenar yumusatma: maskeyi 4x buyutup bulaniklastir, sonra kucult
    big = core.resize((w * 4, h * 4), Image.Resampling.BICUBIC)
    big = big.filter(ImageFilter.GaussianBlur(4)).point(lambda v: 255 if v >= 128 else 0)
    alpha = big.resize((w, h), Image.Resampling.LANCZOS)
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out.crop(alpha.getbbox())


def splash_canvas(mark, size):
    """Android 12+ ikonu dairede gosterir: her piksel dairenin (cap = 2/3) icinde kalmali."""
    a = mark.getchannel("A").load()
    cx, cy = mark.width / 2, mark.height / 2
    radius = max(((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
                 for y in range(0, mark.height, 2) for x in range(0, mark.width, 2) if a[x, y] > 20)
    scale = min(1.0, (size / 3) * 0.65 / radius)   # asla buyutme
    small = mark.resize((round(mark.width * scale), round(mark.height * scale)), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(small, ((size - small.width) // 2, (size - small.height) // 2))
    return canvas


def square_mark(mark, size, inner, fill=None):
    """Ayarlar ekranindaki seffaf logoyu kare simgeye ortalar."""
    canvas = Image.new("RGBA", (size, size), fill if fill else (0, 0, 0, 0))
    pic = ImageOps.contain(mark, (inner, inner), Image.Resampling.LANCZOS)
    canvas.alpha_composite(pic, ((size - pic.width) // 2, (size - pic.height) // 2))
    return canvas.convert("RGB") if fill else canvas


def put(folder, name, content):
    d = RES / folder
    d.mkdir(parents=True, exist_ok=True)
    if isinstance(content, str):
        (d / name).write_text('<?xml version="1.0" encoding="utf-8"?>\n' + content, encoding="utf-8")
    else:
        content.save(d / name, optimize=True)


def main():
    source = find_source()
    with Image.open(source) as opened:
        rgba = ImageOps.exif_transpose(opened).convert("RGBA")
    mark = transparent_mark(rgba)

    put("drawable-xxxhdpi", "logo_splash.png", splash_canvas(mark, 1152))
    put("drawable-nodpi", "logo_inapp.png", mark)

    # Launcher simgesi, ayarlar ekraninin kullandigi ayni seffaf markadan uretilir.
    # Legacy ikonlar acik Bulut zeminiyle bilesir; adaptive on plan seffaf kalir.
    for density, k in DENSITIES:
        put(f"mipmap-{density}", "ic_launcher.png",
            square_mark(mark, round(48 * k), round(40 * k), ICON_BG))
        put(f"mipmap-{density}", "ic_launcher_round.png",
            square_mark(mark, round(48 * k), round(40 * k), ICON_BG))
        put(f"drawable-{density}", "ic_launcher_foreground.png",
            square_mark(mark, round(108 * k), round(72 * k)))

    adaptive = ('<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        f'    <color name="logo_icon_background">{ICON_BG}</color>\\n'
                '    <foreground android:drawable="@drawable/ic_launcher_foreground" />\n'
                '</adaptive-icon>\n')
    put("mipmap-anydpi-v26", "ic_launcher.xml", adaptive)
    put("mipmap-anydpi-v26", "ic_launcher_round.xml", adaptive)

    put("values", "bulut_theme_logo_colors.xml",
        '<resources>\n'
        f'    <color name="logo_icon_background">#{corner[0]:02X}{corner[1]:02X}{corner[2]:02X}</color>\n'
        f'    <color name="logo_splash_background">{SPLASH_BG}</color>\n'
        '</resources>\n')
    put("drawable", "logo_launch_background.xml",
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
    put("values-v31", "bulut_theme_styles.xml", styles_xml)
    put("values-night-v31", "bulut_theme_styles.xml", styles_xml)

    # Eski uretimden kalan cakisan dosyalar
    for old in ("drawable-nodpi/logo_splash.png", "drawable-nodpi/ic_launcher_foreground.png"):
        (RES / old).unlink(missing_ok=True)
    print(f"Logo uretimi tamam: {source.name}, seffaf isaret {mark.width}x{mark.height}")


if __name__ == "__main__":
    main()
