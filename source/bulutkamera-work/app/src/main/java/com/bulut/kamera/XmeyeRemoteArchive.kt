package com.bulut.kamera

import android.app.AlertDialog
import android.content.Context
import android.os.Handler
import android.os.Looper
import android.widget.LinearLayout
import android.widget.TextView
import com.lib.EUIMSG
import com.lib.FunSDK
import com.video.opengl.GLSurfaceView20

/** One archive dialog and one request/player per live SDK session. Main-thread only. */
internal class XmeyeRemoteArchive(
    private val context: Context,
    private val deviceId: String,
    private val userHandle: () -> Int,
    private val nextSequence: () -> Int,
    private val pauseLive: () -> Boolean,
    private val resumeLive: () -> Unit
) {
    private val handler = Handler(Looper.getMainLooper())
    private val intType = Int::class.javaPrimitiveType!!
    private var dialog: AlertDialog? = null
    private var search: Search? = null
    private var playback: Playback? = null
    private var livePaused = false

    private data class Search(val sequence: Int, val channel: Int, val day: String)
    private data class Playback(val sequence: Int, val status: TextView, var handle: Int = -1, var ready: Boolean = false)

    private fun show(next: AlertDialog) {
        val previous = dialog
        dialog = next
        previous?.dismiss()
        next.setOnDismissListener {
            if (dialog === next) {
                dialog = null
                search = null
                handler.removeCallbacksAndMessages(null)
                endPlayer()
                if (livePaused) {
                    livePaused = false
                    resumeLive()
                }
            }
        }
        next.show()
    }

    fun showSearch(channel: Int) {
        if (userHandle() < 0 || dialog != null) return
        val input = BulutUi.input(context, "Tarih (YYYY-AA-GG)").apply {
            setText(XmeyeArchiveDate.today())
            isSingleLine = true
        }
        val form = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            BulutUi.padPx(this, 24, 8, 24, 8)
            addView(BulutUi.label(context, "Kayıt cihazının yerel tarihini girin."))
            addView(input)
        }
        val next = BulutUi.dialog(context).setTitle("Kanal ${channel + 1} • Geçmiş kayıtlar")
            .setView(form).setPositiveButton("Ara", null).setNegativeButton("Kapat", null).create()
        show(next)
        next.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val day = input.text.toString().trim()
            val parsed = XmeyeArchiveDate.parseDay(day)
            if (parsed == null) input.error = "Tarih YYYY-AA-GG biçiminde olmalı."
            else startSearch(channel, day, parsed)
        }
    }

    private fun startSearch(channel: Int, day: String, parsed: IntArray) {
        if (userHandle() < 0) return
        val request = Search(nextSequence(), channel, day)
        val bytes = runCatching { XmeyeArchiveCodec.query(channel, parsed) }.getOrElse {
            showMessage("Bu FunSDK sürümünde kayıt arama yapısı kullanılamıyor.")
            return
        }
        search = request
        show(BulutUi.dialog(context).setTitle("Kayıtlar aranıyor").setMessage("Kanal ${channel + 1} • $day")
            .setNegativeButton("İptal", null).create())
        val result = runCatching {
            val method = FunSDK::class.java.getMethod("DevFindFile", intType, String::class.java,
                ByteArray::class.java, intType, intType, intType)
            (method.invoke(null, userHandle(), deviceId, bytes, XmeyeArchiveCodec.MAX_FILES, 10_000, request.sequence) as Number).toInt()
        }.getOrDefault(-1)
        if (result < 0) {
            search = null
            showMessage("Kayıt sorgusu başlatılamadı ($result).")
            return
        }
        handler.postDelayed({
            if (search === request) {
                search = null
                showMessage("Kayıt sorgusu zaman aşımına uğradı.")
            }
        }, 15_000L)
    }

    private fun showMessage(message: String) {
        show(BulutUi.dialog(context).setTitle("Geçmiş kayıtlar").setMessage(message)
            .setPositiveButton("Kapat", null).create())
    }

    fun onEvent(what: Int, code: Int, sequence: Int?, sender: Int?, data: ByteArray?): Boolean {
        if (what == 5101) {
            val request = search ?: return true
            if (sequence != request.sequence) return true
            search = null
            handler.removeCallbacksAndMessages(null)
            if (code < 0) showMessage("Cihaz kayıt sorgusunu reddetti ($code).")
            else {
                val result = runCatching { XmeyeArchiveCodec.decode(request.channel, request.day, code, data) }
                result.onSuccess { showResults(request, it) }
                    .onFailure { showMessage("Kayıt listesi SDK biçimiyle uyuşmuyor.") }
            }
            return true
        }
        val player = playback ?: return false
        if (sequence != player.sequence &&
            !(sequence in listOf(null, 0) && sender != null && sender == player.handle && player.handle >= 0)) return false
        when (what) {
            EUIMSG.START_PLAY -> if (code < 0) finishPlayer("Kayıt açılamadı ($code).")
            XmeyeSessionPolicy.BUFFER_END -> {
                player.ready = true
                player.status.text = "Kayıt oynatılıyor"
            }
            5508 -> {
                // The SDK documents periodic playback information for remote clips.
                // This confirms a responding playback session, not the actual displayed frame.
                if (!player.ready) player.status.text = "Kayıt oynatma oturumu çalışıyor"
                player.ready = true
            }
            5509 -> finishPlayer("Kayıt sona erdi.")
            XmeyeSessionPolicy.NET_DISCONNECT, XmeyeSessionPolicy.PLAY_ERROR -> finishPlayer("Kayıt bağlantısı kesildi ($code).")
        }
        return true
    }

    private fun showResults(request: Search, result: XmeyeArchiveCodec.SearchResult) {
        if (result.clips.isEmpty()) {
            showMessage(if (result.rejected > 0) "Cihazın döndürdüğü kayıt bilgileri doğrulanamadı."
                else "Seçilen tarihte kayıt bulunamadı.")
            return
        }
        val notices = buildList {
            if (result.limitReached) add("İlk 128 sonuç")
            if (result.rejected > 0) add("${result.rejected} geçersiz sonuç atlandı")
        }
        val labels = result.clips.map { "${it.start} – ${it.end}" }.toTypedArray()
        show(BulutUi.dialog(context).setTitle(
            "Kanal ${request.channel + 1} • ${result.clips.size} kayıt" +
                if (notices.isEmpty()) "" else "\n" + notices.joinToString(" • ")
        ).setItems(labels) { _, index -> play(result.clips[index]) }
            .setNegativeButton("Kapat", null).create())
    }

    private fun play(clip: XmeyeArchiveCodec.Clip) {
        if (!pauseLive()) {
            showMessage("Önce canlı kaydı durdurun veya kamera bağlantısını kontrol edin.")
            return
        }
        livePaused = true
        try {
            val status = BulutUi.label(context, "Kayıt açılıyor…")
            // bulut:video-begin (sadece video yüzeyi)
            val surface = GLSurfaceView20(context)
            val videoHeight = BulutUi.dpi(context, 220f)
            // bulut:video-end
            val body = LinearLayout(context).apply {
                orientation = LinearLayout.VERTICAL
                addView(surface, LinearLayout.LayoutParams(-1, videoHeight))
                addView(status)
            }
            val next = BulutUi.dialog(context).setTitle("Kanal ${clip.channel + 1} • ${clip.start}")
                .setView(body).setNegativeButton("Canlı yayına dön", null).create()
            show(next)
            val player = Playback(nextSequence(), status)
            playback = player
            handler.post {
                if (playback !== player || dialog !== next) return@post
                player.handle = runCatching {
                    val method = FunSDK::class.java.getMethod("MediaNetRecordPlay", intType,
                        String::class.java, ByteArray::class.java, Any::class.java, intType)
                    (method.invoke(null, userHandle(), deviceId, clip.raw, surface, player.sequence) as Number).toInt()
                }.getOrDefault(-1)
                if (player.handle < 0) finishPlayer("Kayıt oynatma başlatılamadı.")
                else handler.postDelayed({
                    if (playback === player && !player.ready) finishPlayer("Kayıt oynatma zaman aşımına uğradı.")
                }, 20_000L)
            }
        } catch (_: Throwable) {
            showMessage("Kayıt oynatıcı açılamadı. Kapatınca canlı yayına dönülecek.")
        }
    }

    private fun finishPlayer(message: String) {
        val player = playback ?: return
        player.status.text = message
        endPlayer()
    }

    private fun endPlayer() {
        val player = playback
        playback = null
        if (player != null && player.handle >= 0) runCatching { FunSDK.MediaStop(player.handle) }
    }

    /** Session teardown never reopens live streams. */
    fun close() {
        handler.removeCallbacksAndMessages(null)
        search = null
        endPlayer()
        livePaused = false
        val previous = dialog
        dialog = null
        previous?.dismiss()
    }
}
