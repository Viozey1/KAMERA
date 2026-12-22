#!/usr/bin/env python3
"""
Tek fotograftan uygulama simgesi + acilis (splash) logosu uretir; eskilerini siler.

Kullanim (repo kokunden):
  python3 scripts/apply_logo.py [--root source/bulutkamera-work] [--src logo]

Kaynak: logo/ klasorundeki foto (png/jpg/jpeg/webp). Birden fazlaysa en son commit edilen kullanilir.
Uretilen (hepsi res/ altinda, eskileri once silinir):
  mipmap-*/ic_launcher.png, ic_launcher_round.png      (eski tip simge)
  mipmap-*/ic_launcher_foreground.png                  (uyarlanabilir simge on plani)
  drawable-nodpi/ic_launcher_background.png            (uyarlanabilir simge zemini: fotonun ust/alt kenar renk gecisi)
  mipmap-anydpi-v26/ic_launcher.xml, ic_launcher_round.xml
  drawable-nodpi/app_logo.png, bulut_splash_logo.png   (acilis ekrani logosu)
Foto kare degilse ortadan kare kirpilir.
"""
import subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps

EXT = {'.png', '.jpg', '.jpeg', '.webp'}
LEGACY = {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}
ADAPTIVE = {'mdpi': 108, 'hdpi': 162, 'xhdpi': 216, 'xxhdpi': 324, 'xxxhdpi': 432}
ADAPTIVE_XML = ('<?xml version="1.0" encoding="utf-8"?>\n'
                '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
                '    <background android:drawable="@drawable/ic_launcher_background"/>\n'
                '    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>\n'
                '</adaptive-icon>\n')

LAUNCH_XML = ('<?xml version="1.0" encoding="utf-8"?>\n'
              '<resources>\n'
              '    <color name="bulut_launch_bg">%s</color>\n'
              '    <style name="Theme.Bulut.App" parent="Theme.Material3.Light.NoActionBar"/>\n'
              '</resources>\n')
LAUNCH_XML_V31 = ('<?xml version="1.0" encoding="utf-8"?>\n'
                  '<resources>\n'
                  '    <style name="Theme.Bulut.App" parent="Theme.Material3.Light.NoActionBar">\n'
                  '        <item name="android:windowSplashScreenBackground">@color/bulut_launch_bg</item>\n'
                  '        <item name="android:windowSplashScreenAnimatedIcon">@drawable/bulut_splash_transparent</item>\n'
                  '    </style>\n'
                  '</resources>\n')

def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default

def commit_time(p):
    try:
        out = subprocess.run(['git', 'log', '-1', '--format=%ct', '--', str(p)],
                             capture_output=True, text=True).stdout.strip()
        return int(out) if out else 0
    except Exception:
        return 0

def pick_source(src_dir):
    files = [p for p in sorted(src_dir.glob('*')) if p.suffix.lower() in EXT] if src_dir.exists() else []
    if not files:
        print(f'HATA: {src_dir}/ icinde foto (png/jpg/jpeg/webp) yok.'); sys.exit(2)
    files.sort(key=lambda p: (commit_time(p), p.name))
    if len(files) > 1:
        print('Uyari: birden fazla foto var, en son commit edilen kullaniliyor:', files[-1].name)
    return files[-1]

def square(im):
    w, h = im.size
    s = min(w, h)
    return im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))

def edge_color(im):
    small = im.resize((64, 64), Image.LANCZOS)
    px, n, r, g, b = small.load(), 0, 0, 0, 0
    for y in range(64):
        for x in range(64):
            d = min(x, y, 63 - x, 63 - y)
            if 4 <= d <= 8:
                pr, pg, pb, pa = px[x, y]
                if pa > 200:
                    r += pr; g += pg; b += pb; n += 1
    return (r // n, g // n, b // n) if n else (255, 255, 255)

def band_color(im, top):
    small = im.resize((64, 64), Image.LANCZOS)
    px, n, r, g, b = small.load(), 0, 0, 0, 0
    ys = range(6, 11) if top else range(53, 58)
    for y in ys:
        for x in range(16, 48):
            pr, pg, pb, pa = px[x, y]
            if pa > 200:
                r += pr; g += pg; b += pb; n += 1
    return (r // n, g // n, b // n) if n else edge_color(im)

def circle(im):
    mask = Image.new('L', im.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, im.size[0] - 1, im.size[1] - 1), fill=255)
    out = im.copy(); out.putalpha(mask)
    return out

def main():
    root = Path(arg('--root', 'source/bulutkamera-work'))
    res = root / 'app/src/main/res'
    if not res.exists():
        print(f'HATA: {res} yok.'); sys.exit(2)
    src = pick_source(Path(arg('--src', 'logo')))
    im = square(ImageOps.exif_transpose(Image.open(src)).convert('RGBA'))
    if im.size[0] < 512:
        print(f'Uyari: foto kucuk ({im.size[0]} px). En az 1024x1024 onerilir.')
    bg = edge_color(im)

    # 1) eskileri sil
    for d in res.glob('mipmap-*'):
        for f in list(d.glob('ic_launcher*')):
            f.unlink()
    for n in ('app_logo.png', 'bulut_splash_logo.png', 'ic_launcher_background.png', 'bulut_splash_transparent.png',
              'ic_cloud_camera_mark.png', 'ic_cloud_camera_outline.png', 'bulut_kamera_app_icon.png'):
        f = res / 'drawable-nodpi' / n
        if f.exists(): f.unlink()

    # 2) eski tip simgeler
    for dens, px in LEGACY.items():
        d = res / f'mipmap-{dens}'; d.mkdir(parents=True, exist_ok=True)
        ic = im.resize((px, px), Image.LANCZOS)
        ic.save(d / 'ic_launcher.png')
        circle(ic).save(d / 'ic_launcher_round.png')

    # 3) uyarlanabilir simge (on plan = foto %72, zemin = kenar rengi)
    for dens, px in ADAPTIVE.items():
        d = res / f'mipmap-{dens}'; d.mkdir(parents=True, exist_ok=True)
        inner = int(px * 0.72)
        canvas = Image.new('RGBA', (px, px), (0, 0, 0, 0))
        canvas.paste(im.resize((inner, inner), Image.LANCZOS), ((px - inner) // 2, (px - inner) // 2))
        canvas.save(d / 'ic_launcher_foreground.png')
    nd = res / 'drawable-nodpi'; nd.mkdir(parents=True, exist_ok=True)
    # zemin: fotonun ust ve alt kenar renkleri arasinda dikey gecis (kenarda dikis gorunmesin)
    top, bottom = band_color(im, True), band_color(im, False)
    grad = Image.new('RGB', (108, 108))
    gd = ImageDraw.Draw(grad)
    for y in range(108):
        t = y / 107.0
        gd.line([(0, y), (107, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    grad.save(nd / 'ic_launcher_background.png')
    any26 = res / 'mipmap-anydpi-v26'; any26.mkdir(parents=True, exist_ok=True)
    for n in ('ic_launcher.xml', 'ic_launcher_round.xml'):
        (any26 / n).write_text(ADAPTIVE_XML, encoding='utf-8')

    # 4) acilis logosu
    big = im.resize((1024, 1024), Image.LANCZOS) if im.size[0] > 1024 else im
    big.save(nd / 'bulut_splash_logo.png')
    big.save(nd / 'app_logo.png')
    big.save(nd / 'ic_cloud_camera_mark.png')  # ana ekran ustundeki logo
    big.save(nd / 'ic_cloud_camera_outline.png')  # MainActivity kaynak başvurusu

    # 5) Android 12+ sistem acilis ekrani: simge gorunmesin, zemin logo rengi olsun
    Image.new('RGBA', (108, 108), (0, 0, 0, 0)).save(nd / 'bulut_splash_transparent.png')
    hexbg = '#%02X%02X%02X' % bg
    for sub, xml in (('values', LAUNCH_XML), ('values-v31', LAUNCH_XML_V31)):
        (res / sub).mkdir(parents=True, exist_ok=True)
        (res / sub / 'bulut_launch.xml').write_text(xml % hexbg if '%s' in xml else xml, encoding='utf-8')
    print(f'Logo uygulandi: {src}  (zemin rengi {bg})')

if __name__ == '__main__':
    main()
