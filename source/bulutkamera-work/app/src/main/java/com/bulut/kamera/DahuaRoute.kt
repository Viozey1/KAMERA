package com.bulut.kamera

import org.json.JSONObject

/** Reusable preferences only. No addresses, relay tokens, salts, or credentials. */
internal data class DahuaRoute(
    val engine: Engine,
    val profile: String,
    val transport: Transport,
    val type: Int,
    val streams: Int,
    val remoteRtspPort: Int = 554
) {
    enum class Engine { UNIFIED }
    enum class Transport { AUTO, DIRECT, UDP, TCP }

    init {
        require(type in 0..1)
        require(streams in 1..9)
        require(remoteRtspPort in 1..65535)
        require(profile in setOf("", "easy4ip", "smartpss", "dmss"))
    }

    fun encode() = JSONObject().put("version", 1).put("engine", engine.name)
        .put("profile", profile).put("transport", transport.name).put("type", type)
        .put("streams", streams).put("remoteRtspPort", remoteRtspPort)
        .put("localRtspBase", 1554).put("localHttpPort", 18080).toString()

    companion object {
        fun decode(raw: String?): DahuaRoute? = runCatching {
            val obj = JSONObject(raw ?: return null)
            require(obj.getInt("version") == 1)
            require(obj.getInt("localRtspBase") == 1554 && obj.getInt("localHttpPort") == 18080)
            val oldEngine = obj.getString("engine")
            require(oldEngine in setOf("PRIMARY", "SECONDARY", "THIRD", "UNIFIED"))
            DahuaRoute(Engine.UNIFIED, obj.getString("profile"),
                Transport.valueOf(obj.getString("transport")), obj.getInt("type"),
                obj.getInt("streams"), obj.getInt("remoteRtspPort"))
        }.getOrNull()

        fun mayRediscover(details: String, deniedEarlier: Boolean): Boolean =
            !deniedEarlier && !DahuaEnginePolicy.authorizationDenied(details)

        // A route that opened a tunnel but never supplied video is not a
        // successful route. Prefer a different, not-yet-requested transport.
        fun nextMediaTransport(observed: Transport, udpTried: Boolean, tcpTried: Boolean): Transport? =
            when {
                observed != Transport.UDP && !udpTried -> Transport.UDP
                observed != Transport.TCP && !tcpTried -> Transport.TCP
                else -> null
            }

        fun observedTransport(logs: String, requested: Transport): Transport {
            // The first engine's multi-port summary cannot distinguish all
            // TCP/UDP relay combinations. Retain its proven launch preference
            // unless the output explicitly identifies another path.
            val direct = logs.lastIndexOf("Connected via direct path!", ignoreCase = true)
            val relay = logs.lastIndexOf("Using relay path", ignoreCase = true)
            val switched = logs.lastIndexOf("Link switched to the direct path", ignoreCase = true)
            val tcpFailed = maxOf(logs.lastIndexOf("TCP relay unavailable", ignoreCase = true),
                logs.lastIndexOf("TCP relay attach failed", ignoreCase = true))
            if (switched >= 0 || direct > relay) return Transport.DIRECT
            if (relay >= 0 && requested == Transport.AUTO) return Transport.UDP
            if (requested == Transport.TCP && tcpFailed >= 0) return Transport.UDP
            return requested
        }
    }

    fun preferredWire() = when (transport) {
        Transport.DIRECT -> "direct"
        Transport.UDP -> "udp"
        Transport.TCP -> "tcp"
        Transport.AUTO -> ""
    }
}
