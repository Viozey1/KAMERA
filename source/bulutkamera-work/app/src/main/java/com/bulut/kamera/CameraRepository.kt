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
        if (password != null || previous == null || previous.serialNumber != profile.serialNumber ||
            previous.username != profile.username || previous.brand != profile.brand || previous.isP2p != profile.isP2p) {
            forgetDahuaRoute(profile.id)
        }
        profiles[profile.id] = profile
        persist(profiles.values.toList())
        if (password != null) savePassword(profile.id, password)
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
        forgetDahuaRoute(cameraId)
    }

    // Cache keys are camera IDs, not reusable network endpoints. A route is
    // never a session and cannot authorize a future connection.
    @Synchronized
    internal fun dahuaRoute(cameraId: String, serial: String, user: String, password: String): DahuaRoute? {
        val profile = all().firstOrNull { it.id == cameraId } ?: return null
        if (!profile.isP2p || profile.brand.equals("XMEye", true) ||
            !profile.serialNumber.equals(serial, true) || profile.username != user ||
            password.isEmpty() || readPassword(cameraId) != password) return null
        return DahuaRoute.decode(prefs.getString(routeKey(cameraId), null))
    }

    @Synchronized
    internal fun rememberDahuaRoute(cameraId: String, serial: String, user: String, password: String, route: DahuaRoute) {
        val profile = all().firstOrNull { it.id == cameraId } ?: return
        if (!profile.isP2p || profile.brand.equals("XMEye", true) ||
            !profile.serialNumber.equals(serial, true) || profile.username != user ||
            password.isEmpty() || readPassword(cameraId) != password) return
        prefs.edit().putString(routeKey(cameraId), route.encode()).apply()
    }

    // Scope playback hints to a camera, channel and requested stream quality.
    // The same credential checks as the connection route apply on every access.
    private fun validDahuaPlaybackIdentity(cameraId: String, serial: String, user: String, password: String): Boolean {
        val profile = all().firstOrNull { it.id == cameraId } ?: return false
        return profile.isP2p && !profile.brand.equals("XMEye", true) && !profile.brand.equals("V380", true) &&
            profile.serialNumber.equals(serial, true) && profile.username == user &&
            password.isNotEmpty() && readPassword(cameraId) == password
    }

    @Synchronized
    internal fun dahuaPlaybackMethod(cameraId: String, serial: String, user: String, password: String,
                                    channel: Int, sub: Boolean): DahuaPlaybackMethod? {
        if (channel !in 1..256 || !validDahuaPlaybackIdentity(cameraId, serial, user, password)) return null
        return prefs.getString(playbackKey(cameraId, channel, sub), null)?.let {
            runCatching { DahuaPlaybackMethod.valueOf(it) }.getOrNull()
        }
    }

    @Synchronized
    internal fun rememberDahuaPlayback(cameraId: String, serial: String, user: String, password: String,
                                      channel: Int, sub: Boolean, method: DahuaPlaybackMethod) {
        if (channel !in 1..256 || !validDahuaPlaybackIdentity(cameraId, serial, user, password)) return
        prefs.edit().putString(playbackKey(cameraId, channel, sub), method.name).apply()
    }

    @Synchronized
    internal fun forgetDahuaPlayback(cameraId: String, channel: Int, sub: Boolean) {
        prefs.edit().remove(playbackKey(cameraId, channel, sub)).apply()
    }

    @Synchronized
    internal fun forgetDahuaRoute(cameraId: String) {
        val editor = prefs.edit().remove(routeKey(cameraId))
        val prefix = playbackPrefix(cameraId)
        prefs.all.keys.filter { it.startsWith(prefix) }.forEach { editor.remove(it) }
        editor.apply()
    }

    private fun playbackPrefix(cameraId: String) = "dahua_playback_v1_" + digest(cameraId) + "_"
    private fun playbackKey(cameraId: String, channel: Int, sub: Boolean) =
        playbackPrefix(cameraId) + channel + if (sub) "_sub" else "_main"

    private fun routeKey(cameraId: String) = "dahua_route_v1_" + digest(cameraId)

    @Synchronized
    fun savePassword(cameraId: String, password: String) {
        require(cameraId.isNotBlank()) { "Kamera kimliği boş olamaz" }
        forgetDahuaRoute(cameraId)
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
        forgetDahuaRoute(cameraId)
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
                .put("deviceType", profile.deviceType))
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
        deviceType = optInt("deviceType", 0)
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
