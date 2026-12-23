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
    data class Directions(val horizontal: Boolean = false, val vertical: Boolean = false)


    fun route(code: Int): Route = when (code) {
        0 -> Route.P2P
        1 -> Route.RELAY
        2 -> Route.DIRECT_IP
        else -> Route.UNKNOWN
    }

    /** SDK may return the config object directly or inside the named response envelope. */
    private fun readPtzFlags(payload: ByteArray?): List<Any?>? {
        if (payload == null || payload.size !in 1..MAX_PAYLOAD) return null
        val json = runCatching {
            val text = payload.toString(Charsets.UTF_8).trimEnd('\u0000').trim()
            JSONObject(text)
        }.getOrNull() ?: return null
        if (json.has("Name") && json.optString("Name") != SYSTEM_FUNCTION) return null
        // Do not treat a protocol-level error as valid capability data.
        if (json.has("Ret") && json.optInt("Ret", -1) != 100) return null
        val config = json.optJSONObject(SYSTEM_FUNCTION) ?: json
        val other = config.optJSONObject("OtherFunction") ?: return null
        val values = listOf(
            other.opt("SupportPTZDirectionControl"),
            other.opt("SupportPTZDirectionHorizontalControl"),
            other.opt("SupportPTZDirectionVerticalControl")
        )
        return values
    }

    fun ptz(payload: ByteArray?): Ptz = ptzFlags(readPtzFlags(payload).orEmpty())

    fun directions(payload: ByteArray?): Directions = directionFlags(readPtzFlags(payload).orEmpty())

    internal fun directionFlags(values: List<Any?>): Directions {
        if (values.size != 3) return Directions()
        val generic = values[0] == true
        val horizontalOnly = values[1] == true
        val verticalOnly = values[2] == true
        // Respect explicit axis-specific capability flags from the vendor demo.
        if (horizontalOnly || verticalOnly) return Directions(horizontalOnly, verticalOnly)
        return if (generic) Directions(true, true) else Directions()
    }

    // Accept real JSON booleans only. Missing or differently typed values stay unknown.
    internal fun ptzFlags(values: List<Any?>): Ptz = when {
        values.any { it == true } -> Ptz.REPORTED
        values.size == 3 && values.all { it == false } -> Ptz.NOT_REPORTED
        else -> Ptz.UNKNOWN
    }
}
