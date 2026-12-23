package com.bulut.kamera

import android.app.AlertDialog
import android.content.Context
import android.os.Handler
import android.os.Looper
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import com.lib.FunSDK
import java.io.File
import java.security.MessageDigest

/** Explicit, short PTZ pulses only. Never sends a movement as part of discovery or reconnection. */
internal class XmeyePtzController(
    private val context: Context,
    private val deviceId: String,
    private val userHandle: () -> Int,
    private val nextSequence: () -> Int,
    private val target: () -> XmeyePtzTarget?
) {
    private val handler = Handler(Looper.getMainLooper())
    private val intType = Int::class.javaPrimitiveType!!
    private var dialog: AlertDialog? = null
    private var status: TextView? = null
    private var movement: Movement? = null
    private var blocked = false
    private var generation = 0
    private var verificationRunning = false
    private data class Movement(val channel: Int, val direction: XmeyePtzCommand, val startSeq: Int, var stopSeq: Int? = null, var uncertain: Boolean = false)

    fun show(): Boolean {
        if (userHandle() < 0 || dialog != null || verificationRunning) return false
        val selected = target() ?: return false
        val version = ++generation
        verificationRunning = true
        Thread {
            val verified = verifiedBinary(context.applicationContext)
            handler.post {
                if (generation != version) return@post
                verificationRunning = false
                if (!verified) {
                    Toast.makeText(context, "Bu FunSDK kitaplığında PTZ hareketi doğrulanmadı.", Toast.LENGTH_LONG).show()
                    return@post
                }
                if (userHandle() >= 0 && target()?.channel == selected.channel) showControls(selected)
            }
        }.start()
        return true
    }

    private fun showControls(selected: XmeyePtzTarget) {
        val reported = selected.reportedDirections
        val body = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            BulutUi.padPx(this, 24, 8, 24, 8)
            addView(BulutUi.label(context, "Kanal ${selected.channel + 1}. Yalnız bu kamerada fiziksel olarak desteklendiğini bildiğiniz işlevleri işaretleyin. Ağ kesilirse durdurma isteğinin ulaştığı garanti edilemez."))
            status = BulutUi.label(context, if (blocked) "Durdurma doğrulanmadı; yeniden bağlanın." else "Hazır")
            addView(requireNotNull(status))
            val horizontal = BulutUi.check(context, "Yatay yön desteği").apply { isChecked = reported.horizontal }
            val vertical = BulutUi.check(context, "Dikey yön desteği").apply { isChecked = reported.vertical }
            val optical = BulutUi.check(context, "Optik yakınlaştırma desteği")
            addView(horizontal)
            addView(vertical)
            addView(optical)
            for (direction in XmeyePtzCommand.values()) {
                addView(BulutUi.button(context, direction.label, onClick = {
                    if (direction.permitted(horizontal.isChecked, vertical.isChecked, optical.isChecked)) {
                        move(selected.channel, direction)
                    } else status?.text = "Önce kameranın ilgili donanım desteğini doğrulayın."
                }))
            }
        }
        val next = BulutUi.dialog(context).setTitle("XMEye PTZ • Kanal ${selected.channel + 1}")
            .setView(ScrollView(context).apply { addView(body) })
            .setNeutralButton("Durdur", null).setNegativeButton("Kapat", null).create()
        dialog = next
        next.setOnDismissListener {
            if (dialog === next) {
                sendStop()
                dialog = null
                status = null
            }
        }
        next.show()
        next.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener { sendStop(retryUncertain = true) }
    }

    private fun move(channel: Int, direction: XmeyePtzCommand) {
        if (blocked || movement != null || dialog == null || userHandle() < 0) return
        if (target()?.channel != channel) {
            status?.text = "Kanal artık hazır değil; kontrolü yeniden açın."
            return
        }
        val item = Movement(channel, direction, nextSequence())
        movement = item
        status?.text = "${direction.label} hareket isteği gönderiliyor…"
        handler.postDelayed({ if (movement === item) sendStop() }, PULSE_MS)
        if (!invoke(item, stop = false, seq = item.startSeq)) sendStop()
    }

    private fun invoke(item: Movement, stop: Boolean, seq: Int): Boolean =
        runCatching {
            val handle = userHandle()
            if (handle < 0) return@runCatching false
            val method = FunSDK::class.java.getMethod("DevPTZControl", intType, String::class.java,
                intType, intType, intType, intType, intType)
            // The target channel and command are frozen for both start and stop.
            val result = method.invoke(null, handle, deviceId, item.channel, item.direction.command,
                if (stop) STOP else START, SPEED, seq)
            result is Number && result.toInt() >= 0
        }.getOrDefault(false)

    private fun sendStop(retryUncertain: Boolean = false) {
        val item = movement ?: return
        if (item.uncertain) {
            if (!retryUncertain) return
            item.uncertain = false
            item.stopSeq = null
        }
        if (item.stopSeq != null) return
        val seq = nextSequence()
        item.stopSeq = seq
        if (!invoke(item, stop = true, seq = seq)) {
            uncertain()
            return
        }
        status?.text = "Durdurma yanıtı bekleniyor…"
        handler.postDelayed({ if (movement === item && item.stopSeq == seq && !item.uncertain) uncertain() }, STOP_TIMEOUT_MS)
    }

    private fun uncertain() {
        blocked = true
        movement?.uncertain = true
        val message = "PTZ durdurma doğrulanamadı. Cihazı kontrol edin; yeniden bağlanmadan yeni hareket gönderilmez."
        status?.text = message
        Toast.makeText(context, message, Toast.LENGTH_LONG).show()
    }

    fun onEvent(what: Int, code: Int, sequence: Int?): Boolean {
        if (what != EVENT_PTZ) return false
        val item = movement ?: return true
        if (sequence == item.stopSeq && item.stopSeq != null) {
            if (code == 0) {
                movement = null
                status?.text = if (blocked) "Durdurma onaylandı; yeni hareket için yeniden bağlanın." else "Durdurma isteği onaylandı"
            } else uncertain()
        } else if (sequence == item.startSeq && code < 0) sendStop()
        return true
    }

    /** Called before native logout. Any pending movement gets a best-effort explicit stop. */
    fun close() {
        ++generation
        verificationRunning = false
        val item = movement
        if (item != null) {
            if (item.stopSeq == null || item.uncertain) sendStop(retryUncertain = true)
            if (movement != null) {
                Toast.makeText(context, "PTZ durdurma yanıtı alınmadan bağlantı kapandı; kamerayı kontrol edin.", Toast.LENGTH_LONG).show()
            }
        }
        handler.removeCallbacksAndMessages(null)
        movement = null
        blocked = false
        val previous = dialog
        dialog = null
        status = null
        previous?.dismiss()
    }

    companion object {
        const val EVENT_PTZ = 5105
        const val START = 0
        const val STOP = 1
        const val SPEED = 2
        const val PULSE_MS = 300L
        const val STOP_TIMEOUT_MS = 3000L
        private const val VERIFIED_ARM64_SHA256 = "0e691cb9c7773c06bfc150635afd18f50e6e702e7b643128ddbeb9316015a858"
        @Volatile private var binaryMatch: Boolean? = null

        private fun verifiedBinary(app: Context): Boolean {
            binaryMatch?.let { return it }
            return runCatching {
                val native = File(app.applicationInfo.nativeLibraryDir, "libFunSDK.so")
                val hash = MessageDigest.getInstance("SHA-256")
                native.inputStream().use { input ->
                    val buffer = ByteArray(64 * 1024)
                    while (true) {
                        val count = input.read(buffer)
                        if (count < 0) break
                        hash.update(buffer, 0, count)
                    }
                }
                val matches = hash.digest().joinToString("") { "%02x".format(it.toInt() and 255) } == VERIFIED_ARM64_SHA256
                binaryMatch = matches
                matches
            }.getOrDefault(false)
        }
    }
}
