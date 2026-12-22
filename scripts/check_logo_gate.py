#!/usr/bin/env python3
"""Bulut Kamera logo gate: source assets and packaged APK must match logo/logo.jpg."""
import argparse
import importlib.util
import sys
import io
import re
import xml.etree.ElementTree as ET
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

def assert_image(got, expected, name):
    got = got.convert("RGBA")
    expected = expected.convert("RGBA")
    # Pillow's RGBA getbbox() defaults to alpha only in recent versions.
    # Check every channel, including RGB, even for fully opaque icons.
    if got.size != expected.size or any(
        channel.getbbox() for channel in ImageChops.difference(got, expected).split()
    ):
        fail(f"Logo kaynakla eşleşmiyor: {name}")


def same_image(actual_path, expected):
    if not actual_path.is_file():
        fail(f"Eksik görsel: {actual_path.relative_to(ROOT)}")
    with Image.open(actual_path) as im:
        assert_image(im, expected, actual_path.relative_to(ROOT))


def check_source():
    check_no_legacy_logo_producers()
    gen = load_generator()
    # Independent check: in-app PNG must contain ALL original JPEG pixels.
    with Image.open(ROOT / "logo/logo.jpg") as original:
        same_image(RES / "drawable-nodpi/logo_inapp.png",
                   ImageOps.exif_transpose(original).convert("RGB"))
    for relative, expected in gen.expected_images():
        same_image(RES / relative, expected)
    for relative, expected in gen.expected_xml():
        path = RES / relative
        if not path.is_file() or path.read_text(encoding="utf-8") != (
            '<?xml version="1.0" encoding="utf-8"?>\n' + expected
        ):
            fail(f"Logo XML kaynağı eksik veya farklı: {relative}")

    ns = "{http://schemas.android.com/apk/res/android}"
    app = ET.parse(APP / "AndroidManifest.xml").getroot().find("application")
    if app is None or app.get(ns + "theme") != "@style/AppTheme":
        fail("Uygulamanın açılış teması yanlış.")
    launchers = [a for a in app.findall("activity") + app.findall("activity-alias")
                 if any(f.find(f'action[@{ns}name="android.intent.action.MAIN"]') is not None
                        and f.find(f'category[@{ns}name="android.intent.category.LAUNCHER"]') is not None
                        for f in a.findall("intent-filter"))]
    if len(launchers) != 1:
        fail("Tek bir MAIN/LAUNCHER etkinliği olmalı.")
    for component in (app, launchers[0]):
        if component.get(ns + "icon") != "@mipmap/ic_launcher" or component.get(
                ns + "roundIcon") != "@mipmap/ic_launcher_round":
            fail("Manifest launcher icon/roundIcon yanlış kaynağı kullanıyor.")
    if launchers[0].get(ns + "theme", "@style/AppTheme") != "@style/AppTheme":
        fail("Launcher açılış teması yanlış.")
    print("Logo kapısı (source): orijinal RGB, tüm PNG'ler, splash ve manifest doğrulandı.")


def check_apk(apk):
    check_no_legacy_logo_producers()
    gen = load_generator()
    try:
        z = zipfile.ZipFile(apk)
    except Exception as e:
        fail(f"APK açılamadı: {e}")
    with z:
        names = set(z.namelist())
        for relative, expected in gen.expected_images():
            folder, filename = relative.split("/")
            # AAPT adds its minimum API qualifier (e.g. -v4) to resource paths.
            pattern = re.compile(r"^res/" + re.escape(folder) + r"(?:-v[0-9]+)?/" +
                                 re.escape(filename) + r"$")
            matches = [name for name in names if pattern.fullmatch(name)]
            if not matches:
                fail(f"APK içinde eksik kaynak: {relative}")
            for name in matches:
                with Image.open(io.BytesIO(z.read(name))) as im:
                    assert_image(im, expected, name)
        if "resources.arsc" not in names or "AndroidManifest.xml" not in names:
            fail("APK Android kaynak/manifest tabloları eksik.")
    print(f"Logo kapısı (APK): {Path(apk).name}, tüm yoğunluklar, splash ve uygulama içi logo doğrulandı.")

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

