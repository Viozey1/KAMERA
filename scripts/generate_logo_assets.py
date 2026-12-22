#!/usr/bin/env python3
"""Build all Bulut Kamera logo resources from logo/logo.jpg.

The source is a JPG with a mostly solid, edge-connected background. Only
background pixels connected to an image corner and within the color tolerance
are removed. The remaining mark is cropped and exported with transparency.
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


def remove_corner_background(image: Image.Image) -> Image.Image:
    rgb = ImageOps.exif_transpose(image).convert("RGB")
    width, height = rgb.size
    background = Image.new("L", (width, height), 0)

    # Build a color-similarity mask for each corner, then keep only the
    # connected region touching that corner. This avoids deleting matching
    # colors that are enclosed inside the actual logo.
    for point in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
        color = rgb.getpixel(point)
        channels = ImageChops.difference(rgb, Image.new("RGB", (width, height), color)).split()
        similar = ImageChops.darker(
            ImageChops.darker(
                Image.eval(channels[0], lambda v: 255 if v <= TOLERANCE else 0),
                Image.eval(channels[1], lambda v: 255 if v <= TOLERANCE else 0),
            ),
            Image.eval(channels[2], lambda v: 255 if v <= TOLERANCE else 0),
        )
        if similar.getpixel(point) == 255:
            ImageDraw.floodfill(similar, point, 128, thresh=0)
            background = ImageChops.lighter(background, similar)

    removed = sum(1 for value in background.getdata() if value == 128)
    ratio = removed / float(width * height)
    if ratio < MIN_REMOVED_RATIO:
        raise RuntimeError(
            "Logo arka planı köşelerden güvenle algılanamadı. "
            "logo.jpg dosyasının dış arka planı düz ve kenarlara temas ediyor olmalı."
        )

    alpha = Image.eval(background, lambda value: 0 if value == 128 else 255)
    result = rgb.convert("RGBA")
    result.putalpha(alpha)
    bbox = result.getbbox()
    if not bbox:
        raise RuntimeError("Arka plan temizliğinden sonra logo boş kaldı.")
    return result.crop(bbox)


def contain(image: Image.Image, size: int, safe_fraction: float = 1.0) -> Image.Image:
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    limit = int(size * safe_fraction)
    mark = image.copy()
    mark.thumbnail((limit, limit), Image.Resampling.LANCZOS)
    canvas.alpha_composite(mark, ((size - mark.width) // 2, (size - mark.height) // 2))
    return canvas


def save_launcher(mark: Image.Image, density: str, size: int) -> None:
    folder = RES / f"mipmap-{density}"
    folder.mkdir(parents=True, exist_ok=True)
    canvas = Image.new("RGBA", (size, size), BLUE + (255,))
    icon = contain(mark, int(size * 0.76))
    canvas.alpha_composite(icon)
    canvas.save(folder / "ic_launcher.png", optimize=True)
    canvas.save(folder / "ic_launcher_round.png", optimize=True)


def main() -> None:
    if not SOURCE.is_file():
        raise FileNotFoundError(
            "logo/logo.jpg bulunamadı. Kendi logonu bu konuma yüklemeden derleme yapılamaz."
        )

    with Image.open(SOURCE) as original:
        mark = remove_corner_background(original)

    # Transparent logo for Android 12+ splash screen.
    splash = contain(mark, 432, 0.70)
    splash_dir = RES / "drawable-nodpi"
    splash_dir.mkdir(parents=True, exist_ok=True)
    splash.save(splash_dir / "logo_splash.png", optimize=True)

    # Adaptive icon foreground uses Android's central safe zone.
    foreground = contain(mark, 432, 0.66)
    foreground.save(splash_dir / "ic_launcher_foreground.png", optimize=True)

    for density, size in (
        ("mdpi", 48), ("hdpi", 72), ("xhdpi", 96),
        ("xxhdpi", 144), ("xxxhdpi", 192),
    ):
        save_launcher(mark, density, size)

    print(f"Logo source: {SOURCE}")
    print(f"Transparent mark: {mark.size[0]}x{mark.size[1]}")
    print(f"Background removed: {ratio_percent(mark, original_size=None)}")
    print("Generated launcher, adaptive-icon foreground and splash resources.")


def ratio_percent(_mark, original_size=None):
    # The exact ratio is intentionally not used as a quality claim; successful
    # generation means the corner-connected background passed the safety gate.
    return "corner-connected background"


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"LOGO GENERATION FAILED: {exc}", file=sys.stderr)
        raise
