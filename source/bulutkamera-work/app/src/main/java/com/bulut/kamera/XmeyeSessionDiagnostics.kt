package com.bulut.kamera

import android.app.ActivityManager
import android.app.Application
import android.app.ApplicationExitInfo
import android.content.Context
import android.net.TrafficStats
import android.os.Build
import android.os.Debug
import android.os.Process
import android.os.SystemClock
import java.util.Locale

/** Local diagnostics only. No camera identifiers, credentials, raw SDK logs or telemetry. */
internal class XmeyeSessionDiagnostics(context: Context) {
    private val app = context.applicationContext
    private val manager = app.getSystemService(Context.ACTIVITY_SERVICE) as? ActivityManager
    private val uid = Process.myUid()
    private var started = -1L
    private var rxStart = -1L
    private var txStart = -1L
    private var nativeMarked = false
    private var attempts = 0
    private var firstReadyMs: Long? = null

    fun beginAttempt() {
        if (started < 0) {
            started = SystemClock.elapsedRealtime()
            rxStart = readCounter { TrafficStats.getUidRxBytes(uid) }
            txStart = readCounter { TrafficStats.getUidTxBytes(uid) }
        }
        attempts++
        val manager = this.manager
        if (Build.VERSION.SDK_INT >= 30 && !nativeMarked && manager != null) {
            nativeMarked = runCatching {
                manager.setProcessStateSummary(MARKER.toByteArray(Charsets.UTF_8))
                true
            }.getOrDefault(false)
        }
    }

    fun ready() {
        if (started >= 0 && firstReadyMs == null)
            firstReadyMs = (SystemClock.elapsedRealtime() - started).coerceAtLeast(0)
    }

    fun endAttempt() {
        val manager = this.manager
        if (Build.VERSION.SDK_INT >= 30 && nativeMarked && manager != null) {
            // Clear only the marker this instance successfully installed, after native teardown.
            if (runCatching { manager.setProcessStateSummary(null); true }.getOrDefault(false)) {
                nativeMarked = false
            }
        }
    }

    fun report(ready: Int, queued: Int, opening: Int, failed: Int, total: Int?): String {
        val elapsed = if (started >= 0) (SystemClock.elapsedRealtime() - started).coerceAtLeast(0) else 0
        val rx = readCounter { TrafficStats.getUidRxBytes(uid) }
        val tx = readCounter { TrafficStats.getUidTxBytes(uid) }
        val pss = runCatching { Debug.getPss() }.getOrDefault(-1)
        return buildString {
            appendLine("Android API ${Build.VERSION.SDK_INT} • ${Build.SUPPORTED_ABIS.firstOrNull() ?: "ABI bilinmiyor"}")
            appendLine("Oturum: ${elapsed / 1000} sn • ${attempts} giriş denemesi")
            appendLine("İlk hazır kanal: ${firstReadyMs?.let { "${it / 1000.0} sn" } ?: "henüz yok"}")
            appendLine("Kanallar: $ready hazır, $queued sırada, $opening açılıyor, $failed hatalı")
            appendLine("Bildirilen toplam kanal: ${total ?: "bilinmiyor"}")
            appendLine("Uygulama ağ alımı: ${formatBytes(counterDelta(rxStart, rx))}")
            appendLine("Uygulama ağ gönderimi: ${formatBytes(counterDelta(txStart, tx))}")
            appendLine("Uygulama işlem belleği (PSS): ${if (pss > 0) formatBytes(pss.toLong() * 1024) else "ölçülemedi"}")
            appendLine("Önceki işlem çıkışı: ${previousExit()}")
            append("Ağ sayaçları tüm uygulama UID'sine aittir; sadece XMEye trafiği değildir. RAM anlık ölçümdür.")
        }
    }

    private fun readCounter(block: () -> Long): Long = runCatching(block).getOrDefault(-1)

    private fun previousExit(): String {
        val manager = this.manager
        if (Build.VERSION.SDK_INT < 30 || manager == null) return "Android sürümünde kullanılamıyor"
        return runCatching {
            val processName = Application.getProcessName()
            val last = manager.getHistoricalProcessExitReasons(app.packageName, 0, 16)
                .filter { it.processName == processName }
                .maxByOrNull { it.timestamp }
                ?: return@runCatching "Kayıt yok"
            if (last.processStateSummary?.contentEquals(MARKER.toByteArray(Charsets.UTF_8)) != true) {
                return@runCatching "Son işlemde XMEye işareti yok"
            }
            when (last.reason) {
                ApplicationExitInfo.REASON_CRASH_NATIVE -> "XMEye işaretliyken native çökme kaydı var; nedeni kesinleşmedi"
                ApplicationExitInfo.REASON_CRASH -> "XMEye işaretliyken uygulama çökmesi kaydı var; nedeni kesinleşmedi"
                ApplicationExitInfo.REASON_LOW_MEMORY -> "XMEye işaretliyken düşük bellek nedeniyle kapanma"
                ApplicationExitInfo.REASON_ANR -> "XMEye işaretliyken ANR kaydı var"
                else -> "XMEye işaretliyken başka nedenle kapanma (${last.reason})"
            }
        }.getOrDefault("Sistem geçmişi okunamadı")
    }

    companion object {
        private const val MARKER = "BULUT_XMEYE_SESSION_V1"
        internal fun counterDelta(start: Long, end: Long): Long? =
            if (start < 0 || end < start) null else end - start

        internal fun formatBytes(value: Long?): String = when {
            value == null || value < 0 -> "ölçülemedi"
            value < 1024 -> "$value B"
            value < 1024L * 1024 -> String.format(Locale.US, "%.1f KiB", value / 1024.0)
            else -> String.format(Locale.US, "%.1f MiB", value / (1024.0 * 1024.0))
        }
    }
}
