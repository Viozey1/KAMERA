package com.bulut.kamera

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
