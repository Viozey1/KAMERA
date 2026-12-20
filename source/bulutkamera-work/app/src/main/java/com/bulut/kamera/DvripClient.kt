package com.bulut.kamera

import org.json.JSONObject
import java.io.BufferedInputStream
import java.io.BufferedOutputStream
import java.net.InetSocketAddress
import java.net.Socket
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.security.MessageDigest

/** Minimal DVRIP-Web login probe for Xiongmai/XMEye/iCSee-family devices.
 * This verifies control-channel authentication only; live video remains RTSP.
 * The protocol is proprietary and firmware compatibility varies.
 */
class DvripClient(
    private val connectTimeoutMs: Int = 4_000,
    private val readTimeoutMs: Int = 5_000
) {
    data class LoginResult(val sessionId: Long, val channelCount: Int, val deviceType: String)

    fun login(host: String, port: Int = DEFAULT_PORT, username: String, password: String): LoginResult {
        require(host.isNotBlank()) { "Host boş olamaz" }
        require(port in 1..65535) { "Port geçersiz" }
        Socket().use { socket ->
            socket.connect(InetSocketAddress(host, port), connectTimeoutMs)
            socket.soTimeout = readTimeoutMs
            val input = BufferedInputStream(socket.getInputStream())
            val output = BufferedOutputStream(socket.getOutputStream())
            val request = JSONObject()
                .put("EncryptType", "MD5")
                .put("LoginType", "DVRIP-Web")
                .put("PassWord", SofiaHash.hash(password))
                .put("UserName", username)
            output.write(DvripFrame.encode(messageId = MSG_LOGIN, sessionId = 0, sequence = 0, payload = request.toString(), jsonNewline = true))
            output.flush()
            val response = DvripFrame.read(input)
            require(response.messageId == MSG_LOGIN_RESPONSE) { "Beklenmeyen DVRIP yanıtı: ${response.messageId}" }
            val json = JSONObject(response.payload.trimEnd('\u0000', '\n', '\r'))
            val ret = json.optInt("Ret", -1)
            if (ret != 100) {
                val reason = when (ret) {
                    203 -> "Kullanıcı adı veya parola reddedildi (Ret 203)"
                    205 -> "Cihaz DVRIP-Web girişini reddetti (Ret 205); firmware uyumsuz olabilir"
                    else -> "DVRIP giriş başarısız (Ret $ret)"
                }
                throw SecurityException(reason)
            }
            val rawSession = json.optString("SessionID", "0x0")
            val session = rawSession.removePrefix("0x").toLongOrNull(16)
                ?: throw IllegalStateException("Cihaz geçerli SessionID döndürmedi")
            return LoginResult(session, json.optInt("ChannelNum", 1), json.optString("DeviceType", "Bilinmiyor"))
        }
    }

    companion object { const val DEFAULT_PORT = 34567; const val MSG_LOGIN = 1000; const val MSG_LOGIN_RESPONSE = 1001 }
}

/** DVRIP 20-byte little-endian frame header. */
data class DvripPacket(val messageId: Int, val sessionId: Long, val sequence: Long, val payload: String)

object DvripFrame {
    private const val HEADER_SIZE = 20
    private const val MAGIC = 0xFF
    private const val MAX_PAYLOAD = 4 * 1024 * 1024

    fun encode(messageId: Int, sessionId: Long, sequence: Long, payload: String, jsonNewline: Boolean = true): ByteArray {
        val suffix = if (jsonNewline) "\n\u0000" else "\u0000"
        val bytes = (payload + suffix).toByteArray(Charsets.UTF_8)
        require(bytes.size <= MAX_PAYLOAD) { "DVRIP payload çok büyük" }
        val header = ByteBuffer.allocate(HEADER_SIZE).order(ByteOrder.LITTLE_ENDIAN)
        header.put(MAGIC.toByte()); header.put(1.toByte()); header.putShort(0)
        header.putInt(sessionId.toInt()); header.putInt(sequence.toInt()); header.putShort(0)
        header.putShort(messageId.toShort()); header.putInt(bytes.size)
        return header.array() + bytes
    }

    fun read(input: java.io.InputStream): DvripPacket {
        val header = ByteArray(HEADER_SIZE)
        readFully(input, header)
        val b = ByteBuffer.wrap(header).order(ByteOrder.LITTLE_ENDIAN)
        require((b.get().toInt() and 0xff) == MAGIC) { "DVRIP magic geçersiz" }
        b.get(); b.short
        val session = b.int.toLong() and 0xffffffffL
        val sequence = b.int.toLong() and 0xffffffffL
        b.short
        val messageId = b.short.toInt() and 0xffff
        val length = b.int
        require(length in 0..MAX_PAYLOAD) { "DVRIP payload uzunluğu geçersiz: $length" }
        val payload = ByteArray(length)
        readFully(input, payload)
        return DvripPacket(messageId, session, sequence, String(payload, Charsets.UTF_8))
    }

    private fun readFully(input: java.io.InputStream, target: ByteArray) {
        var offset = 0
        while (offset < target.size) {
            val count = input.read(target, offset, target.size - offset)
            if (count < 0) throw java.io.EOFException("DVRIP frame tamamlanmadan bağlantı kapandı")
            offset += count
        }
    }
}

/** Sofia/base-62 MD5 transform used by DVRIP-Web login on confirmed Xiongmai firmware. */
object SofiaHash {
    private const val ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    fun hash(password: String): String {
        val digest = MessageDigest.getInstance("MD5").digest(password.toByteArray(Charsets.UTF_8))
        return buildString(8) {
            for (i in 0 until 16 step 2) {
                val value = ((digest[i].toInt() and 0xff) + (digest[i + 1].toInt() and 0xff)) % 62
                append(ALPHABET[value])
            }
        }
    }
}
