from pathlib import Path

ROOT = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/protocol/v380")
ROOT.mkdir(parents=True, exist_ok=True)

client = r'''package com.bulut.kamera.protocol.v380

import java.io.BufferedInputStream
import java.io.BufferedOutputStream
import java.io.EOFException
import java.net.InetSocketAddress
import java.net.Socket
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.spec.SecretKeySpec
import java.util.concurrent.atomic.AtomicBoolean

/**
 * V380/Macro-Video TCP transport. Emits complete Annex-B H.264 frames;
 * rendering is deliberately delegated to the app's player layer.
 *
 * Protocol reference: github.com/umar14/v380-android (MIT).
 */
class V380ProtocolClient {
    interface Listener {
        fun onConnected()
        fun onVideoFrame(annexB: ByteArray, keyFrame: Boolean)
        fun onAudioFrame(data: ByteArray) {}
        fun onError(message: String)
    }

    private val running = AtomicBoolean(false)
    @Volatile private var socket: Socket? = null
    @Volatile private var worker: Thread? = null

    fun start(
        host: String,
        port: Int,
        username: String,
        password: String,
        deviceId: Int = 0,
        listener: Listener
    ) {
        require(host.isNotBlank()) { "V380 host boş olamaz" }
        require(port in 1..65535) { "V380 port geçersiz" }
        stop()
        running.set(true)
        worker = Thread({
            try {
                runSession(host, port, username, password, deviceId, listener)
            } catch (t: Throwable) {
                if (running.get()) listener.onError(t.message ?: t.javaClass.simpleName)
            } finally {
                running.set(false)
                runCatching { socket?.close() }
                socket = null
            }
        }, "bulut-v380").apply { isDaemon = true; start() }
    }

    fun stop() {
        running.set(false)
        runCatching { socket?.close() }
        socket = null
        worker?.interrupt()
        worker = null
    }

    private fun runSession(host: String, port: Int, user: String, pass: String, deviceId: Int, cb: Listener) {
        val auth = Socket().apply {
            connect(InetSocketAddress(host, port), 5000)
            soTimeout = 5000
        }
        val ticket = auth.use { s ->
            val request = ByteArray(256)
            val b = ByteBuffer.wrap(request).order(ByteOrder.LITTLE_ENDIAN)
            b.putInt(0, 1167); b.putInt(4, 1022); b.put(8, 2.toByte())
            b.putInt(9, 1); b.putInt(13, deviceId)
            val u = user.toByteArray(Charsets.ISO_8859_1)
            val p = makePassword(pass)
            System.arraycopy(u, 0, request, 49, minOf(u.size, 32))
            System.arraycopy(p, 0, request, 81, minOf(p.size, 32))
            val out = BufferedOutputStream(s.getOutputStream())
            out.write(request); out.flush()
            val response = readExact(s.getInputStream(), 256)
            val rb = ByteBuffer.wrap(response).order(ByteOrder.LITTLE_ENDIAN)
            val cmd = rb.getInt(0)
            val result = rb.getInt(4)
            val authTicket = rb.getInt(13)
            if (cmd != 1168) throw IllegalStateException("V380 auth yanıtı geçersiz: $cmd")
            when (result) {
                1011 -> throw SecurityException("V380 kullanıcı adı hatalı")
                1012 -> throw SecurityException("V380 şifresi hatalı")
                1018 -> throw IllegalStateException("V380 cihaz kimliği hatalı")
            }
            authTicket
        }

        val stream = Socket().apply {
            connect(InetSocketAddress(host, port), 5000)
            tcpNoDelay = true
            soTimeout = 10000
        }
        socket = stream
        stream.use { s ->
            val input = BufferedInputStream(s.getInputStream())
            val output = BufferedOutputStream(s.getOutputStream())
            val login = ByteArray(256)
            val b = ByteBuffer.wrap(login).order(ByteOrder.LITTLE_ENDIAN)
            b.putInt(0, 301); b.putInt(4, deviceId); b.putInt(8, 0)
            b.putShort(12, 20.toShort()); b.putInt(14, ticket); b.putInt(18, 0)
            b.putInt(22, 4097); b.putInt(26, 1)
            output.write(login); output.flush()
            val response = readAtLeast(input, 16, 412)
            val rb = ByteBuffer.wrap(response).order(ByteOrder.LITTLE_ENDIAN)
            val cmd = rb.getInt(0)
            val streamId = rb.getInt(4)
            if (cmd != 401) throw IllegalStateException("V380 stream login yanıtı 401 değil: $cmd")

            val start = ByteArray(256)
            ByteBuffer.wrap(start).order(ByteOrder.LITTLE_ENDIAN).apply {
                putInt(0, 303); putInt(4, streamId)
            }
            output.write(start); output.flush()
            cb.onConnected()

            var video = ByteArray(0)
            var videoTotal = 0
            var videoPrevious = -1
            var keyFrame = false
            var audio = ByteArray(0)
            var audioTotal = 0
            var audioPrevious = -1

            while (running.get() && !Thread.currentThread().isInterrupted) {
                val header = readExact(input, 12)
                val h = ByteBuffer.wrap(header).order(ByteOrder.LITTLE_ENDIAN)
                val packetClass = header[0].toInt() and 0xff
                val frameType = header[1].toInt() and 0xff
                val total = h.getShort(3).toInt() and 0xffff
                val current = h.getShort(5).toInt() and 0xffff
                val length = h.getShort(7).toInt() and 0xffff
                if (packetClass == 0x6f) continue
                if (packetClass != 0x7f || total <= 0 || length <= 0) continue
                val chunk = readExact(input, length)

                if (frameType == 0x00 || frameType == 0x01) {
                    if (current == 0) {
                        video = ByteArray(0); videoTotal = total
                        videoPrevious = -1; keyFrame = frameType == 0x00
                    }
                    if (videoTotal == 0 || current != videoPrevious + 1) {
                        videoTotal = 0; continue
                    }
                    videoPrevious = current
                    video += chunk
                    if (current == videoTotal - 1 && video.size > 16) {
                        cb.onVideoFrame(video.copyOfRange(16, video.size), keyFrame)
                        video = ByteArray(0); videoTotal = 0
                    }
                } else if (frameType == 0x16) {
                    if (current == 0) {
                        audio = ByteArray(0); audioTotal = total; audioPrevious = -1
                    }
                    if (audioTotal == 0 || current != audioPrevious + 1) {
                        audioTotal = 0; continue
                    }
                    audioPrevious = current
                    audio += chunk
                    if (current == audioTotal - 1 && audio.size > 4) {
                        cb.onAudioFrame(audio.copyOfRange(4, audio.size))
                        audio = ByteArray(0); audioTotal = 0
                    }
                }
            }
        }
    }

    private fun makePassword(password: String): ByteArray {
        val key = "macrovideo+*#!^@".toByteArray(Charsets.ISO_8859_1)
        val chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz1234567890!@#$%^&*()_+-="
        val randomKey = buildString(16) {
            val random = SecureRandom()
            repeat(16) { append(chars[random.nextInt(chars.length)]) }
        }.toByteArray(Charsets.ISO_8859_1)
        val raw = password.toByteArray(Charsets.ISO_8859_1)
        val padded = ByteArray(raw.size + (16 - raw.size % 16))
        System.arraycopy(raw, 0, padded, 0, raw.size)
        val first = Cipher.getInstance("AES/ECB/NoPadding").run {
            init(Cipher.ENCRYPT_MODE, SecretKeySpec(key, "AES")); doFinal(padded)
        }
        val second = Cipher.getInstance("AES/ECB/NoPadding").run {
            init(Cipher.ENCRYPT_MODE, SecretKeySpec(randomKey, "AES")); doFinal(first)
        }
        return randomKey + second
    }

    private fun readExact(input: java.io.InputStream, size: Int): ByteArray {
        val bytes = ByteArray(size)
        var offset = 0
        while (offset < size) {
            val n = input.read(bytes, offset, size - offset)
            if (n < 0) throw EOFException("V380 akışı beklenmedik şekilde kapandı")
            offset += n
        }
        return bytes
    }

    private fun readAtLeast(input: java.io.InputStream, minimum: Int, maximum: Int): ByteArray {
        val bytes = ByteArray(maximum)
        val n = input.read(bytes)
        if (n < minimum) throw EOFException("V380 stream login yanıtı eksik")
        return bytes.copyOf(n)
    }
}
'''
(ROOT / "V380ProtocolClient.kt").write_text(client, encoding="utf-8")
license_text = """MIT License

Copyright (c) 2026 Umar

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
"""
asset = Path("source/bulutkamera-work/app/src/main/assets")
asset.mkdir(parents=True, exist_ok=True)
(asset / "v380-client-LICENSE.txt").write_text(license_text, encoding="utf-8")
print("V380 TCP/H.264 transport module added without changing the existing Dahua P2P path.")
