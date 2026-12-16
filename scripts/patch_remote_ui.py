from pathlib import Path

root = Path("source/bulutkamera-work")
main = root / "app/src/main/java/com/bulut/kamera/MainActivity.kt"
config = root / "app/src/main/java/com/bulut/kamera/RemoteUiConfig.kt"
s = main.read_text(encoding="utf-8")

config.write_text(r'''package com.bulut.kamera

import android.content.Context
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/** Runtime presentation settings. These values can change without publishing a new APK. */
data class RemoteUiSettings(
    val appTitle: String = "Bulut Kamera",
    val updateButtonText: String = "Güncellemeleri kontrol et",
    val connectButtonText: String = "Bağlan",
    val multiViewButtonText: String = "Çoklu canlı görüntüle",
    val gridColumns: Int = 0,
    val maxChannels: Int = 9,
    val tileHeightDp: Int = 165,
    val showSavedCameras: Boolean = true,
    val showBrandSelector: Boolean = true,
    val showAdvancedFields: Boolean = true
) {
    companion object {
        fun parse(json: JSONObject): RemoteUiSettings = RemoteUiSettings(
            appTitle = json.optString("appTitle", "Bulut Kamera").take(48),
            updateButtonText = json.optString("updateButtonText", "Güncellemeleri kontrol et").take(64),
            connectButtonText = json.optString("connectButtonText", "Bağlan").take(32),
            multiViewButtonText = json.optString("multiViewButtonText", "Çoklu canlı görüntüle").take(48),
            gridColumns = json.optInt("gridColumns", 0).coerceIn(0, 3),
            maxChannels = json.optInt("maxChannels", 9).coerceIn(1, 9),
            tileHeightDp = json.optInt("tileHeightDp", 165).coerceIn(100, 360),
            showSavedCameras = json.optBoolean("showSavedCameras", true),
            showBrandSelector = json.optBoolean("showBrandSelector", true),
            showAdvancedFields = json.optBoolean("showAdvancedFields", true)
        )
    }
}

object RemoteUiConfig {
    private const val CONFIG_URL = "https://raw.githubusercontent.com/Viozey1/KAMERA/main/remote-ui.json"
    private const val PREFS = "remote_ui"
    private const val KEY_JSON = "config_json"

    fun loadCached(context: Context): RemoteUiSettings? = runCatching {
        val raw = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY_JSON, null)
            ?: return null
        RemoteUiSettings.parse(JSONObject(raw))
    }.getOrNull()

    fun refresh(context: Context): RemoteUiSettings? {
        val connection = (URL(CONFIG_URL).openConnection() as HttpURLConnection).apply {
            connectTimeout = 5000
            readTimeout = 7000
            setRequestProperty("User-Agent", "BulutKamera-Android")
            setRequestProperty("Cache-Control", "no-cache")
        }
        return try {
            if (connection.responseCode !in 200..299) return null
            val raw = connection.inputStream.bufferedReader().use { it.readText() }
            val parsed = RemoteUiSettings.parse(JSONObject(raw))
            context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit().putString(KEY_JSON, raw).apply()
            parsed
        } finally {
            connection.disconnect()
        }
    }
}
''', encoding="utf-8")

if "private var remoteUiSettings = RemoteUiSettings()" not in s:
    anchor = "    private var discoveredDahuaChannels: List<DahuaChannelDiscovery.Channel> = emptyList()"
    if anchor not in s:
        raise SystemExit("Remote UI settings field insertion point missing")
    s = s.replace(anchor, anchor + "\n    private var remoteUiSettings = RemoteUiSettings()", 1)

if "refreshRemoteUiSettings()" not in s:
    anchor = "        renderSavedCameras()"
    if anchor not in s:
        raise SystemExit("Remote UI refresh insertion point missing")
    s = s.replace(anchor, anchor + "\n        remoteUiSettings = RemoteUiConfig.loadCached(this) ?: RemoteUiSettings()\n        applyRemoteUiSettings()\n        refreshRemoteUiSettings()", 1)

methods = r'''
    private fun applyRemoteUiSettings() {
        if (!::updateBtn.isInitialized) return
        updateBtn.text = remoteUiSettings.updateButtonText
        connectBtn.text = remoteUiSettings.connectButtonText
        multiViewBtn.text = remoteUiSettings.multiViewButtonText
        savedCamerasView.visibility = if (remoteUiSettings.showSavedCameras) View.VISIBLE else View.GONE
        brandSpinner.visibility = if (remoteUiSettings.showBrandSelector) View.VISIBLE else View.GONE
        rtspPathInput.visibility = if (remoteUiSettings.showAdvancedFields) View.VISIBLE else View.GONE
        portInput.visibility = if (remoteUiSettings.showAdvancedFields) View.VISIBLE else View.GONE
        dvripTestBtn.visibility = if (remoteUiSettings.showAdvancedFields) View.VISIBLE else View.GONE
        title = remoteUiSettings.appTitle
    }

    private fun refreshRemoteUiSettings() {
        Thread {
            val latest = runCatching { RemoteUiConfig.refresh(this) }.getOrNull()
            if (latest != null) runOnUiThread {
                remoteUiSettings = latest
                applyRemoteUiSettings()
            }
        }.start()
    }

'''
if "private fun applyRemoteUiSettings()" not in s:
    anchor = "    private fun checkForAppUpdate() {"
    if anchor not in s:
        raise SystemExit("Remote UI methods insertion point missing")
    s = s.replace(anchor, methods + anchor, 1)

s = s.replace(
    "val profiles = cameraRepository.all().take(remoteUiSettings.maxChannels)",
    "val profiles = cameraRepository.all().take(MAX_SIMULTANEOUS_CAMERAS)",
    1
)
s = s.replace(
    'val streams = channels.ifEmpty { listOf(DahuaChannelDiscovery.Channel(1, "Kanal 1")) }\n            .take(MAX_SIMULTANEOUS_CAMERAS)',
    'val streams = channels.ifEmpty { listOf(DahuaChannelDiscovery.Channel(1, "Kanal 1")) }\n            .take(remoteUiSettings.maxChannels)',
    1
)
s = s.replace(
    "val columns = kotlin.math.ceil(kotlin.math.sqrt(streams.size.toDouble())).toInt().coerceAtLeast(1)",
    "val columns = (if (remoteUiSettings.gridColumns > 0) remoteUiSettings.gridColumns else kotlin.math.ceil(kotlin.math.sqrt(streams.size.toDouble())).toInt()).coerceAtLeast(1).coerceAtMost(streams.size)",
    1
)
s = s.replace(
    "val tileHeight = ((if (streams.size == 1) 240 else 165) * resources.displayMetrics.density).toInt()",
    "val tileHeight = ((if (streams.size == 1) maxOf(200, remoteUiSettings.tileHeightDp) else remoteUiSettings.tileHeightDp) * resources.displayMetrics.density).toInt()",
    1
)
update_click = 'setOnClickListener { checkForAppUpdate() }'
if update_click in s:
    s = s.replace(update_click, 'setOnClickListener { checkForAppUpdate(); refreshRemoteUiSettings() }', 1)

main.write_text(s, encoding="utf-8")
print("Added remote UI configuration fetch/cache and runtime grid/layout settings.")

import runpy
runpy.run_path("scripts/patch_p2p_profiles.py")
