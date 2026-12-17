from pathlib import Path
import re

main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = main.read_text(encoding="utf-8")

# Expand only the IP/RTSP vendor selector. The Dahua P2P engine and its
# command-line/profile negotiation are intentionally untouched.
m = re.search(r'private val CAMERA_BRANDS = listOf\(([^\n]*)\)', s)
if not m:
    raise SystemExit("CAMERA_BRANDS anchor missing")
brands = [
    "Genel RTSP", "Dahua / Imou", "Hikvision / HiLook", "XMEye / iCSee",
    "V380 / Macrovideo", "Uniview", "Reolink", "Axis", "TP-Link Tapo",
    "Foscam", "Vivotek", "Hanwha / Wisenet", "Bosch", "Panasonic",
    "Milesight", "Tiandy", "TVT"
]
s = s[:m.start()] + "private val CAMERA_BRANDS = listOf(" + ", ".join('"'+b+'"' for b in brands) + ")" + s[m.end():]

old = '''            "Dahua / Imou" -> "/cam/realmonitor?channel=$channel&subtype=${if (sub) 1 else 0}"
            "Hikvision / HiLook" -> "/Streaming/Channels/${channel * 100 + if (sub) 2 else 1}"
            "XMEye / iCSee" -> "/user=${Uri.encode(user)}_password=${Uri.encode(pass)}_channel=${channel}_stream=${if (sub) 1 else 0}.sdp?real_stream"
            "Uniview" -> "/media/video$channel/stream${if (sub) 2 else 1}"
            "Reolink" -> "/h264Preview_${channel}0${if (sub) 1 else 0}"
            "Axis" -> "/axis-media/media.amp?camera=$channel"
            "TP-Link Tapo" -> if (sub) "/stream2" else "/stream1"'''
new = '''            "Dahua / Imou" -> "/cam/realmonitor?channel=$channel&subtype=${if (sub) 1 else 0}"
            "Hikvision / HiLook" -> "/Streaming/Channels/${channel * 100 + if (sub) 2 else 1}"
            "XMEye / iCSee" -> "/user=${Uri.encode(user)}_password=${Uri.encode(pass)}_channel=${channel}_stream=${if (sub) 1 else 0}.sdp?real_stream"
            "V380 / Macrovideo" -> "/live/ch00_${if (sub) 1 else 0}"
            "Uniview" -> "/media/video$channel/stream${if (sub) 2 else 1}"
            "Reolink" -> "/h264Preview_${channel.toString().padStart(2, '0')}_${if (sub) "sub" else "main"}"
            "Axis" -> "/axis-media/media.amp?camera=$channel"
            "TP-Link Tapo" -> if (sub) "/stream2" else "/stream1"
            "Foscam" -> if (sub) "/videoSub" else "/videoMain"
            "Vivotek" -> "/live.sdp"
            "Hanwha / Wisenet", "Bosch", "Panasonic", "Milesight", "Tiandy", "TVT" -> "/"
            "Genel RTSP" -> "/cam/realmonitor?channel=$channel&subtype=${if (sub) 1 else 0}"'''
if old not in s:
    raise SystemExit("RTSP vendor mapping anchor missing; no changes written")
s = s.replace(old, new, 1)

# Explain the common paths in the editable RTSP path field without forcing
# them: users can override any model/firmware-specific path.
s = s.replace(
    'hint = "RTSP yolu (Hikvision: /Streaming/Channels/101; bos = Dahua)"',
    'hint = "RTSP yolu (Hikvision: /Streaming/Channels/101; V380: /live/ch00_0; boş = marka varsayılanı)"',
    1
)
# Add the selector to the active floating-button IP add dialog (not just the legacy form).
old_dialog = '''        val name=EditText(this).apply { hint="Cihaz adı" }
        val host=EditText(this).apply { hint="IP adresi veya alan adı"; setText(initialHost); inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS }'''
new_dialog = '''        val name=EditText(this).apply { hint="Cihaz adı" }
        val brand=Spinner(this).apply {
            adapter=ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, CAMERA_BRANDS)
            setSelection(CAMERA_BRANDS.indexOf("Dahua / Imou").coerceAtLeast(0))
        }
        val host=EditText(this).apply { hint="IP adresi veya alan adı"; setText(initialHost); inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS }'''
if old_dialog not in s: raise SystemExit("Active IP dialog name/host anchor missing")
s=s.replace(old_dialog,new_dialog,1)
s=s.replace('val path=EditText(this).apply { hint="RTSP yolu"; setText("/cam/realmonitor?channel=1&subtype=0") }', 'val path=EditText(this).apply { hint="RTSP yolu (boş = marka varsayılanı)" }', 1)
s=s.replace("listOf(name,host,port,httpPortField,path,channel,user,pass,sub).forEach", "listOf(name,brand,host,port,httpPortField,path,channel,user,pass,sub).forEach", 1)
s=s.replace("|| u.isBlank() || pw.isBlank() || rtsp.isBlank())", "|| u.isBlank() || pw.isBlank())", 1)
s=s.replace('name=deviceName, brand="Dahua / Imou",', 'name=deviceName, brand=brand.selectedItem?.toString() ?: "Genel RTSP",', 1)

if "val brand=Spinner(this)" not in s:
    raise SystemExit("Brand selector was not added to the active IP add dialog")
if 'brand=brand.selectedItem?.toString()' not in s:
    raise SystemExit("Saved camera profile is not using the selected brand")

main.write_text(s, encoding="utf-8")
print("Added Hikvision, XMEye/iCSee, V380, Foscam, Vivotek and additional vendor profiles; corrected Reolink RTSP path.")
