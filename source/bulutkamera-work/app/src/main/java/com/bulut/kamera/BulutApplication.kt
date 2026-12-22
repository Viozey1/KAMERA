package com.bulut.kamera

import android.app.Activity
import android.app.AlertDialog
import android.app.Application
import android.content.Context
import android.hardware.biometrics.BiometricPrompt
import android.os.Build
import android.os.Bundle
import android.os.CancellationSignal
import android.view.View
import android.view.WindowManager
import android.widget.LinearLayout
import android.widget.EditText
import android.widget.Toast
import android.text.InputType
import java.security.MessageDigest
import java.security.SecureRandom
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.PBEKeySpec

/** Applies privacy and foreground authentication consistently to every in-app screen. */
class BulutApplication : Application(), Application.ActivityLifecycleCallbacks {
    private val started = mutableSetOf<Activity>()
    private var locked = true
    private var lockDialog: AlertDialog? = null
    private var lockOwner: Activity? = null
    private var biometricSignal: CancellationSignal? = null

    override fun onCreate() {
        super.onCreate()
        BulutTokens.dark = settings(this).getString("setting_theme", "light") == "dark"
        registerActivityLifecycleCallbacks(this)
    }

    companion object {
        private fun settings(context: Context) = context.getSharedPreferences("kamera", Context.MODE_PRIVATE)
        private fun security(context: Context) = context.getSharedPreferences("bulut_app_lock", Context.MODE_PRIVATE)
        fun hasPin(context: Context) = security(context).contains("pin_hash")
        fun hasBiometric(context: Context) = hasPin(context) && security(context).getBoolean("biometric", false)

        fun applyPrivacy(activity: Activity) {
            val hide = settings(activity).getBoolean("setting_hide_recents", false)
            if (Build.VERSION.SDK_INT >= 33) activity.setRecentsScreenshotEnabled(!hide)
            else if (hide) activity.window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
            else activity.window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
        }

        private fun pinInput(activity: Activity, prompt: String): EditText =
            BulutUi.input(activity, prompt).apply {
                inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_VARIATION_PASSWORD
                isSingleLine = true
                filters = arrayOf(android.text.InputFilter.LengthFilter(12))
                if (Build.VERSION.SDK_INT >= 26) importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
            }

        private fun derive(pin: String, salt: ByteArray, algorithm: String): ByteArray {
            val spec = PBEKeySpec(pin.toCharArray(), salt, 210_000, 256)
            return try { SecretKeyFactory.getInstance(algorithm).generateSecret(spec).encoded }
            finally { spec.clearPassword() }
        }

        private fun verifyPin(context: Context, pin: String): Boolean {
            val prefs = security(context)
            if (System.currentTimeMillis() < prefs.getLong("retry_after", 0L)) return false
            val match = runCatching {
                val hash = android.util.Base64.decode(prefs.getString("pin_hash", "").orEmpty(), android.util.Base64.NO_WRAP)
                val salt = android.util.Base64.decode(prefs.getString("pin_salt", "").orEmpty(), android.util.Base64.NO_WRAP)
                val algorithm = prefs.getString("pin_algorithm", "PBKDF2WithHmacSHA1").orEmpty()
                MessageDigest.isEqual(hash, derive(pin, salt, algorithm))
            }.getOrDefault(false)
            if (match) {
                prefs.edit().remove("failed").remove("retry_after").apply()
            } else {
                val failed = prefs.getInt("failed", 0) + 1
                prefs.edit().putInt("failed", if (failed >= 5) 0 else failed)
                    .putLong("retry_after", if (failed >= 5) System.currentTimeMillis() + 30_000L else 0L).commit()
            }
            return match
        }

        private fun pinError(context: Context): String =
            if (System.currentTimeMillis() < security(context).getLong("retry_after", 0L))
                "Çok fazla deneme. 30 saniye bekleyin." else "PIN yanlış."

        fun editPin(activity: Activity, changed: () -> Unit) {
            val exists = hasPin(activity)
            val body = BulutUi.column(activity, pad = 12f)
            val old = pinInput(activity, "Mevcut PIN")
            val first = pinInput(activity, "Yeni PIN (6–12 rakam)")
            val second = pinInput(activity, "Yeni PIN tekrar")
            if (exists) body.addView(old)
            body.addView(first)
            body.addView(second)
            val dialog = BulutUi.dialog(activity).setTitle(if (exists) "PIN değiştir" else "PIN oluştur")
                .setMessage("PIN uygulamayı açarken istenir. Unutursanız kayıtlı verileri kaybetmeden sıfırlamak mümkün olmayabilir.")
                .setView(body).setPositiveButton("Kaydet", null).setNegativeButton("Vazgeç", null)
                .apply { if (exists) setNeutralButton("Kilidi kaldır", null) }.create()
            dialog.setOnShowListener {
                dialog.window?.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
                dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
                    val pin = first.text.toString()
                    if (!pin.matches(Regex("[0-9]{6,12}")) || pin != second.text.toString()) {
                        second.error = "6–12 rakam girin ve aynı PIN'i tekrar yazın."
                        return@setOnClickListener
                    }
                    if (exists && !verifyPin(activity, old.text.toString())) {
                        old.error = pinError(activity)
                        return@setOnClickListener
                    }
                    val salt = ByteArray(16).also { SecureRandom().nextBytes(it) }
                    val algorithm = if (Build.VERSION.SDK_INT >= 26) "PBKDF2WithHmacSHA256" else "PBKDF2WithHmacSHA1"
                    val hash = runCatching { derive(pin, salt, algorithm) }.getOrElse {
                        first.error = "PIN güvenli biçimde kaydedilemedi."
                        return@setOnClickListener
                    }
                    val saved = security(activity).edit()
                        .putString("pin_salt", android.util.Base64.encodeToString(salt, android.util.Base64.NO_WRAP))
                        .putString("pin_hash", android.util.Base64.encodeToString(hash, android.util.Base64.NO_WRAP))
                        .putString("pin_algorithm", algorithm).remove("failed").remove("retry_after").commit()
                    if (!saved) {
                        first.error = "PIN kaydedilemedi."
                        return@setOnClickListener
                    }
                    (activity.application as BulutApplication).locked = false
                    dialog.dismiss()
                    changed()
                }
                if (exists) dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener {
                    if (!verifyPin(activity, old.text.toString())) {
                        old.error = pinError(activity)
                        return@setOnClickListener
                    }
                    if (security(activity).edit().clear().commit()) {
                        (activity.application as BulutApplication).locked = false
                        dialog.dismiss()
                        changed()
                    } else old.error = "Kilit kaldırılamadı."
                }
            }
            dialog.show()
        }

        fun editBiometric(activity: Activity, changed: () -> Unit) {
            if (!hasPin(activity)) {
                Toast.makeText(activity, "Önce yedek PIN oluşturun.", Toast.LENGTH_LONG).show()
                return
            }
            if (hasBiometric(activity)) {
                security(activity).edit().putBoolean("biometric", false).apply()
                changed()
                return
            }
            if (Build.VERSION.SDK_INT < 28) {
                Toast.makeText(activity, "Biyometrik kilit Android 9 ve üzerini gerektirir.", Toast.LENGTH_LONG).show()
                return
            }
            val signal = CancellationSignal()
            authenticate(activity, signal, {
                if (!activity.isFinishing && !activity.isDestroyed && hasPin(activity)) {
                    security(activity).edit().putBoolean("biometric", true).apply()
                    changed()
                }
            }) { message -> Toast.makeText(activity, message, Toast.LENGTH_LONG).show() }
        }

        @android.annotation.TargetApi(28)
        private fun authenticate(activity: Activity, signal: CancellationSignal, success: () -> Unit, error: (String) -> Unit) {
            runCatching {
                val prompt = BiometricPrompt.Builder(activity)
                    .setTitle("Bulut Kamera")
                    .setSubtitle("Cihazınızda kayıtlı biyometrik yöntemi kullanın")
                    .setNegativeButton("Vazgeç", activity.mainExecutor) { _, _ -> signal.cancel() }
                    .build()
                prompt.authenticate(signal, activity.mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
                    override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) { success() }
                    override fun onAuthenticationError(errorCode: Int, errString: CharSequence) { error(errString.toString()) }
                })
            }.onFailure { error("Biyometrik doğrulama kullanılamıyor.") }
        }
    }

    override fun onActivityCreated(activity: Activity, state: Bundle?) {
        applyPrivacy(activity)
        BulutUi.applyContentTheme(activity)
    }
    override fun onActivityStarted(activity: Activity) {
        started.add(activity)
        applyPrivacy(activity)
        if (locked && hasPin(activity)) activity.findViewById<View>(android.R.id.content)?.visibility = View.INVISIBLE
    }
    override fun onActivityResumed(activity: Activity) {
        applyPrivacy(activity)
        if (!locked || !hasPin(activity)) {
            activity.findViewById<View>(android.R.id.content)?.visibility = View.VISIBLE
            return
        }
        activity.findViewById<View>(android.R.id.content)?.visibility = View.INVISIBLE
        if (lockOwner === activity && lockDialog?.isShowing == true) return
        dismissLock()
        val pin = pinInput(activity, "PIN")
        val body = BulutUi.column(activity, pad = 12f).apply { addView(pin) }
        val dialog = BulutUi.dialog(activity).setTitle("Uygulama kilitli")
            .setMessage("Devam etmek için kimliğinizi doğrulayın.")
            .setView(body).setCancelable(false)
            .setPositiveButton("Kilidi aç", null)
            .setNegativeButton("Çık") { _, _ -> activity.finishAffinity() }
            .apply { if (hasBiometric(activity) && Build.VERSION.SDK_INT >= 28) setNeutralButton("Biyometri", null) }
            .create()
        lockOwner = activity
        lockDialog = dialog
        dialog.setOnShowListener {
            dialog.window?.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
                if (verifyPin(activity, pin.text.toString())) unlock(activity)
                else { pin.text?.clear(); pin.error = pinError(activity) }
            }
            if (hasBiometric(activity) && Build.VERSION.SDK_INT >= 28) {
                dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener {
                    biometricSignal?.cancel()
                    val signal = CancellationSignal()
                    biometricSignal = signal
                    authenticate(activity, signal, {
                        if (lockOwner === activity && lockDialog === dialog && !signal.isCanceled) unlock(activity)
                    }) { message -> if (lockOwner === activity) pin.error = message }
                }
            }
        }
        dialog.show()
    }

    private fun unlock(activity: Activity) {
        locked = false
        dismissLock()
        activity.findViewById<View>(android.R.id.content)?.visibility = View.VISIBLE
    }

    private fun dismissLock() {
        biometricSignal?.cancel()
        biometricSignal = null
        lockDialog?.dismiss()
        lockDialog = null
        lockOwner = null
    }

    override fun onActivityPaused(activity: Activity) {}
    override fun onActivityStopped(activity: Activity) {
        started.remove(activity)
        if (lockOwner === activity) dismissLock()
        if (started.isEmpty() && hasPin(activity)) {
            locked = true
            activity.findViewById<View>(android.R.id.content)?.visibility = View.INVISIBLE
        }
    }
    override fun onActivitySaveInstanceState(activity: Activity, state: Bundle) {}
    override fun onActivityDestroyed(activity: Activity) {
        started.remove(activity)
        if (lockOwner === activity) dismissLock()
    }
}
