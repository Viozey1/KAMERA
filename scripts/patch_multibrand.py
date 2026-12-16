from pathlib import Path

root = Path("source/bulutkamera-work")
profile = root / "app/src/main/java/com/bulut/kamera/CameraProfile.kt"
repo = root / "app/src/main/java/com/bulut/kamera/CameraRepository.kt"
main = root / "app/src/main/java/com/bulut/kamera/MainActivity.kt"

s = profile.read_text(encoding="utf-8")
if "val brand: String" not in s:
    s = s.replace('    val name: String,\n', '    val name: String,\n    val brand: String = "Genel RTSP",\n', 1)
profile.write_text(s, encoding="utf-8")

s = repo.read_text(encoding="utf-8")
if '.put("brand", profile.brand)' not in s:
    s = s.replace('.put("name", profile.name)\n', '.put("name", profile.name)\n                .put("brand", profile.brand)\n', 1)
if 'brand = optString("brand"' not in s:
    s = s.replace('        name = getString("name"),\n', '        name = getString("name"),\n        brand = optString("brand", "Genel RTSP"),\n', 1)
repo.write_text(s, encoding="utf-8")

s = main.read_text(encoding="utf-8")
def replace_once(old, new):
    global s
    if old not in s:
        raise SystemExit(f"Missing expected source anchor: {old[:100]!r}")
    s = s.replace(old, new, 1)

if "import android.widget.Spinner" not in s:
    replace_once("import android.widget.ScrollView\n", "import android.widget.ScrollView\nimport android.widget.Spinner\nimport android.widget.ArrayAdapter\n")
s = s.replace("private const val MAX_SIMULTANEOUS_CAMERAS = 4", "private const val MAX_SIMULTANEOUS_CAMERAS = 9", 1)
if "private lateinit var brandSpinner: Spinner" not in s:
    replace_once("    private lateinit var cameraNameInput: EditText\n", "    private lateinit var cameraNameInput: EditText\n    private lateinit var brandSpinner: Spinner\n")
if "brandSpinner = Spinner(this)" not in s:
    replace_once("        cameraNameInput = EditText(this).apply {\n", """        brandSpinner = Spinner(this).apply {
            adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, CAMERA_BRANDS)
        }
        cameraNameInput = EditText(this).apply {
""")
replace_once("listOf(modeGroup, serialInput, relayCheck, cameraNameInput, hostInput, portInput, rtspPathInput, channelInput,", "listOf(modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner, hostInput, portInput, rtspPathInput, channelInput,")
if 'brand = brandSpinner.selectedItem' not in s:
    replace_once("                name = name,\n                host = host,", '                name = name,\n                brand = brandSpinner.selectedItem?.toString() ?: "Genel RTSP",\n                host = host,')
if 'brandSpinner.setSelection(CAMERA_BRANDS.indexOf(profile.brand)' not in s:
    replace_once("                    cameraNameInput.setText(profile.name)\n", "                    cameraNameInput.setText(profile.name)\n                    brandSpinner.setSelection(CAMERA_BRANDS.indexOf(profile.brand).coerceAtLeast(0))\n")
replace_once("            columnCount = 2", "            columnCount = 3")
replace_once("GridLayout.spec(index / 2, 1f),\n                GridLayout.spec(index % 2, 1f)", "GridLayout.spec(index / 3, 1f),\n                GridLayout.spec(index % 3, 1f)")
if "profile.channel, profile.useSubStream, profile.rtspPath, profile.brand" not in s:
    replace_once("profile.channel, profile.useSubStream, profile.rtspPath\n", "profile.channel, profile.useSubStream, profile.rtspPath, profile.brand\n")
replace_once("channel: Int, sub: Boolean, pathOverride: String? = null\n", 'channel: Int, sub: Boolean, pathOverride: String? = null, brand: String = "Genel RTSP"\n')
replace_once('        } ?: "/cam/realmonitor?channel=$channel&subtype=${if (sub) 1 else 0}"\n', '''        } ?: when (brand) {
            "Dahua / Imou" -> "/cam/realmonitor?channel=$channel&subtype=${if (sub) 1 else 0}"
            "Hikvision / HiLook" -> "/Streaming/Channels/${channel * 100 + if (sub) 2 else 1}"
            "XMEye / iCSee" -> "/user=${Uri.encode(user)}_password=${Uri.encode(pass)}_channel=${channel}_stream=${if (sub) 1 else 0}.sdp?real_stream"
            "Uniview" -> "/media/video$channel/stream${if (sub) 2 else 1}"
            "Reolink" -> "/h264Preview_${channel}0${if (sub) 1 else 0}"
            "Axis" -> "/axis-media/media.amp?camera=$channel"
            "TP-Link Tapo" -> if (sub) "/stream2" else "/stream1"
            else -> "/cam/realmonitor?channel=$channel&subtype=${if (sub) 1 else 0}"
        }
''')
if "private val CAMERA_BRANDS" not in s:
    replace_once("    companion object { private const val MAX_SIMULTANEOUS_CAMERAS = 9 }", """    companion object {
        private const val MAX_SIMULTANEOUS_CAMERAS = 9
        private val CAMERA_BRANDS = listOf("Genel RTSP", "Dahua / Imou", "Hikvision / HiLook", "XMEye / iCSee", "Uniview", "Reolink", "Axis", "TP-Link Tapo")
    }""")
replace_once("(150 * resources.displayMetrics.density).toInt()", "(120 * resources.displayMetrics.density).toInt()")
s = s.replace("Çoklu canlı görüntüle (en fazla 4)", "Çoklu canlı görüntüle (en fazla 9)")
replace_once("buildRtspUrl(host, port, user, pass, channel, sub, pathOverride)", 'buildRtspUrl(host, port, user, pass, channel, sub, pathOverride, brandSpinner.selectedItem?.toString() ?: "Genel RTSP")')
main.write_text(s, encoding="utf-8")
print("Applied multi-brand RTSP presets and up-to-nine-camera grid.")
