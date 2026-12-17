from pathlib import Path

app = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = app.read_text(encoding="utf-8")

# Use the exact DMSS cloud identity instead of probing SmartPSS as well.
p2p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/P2pTunnel.kt")
t = p2p.read_text(encoding="utf-8")
old = '"--cloud", "dahua",\\n'
new = '"--cloud", "dahua",\\n                "--app", "dmss",\\n'
if old in t:
    t = t.replace(old, new, 1)
elif '"--app", "dmss"' not in t:
    raise SystemExit("DMSS profile argument insertion point missing")
p2p.write_text(t, encoding="utf-8")

# Give the IP and P2P dialog action buttons explicit references.
old_ip = '''        val save=Button(this).apply { text="Kaydet" }; box.addView(save)
        box.addView(Button(this).apply { text="Vazgeç"; setOnClickListener { d.dismiss() } })'''
new_ip = '''        val save=Button(this).apply { text="Kaydet" }; box.addView(save)
        val cancel=Button(this).apply { text="Vazgeç"; setOnClickListener { d.dismiss() } }; box.addView(cancel)'''
if old_ip in s:
    s = s.replace(old_ip, new_ip, 1)
elif 'val cancel=Button(this).apply { text="Vazgeç"' not in s:
    raise SystemExit("IP add form action buttons anchor missing")

old_p2p = '''        val add=Button(this).apply { text="Bağlan ve ekle" }; box.addView(add)
        box.addView(Button(this).apply { text="Vazgeç"; setOnClickListener { d.dismiss() } })'''
new_p2p = '''        val add=Button(this).apply { text="Bağlan ve ekle" }; box.addView(add)
        val cancel=Button(this).apply { text="Vazgeç"; setOnClickListener { d.dismiss() } }; box.addView(cancel)'''
if old_p2p in s:
    s = s.replace(old_p2p, new_p2p, 1)
elif 'val add=Button(this).apply { text="Bağlan ve ekle" }' not in s or 'val cancel=Button(this).apply { text="Vazgeç"' not in s:
    raise SystemExit("P2P add form action buttons anchor missing")

# Style each button explicitly after showing its custom dialog.
style_anchor = 'd.window?.decorView?.let { applyBulutButtonStyle(it) }'
first = s.find(style_anchor)
if first < 0:
    raise SystemExit("IP dialog style call anchor missing")
if 'applyBulutButtonStyle(save); applyBulutButtonStyle(cancel)' not in s:
    insert_at = first + len(style_anchor)
    s = s[:insert_at] + '; applyBulutButtonStyle(save); applyBulutButtonStyle(cancel)' + s[insert_at:]

second = s.find(style_anchor, first + len(style_anchor) + 1)
if second < 0:
    raise SystemExit("P2P dialog style call anchor missing")
if 'applyBulutButtonStyle(add); applyBulutButtonStyle(cancel)' not in s:
    insert_at = second + len(style_anchor)
    s = s[:insert_at] + '; applyBulutButtonStyle(add); applyBulutButtonStyle(cancel)' + s[insert_at:]

app.write_text(s, encoding="utf-8")
print("Pinned Dahua lookup to DMSS and explicitly themed IP/P2P add-dialog action buttons.")
