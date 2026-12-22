#!/usr/bin/env python3
"""Generate Bulut Kamera logo assets without ever modifying logo/logo.jpg.

Launcher resources use the COMPLETE original photograph. Splash and in-app
resources use a separately generated transparent copy with only corner-connected
background pixels removed.
"""
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageOps
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "logo" / "logo.jpg"
RES = ROOT / "source" / "bulutkamera-work" / "app" / "src" / "main" / "res"
BLUE = (11, 62, 145)
TOLERANCE = 42
MIN_REMOVED_RATIO = 0.005
MAX_REMOVED_RATIO = 0.92


def transparent_mark(source: Image.Image):
    rgb = ImageOps.exif_transpose(source).convert("RGB")
    width, height = rgb.size
    combined = Image.new("L", (width, height), 0)
    for point in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
        corner = rgb.getpixel(point)
        channels = ImageChops.difference(rgb, Image.new("RGB", rgb.size, corner)).split()
        similar = ImageChops.darker(
            ImageChops.darker(
                Image.eval(channels[0], lambda v: 255 if v <= TOLERANCE else 0),
                Image.eval(channels[1], lambda v: 255 if v <= TOLERANCE else 0)),
            Image.eval(channels[2], lambda v: 255 if v <= TOLERANCE else 0))
        if similar.getpixel(point) == 255:
            ImageDraw.floodfill(similar, point, 128, thresh=0)
            connected = Image.eval(similar, lambda v: 255 if v == 128 else 0)
            combined = ImageChops.lighter(combined, connected)

    removed = sum(1 for v in combined.getdata() if v == 255)
    ratio = removed / float(width * height)
    if not MIN_REMOVED_RATIO <= ratio <= MAX_REMOVED_RATIO:
        raise RuntimeError(
            f"Arka plan güvenli biçimde ayrılamadı (algılanan alan %{ratio*100:.1f}). "
            "logo.jpg köşelerinde tek renkli/benzer bir dış arka plan olmalı; kaynak değiştirilmedi."
        )
    alpha = Image.eval(combined, lambda v: 0 if v == 255 else 255)
    result = rgb.convert("RGBA")
    result.putalpha(alpha)
    # RGBA.getbbox() checks every channel; transparent pixels can still have RGB values.
    # Crop strictly from the alpha channel so the removed background is actually excluded.
    bbox = alpha.getbbox()
    if bbox is None:
        raise RuntimeError("Arka plan temizliği logonun tamamını kaldırdı.")
    return result.crop(bbox), ratio


def contain(image: Image.Image, size: int, fraction: float = 1.0):
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    mark = image.copy()
    mark.thumbnail((int(size * fraction), int(size * fraction)), Image.Resampling.LANCZOS)
    canvas.alpha_composite(mark, ((size-mark.width)//2, (size-mark.height)//2))
    return canvas


def original_launcher(source: Image.Image, size: int):
    # Preserve every original JPG pixel; fit the whole photo, never crop/remove BG.
    rgb = ImageOps.exif_transpose(source).convert("RGB")
    canvas = Image.new("RGB", (size, size), BLUE)
    photo = rgb.copy()
    photo.thumbnail((int(size * 0.76), int(size * 0.76)), Image.Resampling.LANCZOS)
    canvas.paste(photo, ((size-photo.width)//2, (size-photo.height)//2))
    return canvas


def main():
    if not SOURCE.is_file():
        raise FileNotFoundError("logo/logo.jpg yok. Orijinal fotoğrafı bu yola yükleyin.")
    with Image.open(SOURCE) as opened:
        original = ImageOps.exif_transpose(opened).convert("RGB")
        mark, ratio = transparent_mark(opened)

    # Transparent copy is used only inside the app and on the launch screen.
    drawable = RES / "drawable-nodpi"
    drawable.mkdir(parents=True, exist_ok=True)
    contain(mark, 512, 0.78).save(drawable / "logo_splash.png", optimize=True)
    mark.save(drawable / "logo_inapp.png", optimize=True)
    # Adaptive launcher foreground contains the ORIGINAL photo, including BG.
    original_launcher(original, 432).convert("RGBA").save(drawable / "ic_launcher_foreground.png", optimize=True)

    for density, size in (("mdpi",48),("hdpi",72),("xhdpi",96),("xxhdpi",144),("xxxhdpi",192)):
        folder = RES / f"mipmap-{density}"
        folder.mkdir(parents=True, exist_ok=True)
        icon = original_launcher(original, size)
        icon.save(folder / "ic_launcher.png", optimize=True)
        icon.save(folder / "ic_launcher_round.png", optimize=True)

    print(f"Original launcher photo preserved: {original.width}x{original.height}")
    print(f"Transparent splash/in-app mark: {mark.width}x{mark.height}")
    print(f"Corner-connected background removed: {ratio*100:.1f}%")
    print("Logo generation completed.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"LOGO GENERATION FAILED: {exc}", file=sys.stderr)
        raise
