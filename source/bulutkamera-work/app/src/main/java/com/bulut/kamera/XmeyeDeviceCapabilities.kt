package com.bulut.kamera

import org.json.JSONObject

/** Read-only device capability parsing. A DVR's result is not proof that each attached camera can move. */
object XmeyeDeviceCapabilities {
    const val GET_CONFIG_JSON = 5128
    const val MAX_PAYLOAD = 64 * 1024
    const val SYSTEM_FUNCTION = "SystemFunction"
    const val SYSTEM_INFO = "SystemInfo"

    enum class Ptz { REPORTED, NOT_REPORTED, UNKNOWN }
    enum class Route { P2P, RELAY, DIRECT_IP, UNKNOWN }

    fun route(code: Int): Route = when (code) {
        0 -> Route.P2P
        1 -> Route.RELAY
        2 -> Route.DIRECT_IP
        else -> Route.UNKNOWN
    }

    /** SDK may return the config object directly or inside the named response envelope. */
    fun ptz(payload: ByteArray?): Ptz {
        if (payload == null || payload.size !in 1..MAX_PAYLOAD) return Ptz.UNKNOWN
        val json = runCatching {
            val text = payload.toString(Charsets.UTF_8).trimEnd('\u0000').trim()
            JSONObject(text)
        }.getOrNull() ?: return Ptz.UNKNOWN
        if (json.has("Name") && json.optString("Name") != SYSTEM_FUNCTION) return Ptz.UNKNOWN
        // Do not treat a protocol-level error as valid capability data.
        if (json.has("Ret") && json.optInt("Ret", -1) != 100) return Ptz.UNKNOWN
        val config = json.optJSONObject(SYSTEM_FUNCTION) ?: json
        val other = config.optJSONObject("OtherFunction") ?: return Ptz.UNKNOWN
        val values = listOf(
            other.opt("SupportPTZDirectionControl"),
            other.opt("SupportPTZDirectionHorizontalControl"),
            other.opt("SupportPTZDirectionVerticalControl")
        )
        return ptzFlags(values)
    }

    // Accept real JSON booleans only. Missing or differently typed values stay unknown.
    internal fun ptzFlags(values: List<Any?>): Ptz = when {
        values.any { it == true } -> Ptz.REPORTED
        values.size == 3 && values.all { it == false } -> Ptz.NOT_REPORTED
        else -> Ptz.UNKNOWN
    }
}
