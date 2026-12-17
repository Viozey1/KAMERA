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
main.write_text(s, encoding="utf-8")
print("Added Hikvision, XMEye/iCSee, V380, Foscam, Vivotek and additional vendor profiles; corrected Reolink RTSP path.")
