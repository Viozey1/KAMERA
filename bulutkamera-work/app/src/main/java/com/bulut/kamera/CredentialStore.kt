package com.bulut.kamera

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Kamera parolalarını Android Keystore tarafından korunan AES-GCM anahtarıyla şifreler. */
object CredentialStore {
    private const val PREFS = "kamera"
    private const val ENCRYPTED_PASSWORD = "pass_enc"
    private const val LEGACY_PASSWORD = "pass"
    private const val KEY_ALIAS = "bulut_kamera_credentials_v1"
    private const val TRANSFORMATION = "AES/GCM/NoPadding"

    @Synchronized
    fun read(context: Context): String {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val encrypted = prefs.getString(ENCRYPTED_PASSWORD, null)
        if (!encrypted.isNullOrBlank()) {
            return try {
                val packed = Base64.decode(encrypted, Base64.NO_WRAP)
                require(packed.size > 12) { "Şifreli parola verisi geçersiz" }
                val iv = packed.copyOfRange(0, 12)
                val ciphertext = packed.copyOfRange(12, packed.size)
                val cipher = Cipher.getInstance(TRANSFORMATION)
                cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), GCMParameterSpec(128, iv))
                String(cipher.doFinal(ciphertext), Charsets.UTF_8)
            } catch (_: Exception) {
                ""
            }
        }

        // Eski sürümde düz metin saklanan parolayı bir kez şifreleyip eski alanı sil.
        val legacy = prefs.getString(LEGACY_PASSWORD, null) ?: return ""
        if (legacy.isNotEmpty()) {
            try {
                save(context, legacy)
            } catch (_: Exception) {
                // Keep the legacy value for this session if Keystore migration fails.
            }
        }
        return legacy
    }

    @Synchronized
    fun save(context: Context, password: String) {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        if (password.isEmpty()) {
            prefs.edit().remove(ENCRYPTED_PASSWORD).remove(LEGACY_PASSWORD).apply()
            return
        }
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
        val encrypted = cipher.iv + cipher.doFinal(password.toByteArray(Charsets.UTF_8))
        prefs.edit()
            .putString(ENCRYPTED_PASSWORD, Base64.encodeToString(encrypted, Base64.NO_WRAP))
            .remove(LEGACY_PASSWORD)
            .apply()
    }

    private fun getOrCreateKey(): SecretKey {
        val keyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (keyStore.getKey(KEY_ALIAS, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(
            KeyGenParameterSpec.Builder(
                KEY_ALIAS,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setRandomizedEncryptionRequired(true)
                .build()
        )
        return generator.generateKey()
    }
}
