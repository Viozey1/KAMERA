from pathlib import Path

app = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = app.read_text(encoding="utf-8")

# The camera is registered through DMSS; do not waste the short discovery
# window probing the unrelated SmartPSS identity first.
p2p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/P2pTunnel.kt")
t = p2p.read_text(encoding="utf-8")
old = '"--cloud", "dahua",\n'
new = '"--cloud", "dahua",\n                "--app", "dmss",\n'
if old in t:
    t = t.replace(old, new, 1)
elif '"--app", "dmss"' not in t:
    raise SystemExit("DMSS profile argument insertion point missing")
p2p.write_text(t, encoding="utf-8")

# Keep explicit references to the action buttons and style them directly
# after the custom Dialog has been shown (not only through decor traversal).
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

ip_marker = 'd.window?.decorView?.let { applyBulutButtonStyle(it) }\n        save.setOnClickListener'
ip_repl = 'd.window?.decorView?.let { applyBulutButtonStyle(it) }; applyBulutButtonStyle(save); applyBulutButtonStyle(cancel)\n        save.setOnClickListener'
if ip_marker in s:
    s = s.replace(ip_marker, ip_repl, 1)
elif 'applyBulutButtonStyle(save); applyBulutButtonStyle(cancel)' not in s:
    raise SystemExit("IP dialog style call anchor missing")

p2p_marker = 'd.window?.decorView?.let { applyBulutButtonStyle(it) }\n        add.setOnClickListener'
p2p_repl = 'd.window?.decorView?.let { applyBulutButtonStyle(it) }; applyBulutButtonStyle(add); applyBulutButtonStyle(cancel)\n        add.setOnClickListener'
if p2p_marker in s:
    s = s.replace(p2p_marker, p2p_repl, 1)
elif 'applyBulutButtonStyle(add); applyBulutButtonStyle(cancel)' not in s:
    raise SystemExit("P2P dialog style call anchor missing")

app.write_text(s, encoding="utf-8")
print("Pinned Dahua lookup to DMSS and explicitly themed IP/P2P add-dialog action buttons.")
