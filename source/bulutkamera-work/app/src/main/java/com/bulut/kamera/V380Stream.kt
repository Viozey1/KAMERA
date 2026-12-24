package com.bulut.kamera

import android.content.Context
import android.net.Uri
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.datasource.BaseDataSource
import androidx.media3.datasource.DataSource
import androidx.media3.datasource.DataSpec
import androidx.media3.exoplayer.source.ProgressiveMediaSource
import androidx.media3.extractor.DefaultExtractorsFactory
import androidx.media3.extractor.mkv.MatroskaExtractor
import java.io.File
import java.io.IOException

/** A separate V380 process; stdout is Matroska and never exposed through a listening socket. */
@androidx.media3.common.util.UnstableApi
internal class V380Stream(
    private val executable: File,
    private val config: Config
) {
    data class Config(val uid: String, val host: String, val port: Int, val username: String, val password: String) {
        init {
            require(validUid(uid))
            require(port in 1..65535 && username.isNotBlank() && password.isNotEmpty())
            require(host == CLOUD_HOST || host.matches(Regex("[A-Za-z0-9][A-Za-z0-9.-]{0,252}")))
            require(listOf(username, password).none { it.contains('\u0000') })
        }
        fun environment(): Map<String, String> = mapOf(
            "V380_SOURCE" to if (host == CLOUD_HOST) "cloud" else "lan",
            "V380_IP" to if (host == CLOUD_HOST) "" else host,
            "V380_PORT" to port.toString(),
            "V380_DEVICE_ID" to uid,
            "V380_USERNAME" to username,
            "V380_PASSWORD" to password
        )
        override fun toString() = "V380 configuration (credentials redacted)"
    }

    companion object {
        const val CLOUD_HOST = "V380-P2P"
        fun validUid(value: String): Boolean =
            value.matches(Regex("[0-9]{1,20}")) && (value.toLongOrNull() ?: 0) in 1L..4294967295L
        fun executable(context: Context) = File(context.applicationInfo.nativeLibraryDir, "libv380.so")
    }

    private val lock = Any()
    @Volatile private var closed = false
    private var process: Process? = null

    private fun start(): Process = synchronized(lock) {
        if (closed) throw IOException("V380 session closed")
        if (!executable.isFile || !executable.canExecute()) throw IOException("V380 engine unavailable on this ABI")
        if (process != null) throw IOException("V380 session already open")
        val child = ProcessBuilder(executable.absolutePath).apply {
            environment().putAll(config.environment())
        }.start()
        process = child
        // Drain diagnostics without exposing account, device ID or credential data to logs.
        Thread {
            runCatching { child.errorStream.use { input -> val b = ByteArray(4096); while (input.read(b) >= 0) Unit } }
        }.apply { isDaemon = true }.start()
        child
    }

    private fun terminate(child: Process) {
        synchronized(lock) { if (process === child) process = null }
        runCatching { child.destroy() }
        if (android.os.Build.VERSION.SDK_INT >= 26) runCatching { child.destroyForcibly() }
        runCatching { child.inputStream.close() }
        runCatching { child.errorStream.close() }
        runCatching { child.outputStream.close() }
    }

    fun stop() {
        val child = synchronized(lock) { closed = true; process }
        child?.let(::terminate)
    }

    fun mediaSource(): ProgressiveMediaSource {
        val extractors = DefaultExtractorsFactory().setMatroskaExtractorFlags(MatroskaExtractor.FLAG_DISABLE_SEEK_FOR_CUES)
        return ProgressiveMediaSource.Factory(DataSource.Factory { PipeSource() }, extractors)
            .createMediaSource(MediaItem.fromUri("v380://local/live.mkv"))
    }

    private inner class PipeSource : BaseDataSource(true) {
        @Volatile private var child: Process? = null
        @Volatile private var lastReadNanos = 0L
        private var opened = false
        private var uri: Uri? = null

        override fun open(dataSpec: DataSpec): Long {
            if (dataSpec.position != 0L) throw IOException("V380 live stream is not seekable")
            transferInitializing(dataSpec)
            val started = start()
            child = started
            uri = dataSpec.uri
            lastReadNanos = System.nanoTime()
            opened = true
            transferStarted(dataSpec)
            Thread {
                while (child === started && !closed) {
                    if (System.nanoTime() - lastReadNanos > 35_000_000_000L) {
                        terminate(started)
                        break
                    }
                    try { Thread.sleep(500) } catch (_: InterruptedException) { break }
                }
            }.apply { isDaemon = true }.start()
            return C.LENGTH_UNSET.toLong()
        }

        override fun read(buffer: ByteArray, offset: Int, length: Int): Int {
            if (length == 0) return 0
            val current = child ?: throw IOException("V380 stream not open")
            val count = current.inputStream.read(buffer, offset, length)
            if (count < 0) throw IOException("V380 stream ended")
            if (count > 0) {
                lastReadNanos = System.nanoTime()
                bytesTransferred(count)
            }
            return count
        }

        override fun getUri(): Uri? = uri

        override fun close() {
            val current = child
            child = null
            current?.let(::terminate)
            uri = null
            if (opened) {
                opened = false
                transferEnded()
            }
        }
    }
}
