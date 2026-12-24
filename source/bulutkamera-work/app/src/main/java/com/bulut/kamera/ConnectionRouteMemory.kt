package com.bulut.kamera

import java.security.MessageDigest

data class SavedRoute(
    val kind: String,
    val p2pType: Int,
    val p2pMode: Int,
    val p2pApp: String,
    val rtspPath: String,
    val rtspPort: Int,
    val transport: String,
    val verifiedAt: Long,
    val failCount: Int
)

object ConnectionRouteMemory {
    const val MAX_AGE_MS = 30L * 24 * 60 * 60 * 1000
    const val CHANNEL_MAX_AGE_MS = 24L * 60 * 60 * 1000
    const val LIST_KEEP_ALIVE_MS = 10L * 60 * 1000
    const val BACKGROUND_KEEP_ALIVE_MS = 5L * 60 * 1000
    const val FAST_TUNNEL_TIMEOUT_MS = 35_000L
    const val FIRST_FRAME_TIMEOUT_MS = 12_000L

    fun isFresh(route: SavedRoute, now: Long, maxAgeMs: Long = MAX_AGE_MS): Boolean =
        route.verifiedAt > 0 && now >= route.verifiedAt && now - route.verifiedAt < maxAgeMs

    fun shouldUseFastPath(route: SavedRoute?, now: Long = System.currentTimeMillis()): Boolean =
        route != null && route.failCount in 0..1 && isFresh(route, now) &&
            when (route.kind) {
                "p2p" -> route.p2pType in 0..1 && route.p2pMode in 0..2 && route.p2pApp.lowercase(java.util.Locale.ROOT) in setOf("dmss", "smartpss")
                "direct" -> safeDirectPath(route.rtspPath) && route.rtspPort in 1..65535 &&
                    route.transport in setOf("tcp", "udp")
                else -> false
            }

    fun onSuccess(old: SavedRoute?, new: SavedRoute, now: Long): SavedRoute =
        (old?.takeIf { it == new } ?: new).copy(verifiedAt = now, failCount = 0)

    fun onFailure(route: SavedRoute): SavedRoute = route.copy(failCount = route.failCount.coerceIn(0, 2).let { (it + 1).coerceAtMost(2) })
    fun invalidate(): SavedRoute? = null

    fun sha256(value: String): String = MessageDigest.getInstance("SHA-256")
        .digest(value.toByteArray(Charsets.UTF_8)).joinToString("") { "%02x".format(it.toInt() and 0xff) }

    // Length-prefix every component to avoid ambiguous concatenation; never persist the key.
    fun tunnelKey(serial: String, user: String, passHash: String, type: Int, mode: Int, portCount: Int): String =
        sha256(listOf(serial.uppercase(java.util.Locale.ROOT), user, passHash, type.toString(), mode.toString(), portCount.toString())
            .joinToString("") { "${it.length}:$it" })

    fun channelsStale(lastFetchAt: Long, now: Long, maxAgeMs: Long = CHANNEL_MAX_AGE_MS): Boolean =
        lastFetchAt <= 0 || now < lastFetchAt || now - lastFetchAt >= maxAgeMs

    // Only definitive active-path messages; an attempted attach or a failed path is not proof.
    fun effectiveP2pMode(requested: Int, diagnostics: String): Int {
        var mode = requested
        diagnostics.lineSequence().forEach { line ->
            val lower = line.lowercase(java.util.Locale.ROOT)
            when {
                "tcp relay channel attached" in lower -> mode = 2
                "relay path active" in lower || "udp relay forced — using on-demand bind" in lower ||
                    "opening tunnel immediately on relay" in lower || "stun punch failed! using relay path" in lower -> mode = 1
                "link switch: direct punch confirmed" in lower || "direct data path: sync only" in lower -> mode = 0
            }
        }
        return mode
    }

    fun authorizationDenied(details: String): Boolean =
        Regex("(?i)(?:HTTP(?:/[^ ]+)?|RTSP(?:/[^ ]+)?|OPTIONS|DESCRIBE|SETUP|PLAY|PAUSE|TEARDOWN|GET_PARAMETER|status(?: code)?|code|error)[:= ]+\\s*(?:401|403)\\b|\\b(?:401|403)\\s+(?:unauthori[sz]ed|forbidden)|AUTHORIZATION_DENIED|AUTHENTICATION_(?:FAILED|DENIED)|authentication fail(?:ed|ure)|requires authentication|authorization fail(?:ed|ure)|wrong password|invalid password|yanlış parola|yanlis parola|yetkilendirme").containsMatchIn(details) ||
            details.trim() in setOf("401", "403")

    // Do not copy credential-bearing RTSP paths (e.g. XMEye's user/password path) into route memory.
    fun safeDirectPath(path: String): Boolean {
        val decoded = runCatching { java.net.URLDecoder.decode(path, "UTF-8") }.getOrElse { return false }
        return path.startsWith("/") && !decoded.startsWith("//") && '@' !in decoded &&
            !Regex("(?i)(?:password|passwd|pwd|token|secret|authorization|user(?:name)?)\\s*=").containsMatchIn(decoded)
    }
}
