package com.bulut.kamera

import android.content.Context
import android.content.SharedPreferences
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.nio.charset.StandardCharsets
import java.security.KeyStore
import java.security.MessageDigest
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Local camera-profile storage.
 *
 * Non-secret profile fields are stored in SharedPreferences. Each camera
 * password is encrypted independently with AES-GCM and an Android Keystore key.
 * This class does not imply that camera credentials or RTSP traffic are protected
 * while being sent to the camera; that depends on the camera protocol.
 */
class CameraRepository(context: Context) {
    private val appContext = context.applicationContext
    private val prefs: SharedPreferences =
        appContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    @Synchronized
    fun all(): List<CameraProfile> {
        val raw = prefs.getString(PROFILES_KEY, null) ?: return emptyList()
        return runCatching {
            val array = JSONArray(raw)
            buildList {
                for (index in 0 until array.length()) {
                    val item = array.optJSONObject(index) ?: continue
                    runCatching { item.toProfile() }.getOrNull()?.let(::add)
                }
            }
        }.getOrDefault(emptyList())
            .sortedWith(compareByDescending<CameraProfile> { it.isFavorite }.thenBy { it.name.lowercase() })
    }

    @Synchronized
    fun upsert(profile: CameraProfile, password: String? = null) {
        val profiles = all().associateBy { it.id }.toMutableMap()
        val previous = profiles[profile.id]
        val connectionChanged = previous != null && (previous.supportsRouteMemory() || profile.supportsRouteMemory()) &&
            (!previous.sameConnection(profile) || (password != null && readPassword(profile.id) != password))
        profiles[profile.id] = if (connectionChanged) profile.clearRouteMemory().copy(
            channelsJson = "", channelsFetchedAt = 0
        ) else profile
        persist(profiles.values.toList())
        if (password != null) writePassword(profile.id, password)
    }

    /** Merge only into the same existing connection; never revive deleted/edited profiles. */
    @Synchronized
    internal fun updateConnectionProfile(expected: CameraProfile, password: String, update: (CameraProfile) -> CameraProfile): CameraProfile? {
        val profiles = all().associateBy { it.id }.toMutableMap()
        val current = profiles[expected.id] ?: return null
        if (!current.sameConnection(expected) || readPassword(expected.id) != password) return null
        val updated = update(current)
        profiles[expected.id] = updated
        persist(profiles.values.toList())
        return updated
    }

    @Synchronized
    fun setFavorite(cameraId: String, favorite: Boolean): Boolean {
        val profiles = all().toMutableList()
        val index = profiles.indexOfFirst { it.id == cameraId }
        if (index < 0) return false
        profiles[index] = profiles[index].copy(isFavorite = favorite)
        persist(profiles)
        return true
    }

    @Synchronized
    fun delete(cameraId: String) {
        persist(all().filterNot { it.id == cameraId })
        deletePassword(cameraId)
    }

    @Synchronized
    fun savePassword(cameraId: String, password: String) {
        val current = all().firstOrNull { it.id == cameraId }
        if (current != null && current.supportsRouteMemory() && readPassword(cameraId) != password) {
            persist(all().map { if (it.id == cameraId) it.clearRouteMemory().copy(channelsJson = "", channelsFetchedAt = 0) else it })
        }
        writePassword(cameraId, password)
    }

    private fun writePassword(cameraId: String, password: String) {
        require(cameraId.isNotBlank()) { "Kamera kimliği boş olamaz" }
        val key = passwordKey(cameraId)
        if (password.isEmpty()) {
            prefs.edit().remove(key).apply()
            return
        }
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey(cameraId))
        val encrypted = cipher.iv + cipher.doFinal(password.toByteArray(StandardCharsets.UTF_8))
        prefs.edit().putString(key, Base64.encodeToString(encrypted, Base64.NO_WRAP)).apply()
    }

    @Synchronized
    fun readPassword(cameraId: String): String {
        val encoded = prefs.getString(passwordKey(cameraId), null) ?: return ""
        return runCatching {
            val packed = Base64.decode(encoded, Base64.NO_WRAP)
            require(packed.size > IV_SIZE) { "Şifreli parola verisi geçersiz" }
            val iv = packed.copyOfRange(0, IV_SIZE)
            val ciphertext = packed.copyOfRange(IV_SIZE, packed.size)
            val cipher = Cipher.getInstance(TRANSFORMATION)
            cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(cameraId), GCMParameterSpec(TAG_BITS, iv))
            String(cipher.doFinal(ciphertext), StandardCharsets.UTF_8)
        }.getOrDefault("")
    }

    @Synchronized
    fun deletePassword(cameraId: String) {
        prefs.edit().remove(passwordKey(cameraId)).apply()
        runCatching {
            val keyStore = KeyStore.getInstance(ANDROID_KEYSTORE).apply { load(null) }
            keyStore.deleteEntry(keyAlias(cameraId))
        }
    }

    private fun persist(profiles: List<CameraProfile>) {
        val array = JSONArray()
        profiles.distinctBy { it.id }.forEach { profile ->
            array.put(JSONObject()
                .put("id", profile.id)
                .put("name", profile.name)
                .put("brand", profile.brand)
                .put("host", profile.host)
                .put("rtspPort", profile.rtspPort)
                .put("username", profile.username)
                .put("rtspPath", profile.rtspPath)
                .put("channel", profile.channel)
                .put("useSubStream", profile.useSubStream)
                .put("isFavorite", profile.isFavorite)
                .put("isP2p", profile.isP2p)
                .put("serialNumber", profile.serialNumber)
                .put("relay", profile.relay)
                .put("p2pType", profile.p2pType)
                .put("p2pMode", profile.p2pMode)
                .put("p2pApp", profile.p2pApp)
                .put("channelsJson", profile.channelsJson)
                .put("httpPort", profile.httpPort)
                .put("deviceUserId", profile.deviceUserId)
                .put("deviceType", profile.deviceType)
                .put("routeVerifiedAt", profile.routeVerifiedAt)
                .put("routeFailCount", profile.routeFailCount)
                .put("directTransport", profile.directTransport)
                .put("directPath", profile.directPath)
                .put("channelsFetchedAt", profile.channelsFetchedAt)
                .put("directRouteChannel", profile.directRouteChannel)
                .put("directRouteSubStream", profile.directRouteSubStream))
        }
        prefs.edit().putString(PROFILES_KEY, array.toString()).apply()
    }

    private fun JSONObject.toProfile() = CameraProfile(
        id = getString("id"),
        name = getString("name"),
        brand = optString("brand", "Genel RTSP"),
        host = getString("host"),
        rtspPort = optInt("rtspPort", 554),
        username = optString("username", "admin"),
        rtspPath = optString("rtspPath", ""),
        channel = optInt("channel", 1),
        useSubStream = optBoolean("useSubStream", true),
        isFavorite = optBoolean("isFavorite", false),
        isP2p = optBoolean("isP2p", false),
        serialNumber = optString("serialNumber", ""),
        relay = optBoolean("relay", false),
        p2pType = optInt("p2pType", 1),
        p2pMode = optInt("p2pMode", if (optBoolean("relay", false)) 1 else 0),
        p2pApp = optString("p2pApp", ""),
        channelsJson = optString("channelsJson", ""),
        httpPort = optInt("httpPort", 80),
        deviceUserId = optString("deviceUserId", ""),
        deviceType = optInt("deviceType", 0),
        routeVerifiedAt = optLong("routeVerifiedAt", 0),
        routeFailCount = optInt("routeFailCount", 0),
        directTransport = optString("directTransport", ""),
        directPath = optString("directPath", ""),
        channelsFetchedAt = optLong("channelsFetchedAt", 0),
        directRouteChannel = optInt("directRouteChannel", 0),
        directRouteSubStream = optBoolean("directRouteSubStream", true)
    )

    private fun getOrCreateKey(cameraId: String): SecretKey {
        val keyStore = KeyStore.getInstance(ANDROID_KEYSTORE).apply { load(null) }
        (keyStore.getKey(keyAlias(cameraId), null) as? SecretKey)?.let { return it }

        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEYSTORE)
        generator.init(
            KeyGenParameterSpec.Builder(
                keyAlias(cameraId),
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setRandomizedEncryptionRequired(true)
                .build()
        )
        return generator.generateKey()
    }

    private fun passwordKey(cameraId: String) = PASSWORD_PREFIX + digest(cameraId)
    private fun keyAlias(cameraId: String) = KEY_ALIAS_PREFIX + digest(cameraId)

    private fun digest(value: String): String =
        MessageDigest.getInstance("SHA-256")
            .digest(value.toByteArray(StandardCharsets.UTF_8))
            .joinToString("") { "%02x".format(it.toInt() and 0xff) }

    companion object {
        private const val PREFS_NAME = "bulut_kamera_profiles"
        private const val PROFILES_KEY = "profiles_json"
        private const val PASSWORD_PREFIX = "password_"
        private const val KEY_ALIAS_PREFIX = "bulut_kamera_camera_"
        private const val ANDROID_KEYSTORE = "AndroidKeyStore"
        private const val TRANSFORMATION = "AES/GCM/NoPadding"
        private const val IV_SIZE = 12
        private const val TAG_BITS = 128
    }
}
