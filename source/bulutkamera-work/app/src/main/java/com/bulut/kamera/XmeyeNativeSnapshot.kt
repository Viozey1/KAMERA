package com.bulut.kamera

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.Handler
import android.os.Looper
import com.lib.FunSDK
import java.io.File
import java.util.UUID

/** Native still image fallback; private temporary JPEGs are never kept as a preview history. */
internal class XmeyeNativeSnapshot(
    context: Context,
    private val nextSequence: () -> Int
) {
    private val app = context.applicationContext
    private val handler = Handler(Looper.getMainLooper())
    private val directory = File(app.cacheDir, "xmeye-stills")
    private data class Request(
        val handle: Int, val sequence: Int, val file: File, val maxWidth: Int,
        val callback: (Bitmap?) -> Unit, var reading: Boolean = false
    )
    private var pending: Request? = null

    /** False means no SDK request was accepted; caller may try another capture mechanism. */
    fun request(handle: Int, maxWidth: Int, callback: (Bitmap?) -> Unit): Boolean {
        if (handle < 0 || pending != null) return false
        if (!directory.isDirectory && !directory.mkdirs()) return false
        val cutoff = System.currentTimeMillis() - 60L * 60 * 1000
        directory.listFiles()?.filter {
            it.isFile && it.name.startsWith("xm-") && it.extension == "jpg" && it.lastModified() < cutoff
        }?.forEach { it.delete() }
        val item = Request(handle, nextSequence(), File(directory, "xm-${UUID.randomUUID()}.jpg"),
            maxWidth.coerceIn(1, 1920), callback)
        pending = item
        val accepted = runCatching {
            val int = Int::class.javaPrimitiveType!!
            val method = FunSDK::class.java.getMethod("MediaSnapImage", int, String::class.java, int)
            val result = method.invoke(null, handle, item.file.absolutePath, item.sequence)
            result !is Number || result.toInt() >= 0
        }.getOrDefault(false)
        if (!accepted) {
            pending = null
            clean(item.file)
            return false
        }
        handler.postDelayed({
            if (pending === item) complete(item, null)
        }, 6_000L)
        return true
    }

    fun onSdkEvent(what: Int, code: Int, sequence: Int?, path: String?): Boolean {
        if (what != XmeyeNativeMediaEvents.SNAPSHOT) return false
        val item = pending ?: return true
        if (!XmeyeNativeMediaEvents.matches(item.sequence, sequence, item.file.absolutePath, path) || item.reading) return true
        if (code != 0) {
            complete(item, null)
            return true
        }
        item.reading = true
        Thread {
            val result = runCatching { readBitmap(item) }.getOrNull()
            handler.post { complete(item, result) }
        }.start()
        return true
    }

    private fun readBitmap(item: Request): Bitmap? {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(item.file.absolutePath, bounds)
        if (bounds.outWidth !in 1..8192 || bounds.outHeight !in 1..8192) return null
        val scale = minOf(1.0, item.maxWidth.toDouble() / bounds.outWidth, 2160.0 / bounds.outHeight)
        var sample = 1
        while (sample * 2 <= 1.0 / scale) sample *= 2
        val decoded = BitmapFactory.decodeFile(item.file.absolutePath, BitmapFactory.Options().apply {
            inSampleSize = sample
            inPreferredConfig = Bitmap.Config.ARGB_8888
        }) ?: return null
        val targetWidth = (bounds.outWidth * scale).toInt().coerceAtLeast(1)
        val targetHeight = (bounds.outHeight * scale).toInt().coerceAtLeast(1)
        if (decoded.width <= targetWidth && decoded.height <= targetHeight) return decoded
        return try {
            val resized = Bitmap.createScaledBitmap(decoded, targetWidth, targetHeight, true)
            if (resized !== decoded) decoded.recycle()
            resized
        } catch (_: Exception) {
            decoded.recycle()
            null
        }
    }

    fun onPlayerClosing(handle: Int) {
        pending?.takeIf { it.handle == handle }?.let { complete(it, null) }
    }

    private fun complete(item: Request, bitmap: Bitmap?) {
        clean(item.file)
        if (pending !== item) {
            bitmap?.recycle()
            return
        }
        pending = null
        item.callback(bitmap)
    }

    private fun clean(file: File) {
        runCatching { file.delete() }
        handler.postDelayed({ runCatching { file.delete() } }, 30_000L)
    }
}
