from pathlib import Path

app = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = app.read_text(encoding="utf-8")

# Use the exact DMSS cloud identity instead of probing SmartPSS as well.
p2p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/P2pTunnel.kt")
t = p2p.read_text(encoding="utf-8")
old = '"--cloud", "dahua",'
new = '"--cloud", "dahua",\n                "--app", "dmss",'
if old in t:
    t = t.replace(old, new, 1)
elif '"--app", "dmss"' not in t:
    raise SystemExit("DMSS profile argument insertion point missing")
p2p.write_text(t, encoding="utf-8")

# Apply the shared rounded translucent style directly to each action button.
old_ip = '''        val save=Button(this).apply { text="Kaydet" }; box.addView(save)
        box.addView(Button(this).apply { text="Vazgeç"; setOnClickListener { d.dismiss() } })'''
new_ip = '''        val save=Button(this).apply { text="Kaydet" }; applyBulutButtonStyle(save)
        box.addView(save, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin=(10 * resources.displayMetrics.density).toInt() })
        val cancel=Button(this).apply { text="Vazgeç"; setOnClickListener { d.dismiss() } }; applyBulutButtonStyle(cancel)
        box.addView(cancel, LinearLayout.LayoutParams(-1, -2).apply { topMargin=(2 * resources.displayMetrics.density).toInt() })'''
if old_ip in s:
    s = s.replace(old_ip, new_ip, 1)
elif 'applyBulutButtonStyle(save)' not in s or 'applyBulutButtonStyle(cancel)' not in s:
    raise SystemExit("IP add form action buttons anchor missing")

old_p2p = '''        val add=Button(this).apply { text="Bağlan ve ekle" }; box.addView(add)
        box.addView(Button(this).apply { text="Vazgeç"; setOnClickListener { d.dismiss() } })'''
new_p2p = '''        val add=Button(this).apply { text="Bağlan ve ekle" }; applyBulutButtonStyle(add)
        box.addView(add, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin=(10 * resources.displayMetrics.density).toInt() })
        val cancel=Button(this).apply { text="Vazgeç"; setOnClickListener { d.dismiss() } }; applyBulutButtonStyle(cancel)
        box.addView(cancel, LinearLayout.LayoutParams(-1, -2).apply { topMargin=(2 * resources.displayMetrics.density).toInt() })'''
if old_p2p in s:
    s = s.replace(old_p2p, new_p2p, 1)
elif 'applyBulutButtonStyle(add)' not in s:
    raise SystemExit("P2P add form action buttons anchor missing")

app.write_text(s, encoding="utf-8")
print("Pinned Dahua lookup to DMSS and explicitly themed IP/P2P add-dialog action buttons.")
