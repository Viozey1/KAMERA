package com.bulut.kamera

import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/** Reads the recorder's channel titles from its CGI interface (LAN or DMSS P2P HTTP forward). */
object DahuaChannelDiscovery {
    data class Channel(val number: Int, val name: String)

    fun fetch(host: String, port: Int, username: String, password: String): List<Channel> {
        val path = "/cgi-bin/configManager.cgi?action=getConfig&name=ChannelTitle"
        val url = URL("http://$host:$port$path")
        fun request(auth: String? = null): Triple<Int, String, String> {
            val c = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = 8000
                readTimeout = 8000
                setRequestProperty("Accept", "text/plain")
                if (auth != null) setRequestProperty("Authorization", auth)
            }
            return try {
                val code = c.responseCode
                val challenge = c.getHeaderField("WWW-Authenticate").orEmpty()
                val body = (if (code in 200..299) c.inputStream else c.errorStream)
                    ?.bufferedReader()?.use { it.readText() }.orEmpty()
                Triple(code, body, challenge)
            } finally { c.disconnect() }
        }

        var lastFailure: Throwable? = null
        repeat(3) { attempt ->
          try {
        val first = request()
        val body = if (first.first == 401) {
            val challenge = first.third
            val realm = Regex("realm=\"([^\"]*)\"").find(challenge)?.groupValues?.get(1) ?: throw IllegalStateException("Dahua HTTP Digest challenge alanı eksik")
            val nonce = Regex("nonce=\"([^\"]*)\"").find(challenge)?.groupValues?.get(1) ?: throw IllegalStateException("Dahua HTTP Digest challenge alanı eksik")
            val qop = Regex("qop=\"([^\"]*)\"").find(challenge)?.groupValues?.get(1)
                ?.split(",")?.firstOrNull { it.trim() == "auth" }?.trim() ?: "auth"
            val opaque = Regex("opaque=\"([^\"]*)\"").find(challenge)?.groupValues?.get(1)
            val nc = "00000001"
            val cnonce = java.util.UUID.randomUUID().toString().replace("-", "").take(16)
            fun md5(v: String) = MessageDigest.getInstance("MD5").digest(v.toByteArray()).joinToString("") { "%02x".format(it) }
            val ha1 = md5("$username:$realm:$password")
            val ha2 = md5("GET:$path")
            val response = md5("$ha1:$nonce:$nc:$cnonce:$qop:$ha2")
            val header = buildString {
                append("Digest username=\"$username\", realm=\"$realm\", nonce=\"$nonce\", uri=\"$path\", ")
                append("algorithm=MD5, response=\"$response\", qop=$qop, nc=$nc, cnonce=\"$cnonce\"")
                if (!opaque.isNullOrBlank()) append(", opaque=\"$opaque\"")
            }
            val second = request(header)
            if (second.first !in 200..299) throw IllegalStateException("Dahua HTTP kimlik doğrulama hatası: HTTP ${second.first} ${second.second.take(120)}")
            second.second
        } else {
            if (first.first !in 200..299) throw IllegalStateException("Dahua HTTP kanal isteği başarısız: HTTP ${first.first} ${first.second.take(120)}")
            first.second
        }

        val entries = Regex("""(?im)^\s*(?:table\.)?ChannelTitle\[(\d+)\]\.Name\s*=\s*(.*?)\s*$""")
            .findAll(body).mapNotNull { m ->
                val index = m.groupValues[1].toIntOrNull() ?: return@mapNotNull null
                val name = m.groupValues[2].trim().ifBlank { "Kanal ${index + 1}" }
                Channel(index + 1, name)
            }.sortedBy { it.number }.toList()
        if (entries.isNotEmpty()) return entries
        throw IllegalStateException("Dahua kanal listesi boş döndü")
          } catch (e: Exception) {
            lastFailure = e
            if (attempt < 2) Thread.sleep(700L)
          }
        }
        throw IllegalStateException("Dahua kanal keşfi 3 denemede başarısız: ${lastFailure?.message ?: "bilinmeyen hata"}", lastFailure)
    }
    // P2P_DISCOVERY_RETRY_V2
}
