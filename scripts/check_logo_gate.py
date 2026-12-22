#!/usr/bin/env python3
"""Bulut Kamera logo gate: source assets and packaged APK must match logo/logo.jpg."""
import argparse
import importlib.util
import sys
import zipfile
from pathlib import Path
from PIL import Image, ImageChops, ImageOps

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "source/bulutkamera-work/app/src/main"
RES = APP / "res"

# These legacy generators/assets must never return as a second logo source.
LEGACY_LOGO_NAMES = (
    "patch_app_icon.py",
    "patch_splash_screen.py",
    "bulut_kamera_app_icon.xml",
    "bulut_kamera_app_icon.png",
)
LEGACY_LOGO_REFERENCES = (
    "patch_app_icon.py",
    "patch_splash_screen.py",
    "bulut_kamera_app_icon",
)

def fail(message):
    print("LOGO KAPISI BASARISIZ: " + message)
    sys.exit(1)

def check_no_legacy_logo_producers():
    for relative in LEGACY_LOGO_NAMES:
        matches = [p for p in ROOT.rglob(relative)
                   if ".git" not in p.parts and "build" not in p.parts]
        if matches:
            fail("Eski logo üreticisi/kaynağı bulundu: " +
                 ", ".join(str(p.relative_to(ROOT)) for p in matches))

    suffixes = {".py", ".yml", ".yaml", ".kt", ".java", ".xml", ".gradle", ".kts"}
    ignored = {".git", ".gradle", "build", ".idea"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or path == Path(__file__) or path.suffix.lower() not in suffixes:
            continue
        if any(part in ignored for part in path.parts):
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for legacy in LEGACY_LOGO_REFERENCES:
            if legacy in content:
                fail(f"Eski logo üreticisine/kaynağına referans bulundu: {path.relative_to(ROOT)}")
    print("Logo kapısı: eski vektör ikon ve alternatif logo üreticisi bulunamadı.")

def load_generator():
    spec = importlib.util.spec_from_file_location("logo_generator", ROOT / "scripts/generate_logo_assets.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def expected_assets():
    gen = load_generator()
    source = gen.find_source()
    with Image.open(source) as opened:
        rgba = ImageOps.exif_transpose(opened).convert("RGBA")
    mark = gen.transparent_mark(rgba)
    return gen, mark

def same_image(actual_path, expected):
    if not actual_path.is_file():
        fail(f"Eksik görsel: {actual_path.relative_to(ROOT)}")
    with Image.open(actual_path) as im:
        got = im.convert("RGBA")
    exp = expected.convert("RGBA")
    if got.size != exp.size or ImageChops.difference(got, exp).getbbox():
        fail(f"Logo kaynakla eşleşmiyor: {actual_path.relative_to(ROOT)}")

def check_source():
    check_no_legacy_logo_producers()
    gen, mark = expected_assets()
    same_image(RES / "drawable-nodpi/logo_inapp.png", mark)
    for density, scale in gen.DENSITIES:
        same_image(RES / f"mipmap-{density}/ic_launcher.png",
                   gen.square_mark(mark, round(48 * scale), round(40 * scale), gen.ICON_BG))
        same_image(RES / f"mipmap-{density}/ic_launcher_round.png",
                   gen.square_mark(mark, round(48 * scale), round(40 * scale), gen.ICON_BG))
        same_image(RES / f"drawable-{density}/ic_launcher_foreground.png",
                   gen.square_mark(mark, round(108 * scale), round(72 * scale)))
    for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        p = RES / "mipmap-anydpi-v26" / name
        if not p.is_file():
            fail(f"Eksik adaptive icon: {p.relative_to(ROOT)}")
        xml = p.read_text(encoding="utf-8")
        if '@drawable/ic_launcher_foreground' not in xml or '@color/logo_icon_background' not in xml:
            fail(f"Adaptive icon yanlış kaynak kullanıyor: {p.relative_to(ROOT)}")
    manifest = APP / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    if 'android:icon="@mipmap/ic_launcher"' not in text or 'android:roundIcon="@mipmap/ic_launcher_round"' not in text:
        fail("Manifest launcher icon/roundIcon tanımı eksik veya farklı.")
    if 'android.intent.action.MAIN' not in text or 'android.intent.category.LAUNCHER' not in text:
        fail("Manifest içinde MAIN/LAUNCHER etkinliği bulunamadı.")
    print("Logo kapısı (source): logo_inapp, tüm yoğunluklar, adaptive icon ve manifest eşleşti.")

def check_apk(apk):
    check_no_legacy_logo_producers()
    gen, mark = expected_assets()
    expected_icon = gen.square_mark(mark, 192, 160, gen.ICON_BG)
    expected_foreground = gen.square_mark(mark, 432, 288)
    try:
        z = zipfile.ZipFile(apk)
    except Exception as e:
        fail(f"APK açılamadı: {e}")
    names = set(z.namelist())
    def compare_member(suffix, expected):
        matches = [n for n in names if n.endswith(suffix)]
        if not matches:
            fail(f"APK içinde eksik kaynak: {suffix}")
        for name in matches:
            import io
            with Image.open(io.BytesIO(z.read(name))) as im:
                got = im.convert("RGBA")
            exp = expected.convert("RGBA")
            if got.size != exp.size or ImageChops.difference(got, exp).getbbox():
                fail(f"APK içindeki logo beklenen kaynakla eşleşmiyor: {name}")
    compare_member("mipmap-xxxhdpi-v4/ic_launcher.png", expected_icon)
    compare_member("mipmap-xxxhdpi-v4/ic_launcher_round.png", expected_icon)
    compare_member("drawable-xxxhdpi-v4/ic_launcher_foreground.png", expected_foreground)
    if "resources.arsc" not in names or "AndroidManifest.xml" not in names:
        fail("APK Android kaynak/manifest tabloları eksik.")
    print(f"Logo kapısı (APK): {Path(apk).name} içindeki launcher görselleri kaynakla eşleşti.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("source", "apk"), required=True)
    parser.add_argument("--apk")
    args = parser.parse_args()
    if args.phase == "source":
        check_source()
    else:
        if not args.apk:
            fail("--apk parametresi gerekli.")
        check_apk(Path(args.apk))

if __name__ == "__main__":
    main()
