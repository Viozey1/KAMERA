#!/usr/bin/env python3
"""
Bulut tema kapisi: arayuz gorseli SADECE BulutUi.kt uzerinden uretilebilir.

Kullanim (repo kokunden, tum yamalar uygulandiktan SONRA):
  python3 scripts/check_theme_gate.py                # ratchet: yeni ihlal artarsa hata
  python3 scripts/check_theme_gate.py --update-baseline   # mevcut durumu kaydet (ilk kurulum)
  python3 scripts/check_theme_gate.py --strict       # izin listesi disinda HIC ihlal olmasin

Ratchet modu: mevcut dagin ihlal sayisi baseline'a yazilir; sayi ARTARSA build kirilir,
azalirsa baseline otomatik dusurulmez (--update-baseline ile elle dusur). Temizlik bitince --strict'e gec.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(sys.argv[sys.argv.index('--root') + 1]) if '--root' in sys.argv else Path('source/bulutkamera-work')
SRC = ROOT / 'app/src/main'
BASELINE = Path('scripts/theme_gate_baseline.json')

# Gorsel uretmesine IZIN verilen tek yer (gecis doneminde BulutVisualSystem.kt de listeye eklenebilir)
THEME_FILES = {'BulutUi.kt'}
# Kamera/video: kural disi (dosya adi). MainActivity gibi karisik dosyalarda satir isareti kullan:
#   // bulut:video-begin  ...  // bulut:video-end
VIDEO_FILES = set()
# Tema kaynaklari (BulutUi.dialog R.style.BulutDialog icin): kapi disi.
THEME_RES = {'bulut_dialog.xml', 'bulut_dialog_bg.xml', 'bulut_bubble.xml', 'bulut_launch.xml'}

KT_RULES = {
    'Button(':            r'\b(?:Material)?Button\s*\(',
    'TextView(':          r'\bTextView\s*\(',
    'RadioButton(':       r'\bRadioButton\s*\(',
    'Color.rgb/argb/parse': r'\bColor\.(?:rgb|argb|parseColor)\s*\(',
    'GradientDrawable':   r'\bGradientDrawable\b',
    'setBackground*':     r'\bsetBackground(?:Color|Resource|Drawable Tint)?\s*\(|\bbackground\s*=\s*',
    'setTextColor/Size':  r'\bsetTextColor\s*\(|\btextSize\s*=|\bsetTextSize\s*\(',
    'setTypeface':        r'\bsetTypeface\s*\(',
    'setPadding':         r'\bsetPadding\s*\(',
    'cornerRadius':       r'\bcornerRadius\s*=',
    'AlertDialog.Builder': r'AlertDialog\.Builder\s*\(',
}
RES_RULES = {
    'xml renk/shape': r'<shape\b|<gradient\b|<color\s+name=',
    'xml stil':       r'<style\s+name=',
}
PY_RULES = {  # scripts/*.py: gizli/sifreli yama yasak
    'exec(compile(': r'\bexec\s*\(|\beval\s*\(|b64decode\s*\(|zlib\.decompress\s*\(',
}

def strip_video_regions(text):
    out, skip = [], False
    for line in text.splitlines():
        if 'bulut:video-begin' in line: skip = True; continue
        if 'bulut:video-end' in line: skip = False; continue
        out.append('' if skip else line)
    return out

def scan():
    counts, details = {}, {}
    def add(path, rule, lineno, line):
        key = str(path)
        counts[key] = counts.get(key, 0) + 1
        details.setdefault(key, []).append(f'{lineno}: [{rule}] {line.strip()[:110]}')
    if SRC.exists():
        for p in sorted(SRC.rglob('*.kt')):
            if p.name in THEME_FILES or p.name in VIDEO_FILES: continue
            for i, line in enumerate(strip_video_regions(p.read_text(encoding='utf-8', errors='ignore')), 1):
                if line.lstrip().startswith('//'): continue
                for name, rx in KT_RULES.items():
                    if re.search(rx, line): add(p.relative_to(ROOT), name, i, line)
        for p in sorted((SRC / 'res').rglob('*.xml')) if (SRC / 'res').exists() else []:
            if p.name.startswith('bulut_theme') or p.name in THEME_RES: continue
            for i, line in enumerate(p.read_text(encoding='utf-8', errors='ignore').splitlines(), 1):
                for name, rx in RES_RULES.items():
                    if re.search(rx, line): add(p.relative_to(ROOT), name, i, line)
    for p in sorted(Path('scripts').glob('*.py')) if Path('scripts').exists() else []:
        if p.name == Path(__file__).name: continue
        for i, line in enumerate(p.read_text(encoding='utf-8', errors='ignore').splitlines(), 1):
            for name, rx in PY_RULES.items():
                if re.search(rx, line): add(p, name, i, line)
    return counts, details

def main():
    if not SRC.exists():
        print(f'HATA: {SRC} bulunamadi. Kapi, yamalar uygulandiktan sonra calistirilmali.'); sys.exit(2)
    counts, details = scan()
    total = sum(counts.values())
    if '--update-baseline' in sys.argv:
        BASELINE.write_text(json.dumps(counts, indent=1, sort_keys=True, ensure_ascii=False), encoding='utf-8')
        print(f'Baseline yazildi: {len(counts)} dosya, {total} ihlal.'); return
    if '--strict' in sys.argv:
        if total:
            for f, items in details.items():
                print(f'\n{f} ({len(items)})'); [print('  ', x) for x in items[:15]]
            print(f'\nTEMA KAPISI (strict) BASARISIZ: {total} ihlal. Gorsel uretim sadece BulutUi.kt icinde olabilir.'); sys.exit(1)
        print('Tema kapisi (strict) temiz.'); return
    base = json.loads(BASELINE.read_text(encoding='utf-8')) if BASELINE.exists() else {}
    worse = {f: (base.get(f, 0), c) for f, c in counts.items() if c > base.get(f, 0)}
    print(f'Tema kapisi (ratchet): toplam {total} ihlal, baseline {sum(base.values())}.')
    if worse:
        for f, (b, c) in worse.items():
            print(f'\n  ARTTI {f}: {b} -> {c}'); [print('    ', x) for x in details[f][-5:]]
        print('\nTEMA KAPISI BASARISIZ: yeni gorsel kod eklendi. BulutUi.* kullan.'); sys.exit(1)
    print('Tamam: yeni ihlal yok.')

if __name__ == '__main__': main()