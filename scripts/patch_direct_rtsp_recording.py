#!/usr/bin/env python3
"""Add isolated experimental H.264 RTSP-to-MP4 recording. Does not touch ExoPlayer/P2P/XMEye paths."""
from pathlib import Path

ROOT = Path("source/bulutkamera-work")
APP = ROOT / "app"
JAVA = APP / "src/main/java/com/bulut/kamera"
MAIN = JAVA / "MainActivity.kt"
MANIFEST = APP / "src/main/AndroidManifest.xml"
SETTINGS = ROOT / "settings.gradle"
GRADLE = APP / "build.gradle"

# JitPack is added only to dependencyResolutionManagement, preserving the
# repository's FAIL_ON_PROJECT_REPOS policy.
settings = SETTINGS.read_text(encoding="utf-8")
repo_line = "        maven { url 'https://jitpack.io' }"
if repo_line not in settings:
    marker = "dependencyResolutionManagement"
    if marker not in settings:
        raise SystemExit("settings.gradle dependencyResolutionManagement block missing")
    head, tail = settings.split(marker, 1)
    anchor = "        mavenCentral()\n"
    if tail.count(anchor) != 1:
        raise SystemExit("settings.gradle dependency repository anchor mismatch")
    settings = head + marker + tail.replace(anchor, anchor + repo_line + "\n", 1)
    SETTINGS.write_text(settings, encoding="utf-8")

gradle = GRADLE.read_text(encoding="utf-8")
dependency = "    implementation 'com.github.alexeyvasilyev.rtsp-client-android:library-client-rtsp:3.1.0'"
if dependency not in gradle:
    anchor = "    implementation 'androidx.media3:media3-ui:1.3.1'\n"
    if gradle.count(anchor) != 1:
        raise SystemExit("app/build.gradle Media3 dependency anchor mismatch")
    gradle = gradle.replace(anchor, anchor + dependency + "\n", 1)
    GRADLE.write_text(gradle, encoding="utf-8")

main = MAIN.read_text(encoding="utf-8")
control = '        control("●","Kayıt") { toggleScreenRecording() }\n'
new_control = control + '        control("◉","RTSP") { toggleDirectRtspRecording() }\n'
if 'control("◉","RTSP")' not in main:
    if main.count(control) != 1:
        raise SystemExit("MainActivity recording control anchor mismatch")
    main = main.replace(control, new_control, 1)

method = r'''
    /** Separate direct-IP H.264 recording session. Existing live playback is never reused or modified. */
    private fun toggleDirectRtspRecording() {
        if (android.os.Build.VERSION.SDK_INT < 29) {
            android.widget.Toast.makeText(this, "Doğrudan RTSP kaydı için Android 10 veya üzeri gerekir.", android.widget.Toast.LENGTH_LONG).show()
            return
        }
        val prefs = getSharedPreferences("bulut_direct_rtsp_recording", MODE_PRIVATE)
        if (prefs.getBoolean("active", false)) {
            startService(android.content.Intent(this, DirectRtspRecordingService::class.java).setAction(DirectRtspRecordingService.ACTION_STOP))
            android.widget.Toast.makeText(this, "RTSP kaydı durduruluyor.", android.widget.Toast.LENGTH_SHORT).show()
            return
        }
        val profile = savedActiveProfile()
        if (profile == null || profile.isP2p) {
            android.widget.Toast.makeText(this, "Doğrudan RTSP kaydı için kayıtlı bir IP/RTSP kameranın canlı görüntüsünü aç.", android.widget.Toast.LENGTH_LONG).show()
            return
        }
        if (profile.brand.contains("XMEye", true) || profile.brand.contains("V380", true)) {
            android.widget.Toast.makeText(this, "Bu deneysel kayıt yalnızca standart doğrudan IP/RTSP profillerinde kullanılabilir.", android.widget.Toast.LENGTH_LONG).show()
            return
        }
        val password = cameraRepository.readPassword(profile.id)
        val url = buildRtspUrl(profile.host, profile.rtspPort, "", "",
            profile.channel, profile.useSubStream, profile.rtspPath, profile.brand)
        val intent = android.content.Intent(this, DirectRtspRecordingService::class.java).apply {
            action = DirectRtspRecordingService.ACTION_START
            putExtra(DirectRtspRecordingService.EXTRA_URL, url)
            putExtra(DirectRtspRecordingService.EXTRA_USER, profile.username)
            putExtra(DirectRtspRecordingService.EXTRA_PASSWORD, password)
            putExtra(DirectRtspRecordingService.EXTRA_CAMERA_NAME, profile.name)
        }
        prefs.edit().putBoolean("active", true).apply()
        try {
            if (android.os.Build.VERSION.SDK_INT >= 26) startForegroundService(intent) else startService(intent)
            android.widget.Toast.makeText(this, "Doğrudan H.264 akış kaydı başlatılıyor. Bu deneysel sürüm ses kaydetmez.", android.widget.Toast.LENGTH_LONG).show()
        } catch (e: Exception) {
            prefs.edit().putBoolean("active", false).apply()
            android.widget.Toast.makeText(this, "RTSP kayıt servisi başlatılamadı: " + (e.message ?: "bilinmeyen hata"), android.widget.Toast.LENGTH_LONG).show()
        }
    }

'''
if "private fun toggleDirectRtspRecording()" not in main:
    anchor = "    private fun toggleScreenRecording() {"
    if main.count(anchor) != 1:
        raise SystemExit("MainActivity direct RTSP method anchor mismatch")
    main = main.replace(anchor, method + anchor, 1)
MAIN.write_text(main, encoding="utf-8")

manifest = MANIFEST.read_text(encoding="utf-8")
permission = '<uses-permission android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />'
if permission not in manifest:
    anchor = '<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />'
    if manifest.count(anchor) != 1:
        raise SystemExit("Manifest foreground service permission anchor mismatch")
    manifest = manifest.replace(anchor, anchor + "\n    " + permission, 1)
service_entry = '<service android:name=".DirectRtspRecordingService" android:exported="false" android:foregroundServiceType="dataSync" />'
if service_entry not in manifest:
    anchor = '<service android:name=".CameraScreenRecordingService" android:exported="false" android:foregroundServiceType="mediaProjection" />'
    if manifest.count(anchor) != 1:
        raise SystemExit("Manifest screen recorder service anchor mismatch")
    manifest = manifest.replace(anchor, anchor + "\n        " + service_entry, 1)
MANIFEST.write_text(manifest, encoding="utf-8")

service = r'''package com.bulut.kamera

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.ContentValues
import android.content.Intent
import android.media.MediaCodec
import android.media.MediaFormat
import android.media.MediaMuxer
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.os.IBinder
import android.provider.MediaStore
import androidx.media3.container.NalUnitUtil
import androidx.media3.common.util.UnstableApi
import com.alexvas.rtsp.RtspClient
import com.alexvas.utils.VideoCodecUtils
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.FileInputStream
import java.net.InetSocketAddress
import java.net.Socket
import java.nio.ByteBuffer
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Experimental direct RTSP recorder. It opens a second, isolated TCP RTSP session
 * and remuxes H.264 access units to MP4 without decoding or re-encoding.
 * H.265 and audio are deliberately rejected/omitted in this first iteration.
 */
class DirectRtspRecordingService : Service() {
    companion object {
        const val ACTION_START = "com.bulut.kamera.action.START_DIRECT_RTSP_RECORDING"
        const val ACTION_STOP = "com.bulut.kamera.action.STOP_DIRECT_RTSP_RECORDING"
        const val EXTRA_URL = "direct_rtsp_url"
        const val EXTRA_USER = "direct_rtsp_user"
        const val EXTRA_PASSWORD = "direct_rtsp_password"
        const val EXTRA_CAMERA_NAME = "direct_rtsp_camera_name"
        private const val CHANNEL = "bulut_direct_rtsp_recording"
        private const val NOTIFICATION_ID = 7316
    }

    private val exitFlag = AtomicBoolean(false)
    private val finished = AtomicBoolean(false)
    private val workerStarted = AtomicBoolean(false)
    private val executor = Executors.newSingleThreadExecutor()
    private val recordLock = Any()
    @Volatile private var socket: Socket? = null
    private var muxer: MediaMuxer? = null
    private var videoTrack = -1
    private var muxerStarted = false
    private var hasWrittenFrame = false
    private var outputFile: File? = null
    private var frameTimestamp: Long? = null
    private var frameBytes = ByteArrayOutputStream()
    private var frameIsKey = false
    private var baseTimestamp: Long? = null
    private var lastPtsUs = -1L
    private var cameraName = "Kamera"
    private var errorMessage: String? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_STOP) {
            requestStop()
            return START_NOT_STICKY
        }
        if (intent?.action != ACTION_START || !workerStarted.compareAndSet(false, true)) {
            return START_NOT_STICKY
        }
        if (Build.VERSION.SDK_INT < 29) {
            errorMessage = "Android 10 veya üzeri gerekli."
            finishRecording()
            return START_NOT_STICKY
        }
        cameraName = intent.getStringExtra(EXTRA_CAMERA_NAME) ?: "Kamera"
        createNotificationChannel()
        startForeground(NOTIFICATION_ID, buildNotification("RTSP kamerasına bağlanılıyor"))
        val url = intent.getStringExtra(EXTRA_URL).orEmpty()
        val username = intent.getStringExtra(EXTRA_USER).orEmpty()
        val password = intent.getStringExtra(EXTRA_PASSWORD).orEmpty()
        executor.execute { runRtsp(url, username, password) }
        return START_NOT_STICKY
    }

    private fun runRtsp(url: String, username: String, password: String) {
        try {
            val parsed = Uri.parse(url)
            val host = parsed.host ?: throw IllegalArgumentException("RTSP kamera adresi geçersiz.")
            val port = if (parsed.port in 1..65535) parsed.port else 554
            val authority = parsed.encodedAuthority ?: throw IllegalArgumentException("RTSP adresi geçersiz.")
            val cleanAuthority = authority.substringAfterLast('@')
            val cleanUrl = Uri.Builder().scheme("rtsp").encodedAuthority(cleanAuthority)
                .encodedPath(parsed.encodedPath).encodedQuery(parsed.encodedQuery).build().toString()
            val connectedSocket = Socket()
            socket = connectedSocket
            connectedSocket.tcpNoDelay = true
            connectedSocket.connect(InetSocketAddress(host, port), 5000)
            connectedSocket.soTimeout = 10000
            if (exitFlag.get()) return

            val listener = object : RtspClient.RtspClientListener {
                override fun onRtspConnecting() {
                    updateNotification("RTSP bağlantısı kuruluyor")
                }

                override fun onRtspConnected(sdpInfo: RtspClient.SdpInfo) {
                    try {
                        val track = sdpInfo.videoTrack ?: throw IllegalStateException("Kamerada video akışı bulunamadı.")
                        if (track.videoCodec != RtspClient.VIDEO_CODEC_H264) {
                            throw IllegalStateException("Bu deneysel sürüm yalnızca H.264 kaydeder; H.265 henüz desteklenmiyor.")
                        }
                        val sps = track.sps ?: throw IllegalStateException("Kamera SDP içinde H.264 SPS göndermedi.")
                        val pps = track.pps ?: throw IllegalStateException("Kamera SDP içinde H.264 PPS göndermedi.")
                        startMuxer(sps, pps)
                        updateNotification("H.264 akış alındı; ilk ana kare bekleniyor")
                    } catch (e: Exception) {
                        fail(e.message ?: "RTSP kayıt başlatılamadı.")
                    }
                }

                override fun onRtspVideoNalUnitReceived(data: ByteArray, offset: Int, length: Int, timestamp: Long) {
                    try {
                        synchronized(recordLock) {
                            if (!muxerStarted || exitFlag.get()) return
                            if (frameTimestamp == null) {
                                frameTimestamp = timestamp
                                frameBytes.write(data, offset, length)
                                frameIsKey = VideoCodecUtils.isAnyH264KeyFrame(data, offset, length)
                            } else if (frameTimestamp == timestamp) {
                                frameBytes.write(data, offset, length)
                                frameIsKey = frameIsKey || VideoCodecUtils.isAnyH264KeyFrame(data, offset, length)
                            } else {
                                flushFrameLocked()
                                frameTimestamp = timestamp
                                frameBytes.write(data, offset, length)
                                frameIsKey = VideoCodecUtils.isAnyH264KeyFrame(data, offset, length)
                            }
                        }
                    } catch (e: Exception) {
                        fail(e.message ?: "Video örneği MP4'e yazılamadı.")
                    }
                }

                override fun onRtspAudioSampleReceived(data: ByteArray, offset: Int, length: Int, timestamp: Long) {
                    // Audio is intentionally disabled in this H.264-only prototype.
                }

                override fun onRtspDisconnecting() {}
                override fun onRtspDisconnected() {}
                override fun onRtspFailedUnauthorized() {
                    fail("Kamera kullanıcı adı veya şifreyi reddetti.")
                }
                override fun onRtspFailed(message: String?) {
                    if (!exitFlag.get()) fail(message ?: "RTSP bağlantısı başarısız.")
                }
            }

            RtspClient.Builder(connectedSocket, cleanUrl, exitFlag, listener)
                .withCredentials(username, password)
                .requestVideo(true)
                .requestAudio(false)
                .build()
                .execute()
        } catch (e: Exception) {
            if (!exitFlag.get()) errorMessage = e.message ?: "RTSP bağlantısı kurulamadı."
        } finally {
            finishRecording()
        }
    }

    @OptIn(UnstableApi::class)
    private fun startMuxer(sps: ByteArray, pps: ByteArray) {
        synchronized(recordLock) {
            if (muxerStarted) return
            val spsPayload = spsPayloadOffset(sps)
            val parsed = NalUnitUtil.parseSpsNalUnitPayload(sps, spsPayload, sps.size)
                ?: throw IllegalStateException("H.264 çözünürlük bilgisi okunamadı.")
            if (parsed.width <= 0 || parsed.height <= 0 || parsed.width > 8192 || parsed.height > 8192) {
                throw IllegalStateException("Kamera çözünürlüğü geçersiz.")
            }
            val format = MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, parsed.width, parsed.height)
            format.setByteBuffer("csd-0", ByteBuffer.wrap(withStartCode(sps)))
            format.setByteBuffer("csd-1", ByteBuffer.wrap(withStartCode(pps)))
            val directory = getExternalFilesDir(Environment.DIRECTORY_MOVIES)
                ?: throw IllegalStateException("Kayıt klasörü açılamadı.")
            if (!directory.exists() && !directory.mkdirs()) throw IllegalStateException("Kayıt klasörü oluşturulamadı.")
            outputFile = File(directory, "BulutKamera-RTSP-" + System.currentTimeMillis() + ".mp4")
            muxer = MediaMuxer(outputFile!!.absolutePath, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4)
            videoTrack = muxer!!.addTrack(format)
            muxer!!.start()
            muxerStarted = true
        }
    }

    private fun spsPayloadOffset(data: ByteArray): Int {
        if (data.size < 2) throw IllegalArgumentException("SPS verisi eksik.")
        if (data.size >= 4 && data[0] == 0.toByte() && data[1] == 0.toByte() &&
            data[2] == 0.toByte() && data[3] == 1.toByte()) return 5
        if (data.size >= 3 && data[0] == 0.toByte() && data[1] == 0.toByte() &&
            data[2] == 1.toByte()) return 4
        return 1
    }

    private fun withStartCode(data: ByteArray): ByteArray {
        if (data.size >= 4 && data[0] == 0.toByte() && data[1] == 0.toByte() &&
            data[2] == 0.toByte() && data[3] == 1.toByte()) return data
        if (data.size >= 3 && data[0] == 0.toByte() && data[1] == 0.toByte() &&
            data[2] == 1.toByte()) return data
        return byteArrayOf(0, 0, 0, 1) + data
    }

    private fun findStart(data: ByteArray, from: Int): Pair<Int, Int>? {
        var i = from
        while (i <= data.size - 3) {
            if (data[i] == 0.toByte() && data[i + 1] == 0.toByte()) {
                if (data[i + 2] == 1.toByte()) return Pair(i, 3)
                if (i <= data.size - 4 && data[i + 2] == 0.toByte() && data[i + 3] == 1.toByte()) return Pair(i, 4)
            }
            i++
        }
        return null
    }

    private fun annexBToAvcc(data: ByteArray): ByteArray {
        val first = findStart(data, 0) ?: return ByteArrayOutputStream().apply {
            write(byteArrayOf((data.size shr 24).toByte(), (data.size shr 16).toByte(), (data.size shr 8).toByte(), data.size.toByte()))
            write(data)
        }.toByteArray()
        val out = ByteArrayOutputStream()
        var marker: Pair<Int, Int>? = first
        while (marker != null) {
            val nalStart = marker.first + marker.second
            val next = findStart(data, nalStart)
            val nalEnd = next?.first ?: data.size
            val size = nalEnd - nalStart
            if (size > 0) {
                out.write(byteArrayOf((size shr 24).toByte(), (size shr 16).toByte(), (size shr 8).toByte(), size.toByte()))
                out.write(data, nalStart, size)
            }
            marker = next
        }
        return out.toByteArray()
    }

    private fun flushFrameLocked() {
        val timestamp = frameTimestamp ?: return
        val annexB = frameBytes.toByteArray()
        frameTimestamp = null
        frameBytes = ByteArrayOutputStream()
        val isKey = frameIsKey
        frameIsKey = false
        if (annexB.isEmpty() || !muxerStarted) return
        if (!hasWrittenFrame && !isKey) return
        val sample = annexBToAvcc(annexB)
        if (sample.isEmpty()) return
        if (baseTimestamp == null) baseTimestamp = timestamp
        val rawPts = (timestamp - (baseTimestamp ?: timestamp)).coerceAtLeast(0L) * 1000L
        val pts = maxOf(rawPts, lastPtsUs + 1L)
        lastPtsUs = pts
        val info = MediaCodec.BufferInfo()
        info.set(0, sample.size, pts, if (isKey) MediaCodec.BUFFER_FLAG_KEY_FRAME else 0)
        muxer?.writeSampleData(videoTrack, ByteBuffer.wrap(sample), info)
        hasWrittenFrame = true
        updateNotification("RTSP video kaydediliyor")
    }

    private fun fail(message: String) {
        if (errorMessage == null) errorMessage = message
        exitFlag.set(true)
        try { socket?.close() } catch (_: Exception) {}
        updateNotification(message)
    }

    private fun requestStop() {
        exitFlag.set(true)
        try { socket?.close() } catch (_: Exception) {}
        if (!workerStarted.get()) finishRecording()
    }

    private fun finishRecording() {
        if (!finished.compareAndSet(false, true)) return
        synchronized(recordLock) {
            try { flushFrameLocked() } catch (_: Exception) {}
            try { if (muxerStarted) muxer?.stop() } catch (_: Exception) {}
            try { muxer?.release() } catch (_: Exception) {}
            muxer = null
            muxerStarted = false
        }
        val file = outputFile
        if (file != null && hasWrittenFrame && file.exists() && file.length() > 0L && Build.VERSION.SDK_INT >= 29) {
            try {
                val values = ContentValues().apply {
                    put(MediaStore.Video.Media.DISPLAY_NAME, file.name)
                    put(MediaStore.Video.Media.MIME_TYPE, "video/mp4")
                    put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/Bulut Kamera")
                    put(MediaStore.Video.Media.IS_PENDING, 1)
                }
                val uri = contentResolver.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, values)
                    ?: throw IllegalStateException("Kayıt arşivi girdisi oluşturulamadı.")
                try {
                    contentResolver.openOutputStream(uri, "w")?.use { output ->
                        FileInputStream(file).use { input -> input.copyTo(output) }
                    } ?: throw IllegalStateException("Kayıt arşivine yazılamadı.")
                    val done = ContentValues().apply { put(MediaStore.Video.Media.IS_PENDING, 0) }
                    contentResolver.update(uri, done, null, null)
                } catch (e: Exception) {
                    contentResolver.delete(uri, null, null)
                    throw e
                }
                file.delete()
            } catch (e: Exception) {
                errorMessage = e.message ?: "MP4 arşive aktarılamadı."
            }
        } else {
            try { file?.delete() } catch (_: Exception) {}
        }
        getSharedPreferences("bulut_direct_rtsp_recording", MODE_PRIVATE).edit().putBoolean("active", false).apply()
        if (errorMessage != null) updateNotification(errorMessage!!)
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            getSystemService(NotificationManager::class.java).createNotificationChannel(
                NotificationChannel(CHANNEL, "Bulut Kamera RTSP kaydı", NotificationManager.IMPORTANCE_LOW)
            )
        }
    }

    private fun buildNotification(message: String): Notification {
        val stopIntent = Intent(this, DirectRtspRecordingService::class.java).setAction(ACTION_STOP)
        val stopPending = PendingIntent.getService(
            this, 7317, stopIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or if (Build.VERSION.SDK_INT >= 23) PendingIntent.FLAG_IMMUTABLE else 0
        )
        val builder = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, CHANNEL) else Notification.Builder(this)
        return builder.setSmallIcon(android.R.drawable.presence_video_online)
            .setContentTitle("Bulut Kamera • " + cameraName)
            .setContentText(message)
            .setOngoing(true)
            .addAction(android.R.drawable.ic_media_pause, "Kaydı durdur", stopPending)
            .build()
    }

    private fun updateNotification(message: String) {
        try {
            getSystemService(NotificationManager::class.java).notify(NOTIFICATION_ID, buildNotification(message))
        } catch (_: Exception) {}
    }

    override fun onDestroy() {
        requestStop()
        executor.shutdownNow()
        if (!finished.get()) finishRecording()
        super.onDestroy()
    }
}
'''
license_source = Path("scripts/licenses/rtsp-client-android-LICENSE.txt")
assets_dir = APP / "src/main/assets"
assets_dir.mkdir(parents=True, exist_ok=True)
(assets_dir / "rtsp-client-android-LICENSE.txt").write_text(license_source.read_text(encoding="utf-8"), encoding="utf-8")

service_path = JAVA / "DirectRtspRecordingService.kt"
if service_path.exists():
    existing = service_path.read_text(encoding="utf-8")
    if "class DirectRtspRecordingService" not in existing:
        raise SystemExit("Unexpected existing DirectRtspRecordingService.kt")
else:
    service_path.write_text(service, encoding="utf-8")

print("Added isolated experimental H.264 RTSP-to-MP4 recorder. Existing ExoPlayer, QR, P2P and XMEye implementations were not modified.")
