package com.bulut.kamera

import android.content.ContentValues
import android.content.Context
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMetadataRetriever
import android.os.Build
import android.os.Environment
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import android.widget.Toast
import com.lib.FunSDK
import java.io.File
import java.util.UUID

/**
 * One explicitly requested camera recording at a time. SDK writes an app-private
 * temporary MP4. Only a finalized, readable video is published to MediaStore.
 * All state and native calls are on the main thread; copying is off that thread.
 */
internal class XmeyeNativeRecording(
    context: Context,
    private val nextSequence: () -> Int
) {
    private val app = context.applicationContext
    private val handler = Handler(Looper.getMainLooper())
    private val directory = File(app.cacheDir, "xmeye-recordings")
    private enum class Phase { STARTING, RECORDING, STOPPING, EXPORTING }
    private data class Recording(
        val handle: Int, val channel: Int, val file: File, val startSeq: Int,
        var phase: Phase = Phase.STARTING, var stopSeq: Int = 0
    )

    private var current: Recording? = null
    val busy: Boolean get() = current != null

    private fun notify(text: String) {
        Toast.makeText(app, text, Toast.LENGTH_SHORT).show()
    }

    fun toggle(handle: Int?, channel: Int?) {
        val existing = current
        if (existing != null) {
            when (existing.phase) {
                Phase.STARTING, Phase.RECORDING -> requestStop(existing)
                Phase.STOPPING -> {
                    notify("XMEye kayıt sonlandırılıyor; tamamlanmasını bekleyin.")
                }
                Phase.EXPORTING -> notify("XMEye kayıt arşive aktarılıyor.")
            }
            return
        }
        if (Build.VERSION.SDK_INT < 29) {
            notify("Doğrudan video kaydı Android 10 veya üzeri gerektirir.")
            return
        }
        if (handle == null || handle < 0 || channel == null) {
            notify("Önce kaydetmek istediğiniz canlı kanalı açın.")
            return
        }
        if (!directory.isDirectory && !directory.mkdirs()) {
            notify("Geçici kayıt klasörü oluşturulamadı.")
            return
        }
        // Only clean abandoned private SDK files, never user recordings.
        val cutoff = System.currentTimeMillis() - 24L * 60 * 60 * 1000
        directory.listFiles()?.filter {
            it.isFile && it.name.startsWith("xm-") && it.extension == "mp4" && it.lastModified() < cutoff
        }?.forEach { it.delete() }
        if (directory.usableSpace < MIN_FREE_BYTES) {
            notify("Video kaydı için yeterli boş alan yok.")
            return
        }
        val item = Recording(handle, channel, File(directory, "xm-${UUID.randomUUID()}.mp4"), nextSequence())
        current = item
        if (!invokeStart(item)) {
            current = null
            deleteLater(item.file)
            notify("Bu FunSDK sürümünde doğrudan video kaydı başlatılamadı.")
            return
        }
        notify("Kanal ${channel + 1} kayıt başlatılıyor…")
        handler.postDelayed({
            if (current === item && item.phase == Phase.STARTING) {
                notify("Kayıt başlangıcı doğrulanamadı; durduruluyor.")
                requestStop(item)
            }
        }, 10_000L)
        watchSpace(item)
    }

    private fun invokeStart(item: Recording): Boolean = runCatching {
        val int = Int::class.javaPrimitiveType!!
        val method = FunSDK::class.java.getMethod("MediaStartRecord", int, String::class.java, int)
        val result = method.invoke(null, item.handle, item.file.absolutePath, item.startSeq)
        result !is Number || result.toInt() >= 0
    }.getOrDefault(false)

    private fun invokeStop(item: Recording): Boolean = runCatching {
        val int = Int::class.javaPrimitiveType!!
        val method = FunSDK::class.java.getMethod("MediaStopRecord", int, int)
        val result = method.invoke(null, item.handle, item.stopSeq)
        result !is Number || result.toInt() >= 0
    }.getOrDefault(false)

    private fun requestStop(item: Recording) {
        if (current !== item || item.phase == Phase.EXPORTING) return
        item.phase = Phase.STOPPING
        item.stopSeq = nextSequence()
        if (!invokeStop(item)) notify("Kayıt durdurma yanıtı alınamadı. Canlı ekranı kapatıp sonlandırabilirsiniz.")
        handler.postDelayed({
            if (current === item && item.phase == Phase.STOPPING) {
                // Do not export a file that the native player might still be writing.
                notify("Kayıt durdurma doğrulanmadı. Canlı ekranı kapatıp sonlandırın.")
            }
        }, 10_000L)
    }

    private fun watchSpace(item: Recording) {
        handler.postDelayed({
            if (current !== item || item.phase == Phase.EXPORTING || item.phase == Phase.STOPPING) return@postDelayed
            if (directory.usableSpace < MIN_FREE_BYTES) {
                notify("Boş alan azaldı; kayıt durduruluyor.")
                requestStop(item)
            } else watchSpace(item)
        }, 10_000L)
    }

    /** Called before the general playback callback is routed. */
    fun onSdkEvent(what: Int, code: Int, sequence: Int?, path: String?): Boolean {
        if (what != XmeyeNativeMediaEvents.RECORD_START && what != XmeyeNativeMediaEvents.RECORD_STOP) return false
        val item = current ?: return true
        val expected = if (what == XmeyeNativeMediaEvents.RECORD_START) item.startSeq else item.stopSeq
        if (!XmeyeNativeMediaEvents.matches(expected, sequence, item.file.absolutePath, path)) return true
        if (what == XmeyeNativeMediaEvents.RECORD_START && item.phase == Phase.STARTING) {
            if (code == 0) {
                item.phase = Phase.RECORDING
                notify("Kanal ${item.channel + 1} kaydediliyor.")
            } else {
                current = null
                deleteLater(item.file)
                notify("Kamera kaydı başlatılamadı ($code).")
            }
        } else if (what == XmeyeNativeMediaEvents.RECORD_STOP && item.phase == Phase.STOPPING) {
            if (code == 0) export(item, interrupted = false)
            else notify("Kayıt durdurma hatası ($code); canlı ekranı kapatıp sonlandırın.")
        }
        return true
    }

    /** Native player will be torn down; stop recording before MediaStop. */
    fun onPlayerClosing(handle: Int) {
        val item = current ?: return
        if (item.handle != handle || item.phase == Phase.EXPORTING) return
        if (item.phase != Phase.STOPPING) requestStop(item)
        else invokeStop(item)
        // Player release follows immediately. Allow its file writer to close.
        // Recovery is explicitly marked "kesilen" and still must be validated.
        item.phase = Phase.EXPORTING
        handler.postDelayed({ exportFile(item, interrupted = true) }, 1_500L)
    }

    private fun export(item: Recording, interrupted: Boolean) {
        if (current !== item || item.phase == Phase.EXPORTING) return
        item.phase = Phase.EXPORTING
        exportFile(item, interrupted)
    }

    private fun exportFile(item: Recording, interrupted: Boolean) {
        Thread {
            val success = runCatching {
                val firstSize = item.file.length()
                if (firstSize <= 0L) return@runCatching false
                Thread.sleep(300)
                if (firstSize != item.file.length() || !isPlayableMp4(item.file)) return@runCatching false
                publishMp4(item, firstSize, interrupted)
            }.getOrDefault(false)
            deleteLater(item.file)
            handler.post {
                if (current === item) current = null
                notify(if (success) {
                    if (interrupted) "Bağlantı kapanırken doğrulanabilen kısmi kayıt arşive eklendi."
                    else "Kanal ${item.channel + 1} videosu kayıt arşivine eklendi."
                } else "Geçerli MP4 doğrulanamadı; bozuk kayıt arşive eklenmedi.")
            }
        }.start()
    }

    private fun isPlayableMp4(file: File): Boolean {
        val retriever = MediaMetadataRetriever()
        val extractor = MediaExtractor()
        return try {
            retriever.setDataSource(file.absolutePath)
            val mime = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_MIMETYPE)
            val duration = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0L
            if (mime != "video/mp4" || duration <= 0L) return false
            extractor.setDataSource(file.absolutePath)
            (0 until extractor.trackCount).any { i ->
                extractor.getTrackFormat(i).getString(MediaFormat.KEY_MIME)?.startsWith("video/") == true
            }
        } finally {
            runCatching { retriever.release() }
            runCatching { extractor.release() }
        }
    }

    private fun publishMp4(item: Recording, expectedSize: Long, interrupted: Boolean): Boolean {
        if (Build.VERSION.SDK_INT < 29) return false
        val name = "BulutKamera-XMEye-Kanal${item.channel + 1}-" +
            (if (interrupted) "kesilen-" else "") + System.currentTimeMillis() + ".mp4"
        val values = ContentValues().apply {
            put(MediaStore.Video.Media.DISPLAY_NAME, name)
            put(MediaStore.Video.Media.MIME_TYPE, "video/mp4")
            put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/Bulut Kamera")
            put(MediaStore.Video.Media.IS_PENDING, 1)
        }
        val resolver = app.contentResolver
        val uri = resolver.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, values) ?: return false
        return try {
            val written = resolver.openOutputStream(uri, "w")?.use { out ->
                item.file.inputStream().use { input -> input.copyTo(out) }
            } ?: throw IllegalStateException("output unavailable")
            check(written == expectedSize && item.file.length() == expectedSize)
            val completed = ContentValues().apply { put(MediaStore.Video.Media.IS_PENDING, 0) }
            check(resolver.update(uri, completed, null, null) > 0)
            true
        } catch (_: Exception) {
            runCatching { resolver.delete(uri, null, null) }
            false
        }
    }

    private fun deleteLater(file: File) {
        runCatching { file.delete() }
        handler.postDelayed({ runCatching { file.delete() } }, 30_000L)
    }

    private companion object {
        const val MIN_FREE_BYTES = 128L * 1024 * 1024
    }
}
