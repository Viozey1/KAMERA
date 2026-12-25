package com.bulut.kamera

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/** Reads the recorder's channel titles from its CGI interface (LAN or DMSS P2P HTTP forward). */
object DahuaChannelDiscovery {
    data class Channel(val number: Int, val name: String)

    // Strict mode is used only by Dahua P2P verification. A credential or
    // permission refusal must not be overwritten by a later retry's I/O error.
    internal class AuthorizationDenied : IllegalStateException("AUTHORIZATION_DENIED: Dahua kanal erişimi reddedildi")

    private class UnsupportedChannelService : IllegalStateException("Dahua HTTP kanal servisi desteklenmiyor")

    /** Only the current application's P2P loopback may use the private port.
     * A new authenticated device session is required; never fall through a denial.
     */
    internal fun parsePrivateChannels(raw: String): List<Channel> {
        val response = try { JSONObject(raw) } catch (_: Exception) {
            throw IllegalStateException("Dahua cihaz kanal yanıtı geçersiz")
        }
        if (response.optInt("id", -1) != 256)
            throw IllegalStateException("Dahua cihaz kanal yanıtı eşleşmedi")
        if (response.opt("result") == false) throw AuthorizationDenied()
        if (response.opt("result") != true)
            throw IllegalStateException("Dahua cihaz kanal sorgusu sonucu geçersiz")
        val table = response.optJSONObject("params")?.optJSONArray("table")
            ?: throw IllegalStateException("Dahua cihaz kanal listesi desteklenmiyor")
        if (table.length() !in 1..256)
            throw IllegalStateException("Dahua cihaz kanal listesi geçersiz")
        return (0 until table.length()).map { index ->
            val entry = table.optJSONObject(index)
                ?: throw IllegalStateException("Dahua cihaz kanal kaydı geçersiz")
            val name = (entry.opt("Name") as? String)
                ?: throw IllegalStateException("Dahua cihaz kanal adı geçersiz")
            Channel(index + 1, name.trim().take(160).ifBlank { "Kanal ${index + 1}" })
        }
    }

    private fun fetchPrivate(username: String, password: String): List<Channel> {
        val raw = try { DahuaPrivateChannelQuery.query(username, password) }
        catch (_: DahuaPrivateChannelQuery.Denied) { throw AuthorizationDenied() }
        catch (_: java.io.IOException) {
            throw IllegalStateException("Dahua cihaz bağlantısından kanal bilgisi alınamadı")
        }
        return parsePrivateChannels(raw)
    }

    fun fetch(host: String, port: Int, username: String, password: String,
              stopOnAuthorizationDenied: Boolean = false): List<Channel> {
        val privateFallback = stopOnAuthorizationDenied && host == "127.0.0.1" && port == 18080
        val path = "/cgi-bin/configManager.cgi?action=getConfig&name=ChannelTitle"
        val url = URL("http://$host:$port$path")
        fun request(auth: String? = null): Triple<Int, String, String> {
            val c = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                if (stopOnAuthorizationDenied) instanceFollowRedirects = false
                connectTimeout = 8000
                readTimeout = 8000
                setRequestProperty("Accept", "text/plain")
                if (auth != null) setRequestProperty("Authorization", auth)
            }
            return try {
                val code = c.responseCode
                val challenge = c.getHeaderField("WWW-Authenticate").orEmpty()
                if (stopOnAuthorizationDenied && (code == 403 || (code == 401 && auth != null))) {
                    throw AuthorizationDenied()
                }
                // Do not let an error-body read mask the HTTP status (notably
                // an initial Digest challenge on a tunnel that then drops).
                if (stopOnAuthorizationDenied && code !in 200..299) return Triple(code, "", challenge)
                val body = (if (code in 200..299) c.inputStream else c.errorStream)
                    ?.bufferedReader()?.use { it.readText() }.orEmpty()
                Triple(code, body, challenge)
            } finally { c.disconnect() }
        }

        var lastFailure: Throwable? = null
        repeat(3) { attempt ->
          try {
        val first = request()
        if (stopOnAuthorizationDenied && first.first == 403) throw AuthorizationDenied()
        val body = if (first.first == 401) {
            val challenge = first.third
            if (stopOnAuthorizationDenied && !challenge.contains("Digest", ignoreCase = true)) throw AuthorizationDenied()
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
            if (stopOnAuthorizationDenied && second.first in listOf(401, 403)) throw AuthorizationDenied()
            if (privateFallback && second.first in setOf(404, 405, 501)) throw UnsupportedChannelService()
            if (second.first !in 200..299) throw IllegalStateException("Dahua HTTP kimlik doğrulama hatası: HTTP ${second.first}" + if (stopOnAuthorizationDenied) "" else " ${second.second.take(120)}")
            second.second
        } else {
            if (privateFallback && first.first in setOf(404, 405, 501)) throw UnsupportedChannelService()
            if (first.first !in 200..299) throw IllegalStateException("Dahua HTTP kanal isteği başarısız: HTTP ${first.first}" + if (stopOnAuthorizationDenied) "" else " ${first.second.take(120)}")
            first.second
        }

        val entries = Regex("""(?im)^\s*(?:table\.)?ChannelTitle\[(\d+)\]\.Name\s*=\s*(.*?)\s*$""")
            .findAll(body).mapNotNull { m ->
                val index = m.groupValues[1].toIntOrNull() ?: return@mapNotNull null
                val name = m.groupValues[2].trim().ifBlank { "Kanal ${index + 1}" }
                Channel(index + 1, name)
            }.sortedBy { it.number }.toList()
        if (entries.isNotEmpty()) return entries
        if (privateFallback) throw UnsupportedChannelService()
        throw IllegalStateException("Dahua kanal listesi boş döndü")
          } catch (e: Exception) {
            if (stopOnAuthorizationDenied && (e is AuthorizationDenied ||
                    e.message.orEmpty().contains("Digest challenge alanı eksik"))) throw AuthorizationDenied()
            if (privateFallback && e is UnsupportedChannelService) return fetchPrivate(username, password)
            // The HTTP service may be absent on newer firmware. After one
            // bounded retry of an I/O failure, authenticate on the existing
            // private tunnel rather than repeating the same unavailable CGI.
            if (privateFallback && attempt >= 1 && DahuaEnginePolicy.discoveryTransportFailure(e))
                return fetchPrivate(username, password)
            lastFailure = e
            if (attempt < 2) Thread.sleep(700L)
          }
        }
        throw IllegalStateException("Dahua kanal keşfi 3 denemede başarısız: ${lastFailure?.message ?: "bilinmeyen hata"}", lastFailure)
    }
    // P2P_DISCOVERY_RETRY_V2
}
