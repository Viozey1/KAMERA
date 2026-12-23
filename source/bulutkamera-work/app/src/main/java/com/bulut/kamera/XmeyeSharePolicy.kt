package com.bulut.kamera

/** No assumption about infoTime units or expiration; respect an explicit native rejection. */
internal object XmeyeSharePolicy {
    const val MAX_QR_BYTES = 16 * 1024
    const val MAX_DECODED_BYTES = 32 * 1024
    const val MAX_DEPTH = 12

    /** Respect explicit validity flags if the SDK actually returns them; never infer infoTime units. */
    fun explicitlyExpired(expired: Any?, valid: Any?): Boolean =
        booleanValue(expired) == true || booleanValue(valid) == false

    private fun booleanValue(value: Any?): Boolean? = when (value) {
        is Boolean -> value
        is String -> when (value.trim().lowercase(java.util.Locale.ROOT)) {
            "true" -> true
            "false" -> false
            else -> null
        }
        else -> null
    }

    fun bounded(value: String, limit: Int): Boolean =
        value.length <= limit && value.toByteArray(Charsets.UTF_8).size <= limit

    /** Never take a UID from one record and credentials from another. */
    fun <T> uniqueRecord(records: List<T>): T? = records.distinct().singleOrNull()

    fun decoderNames(recognizedShare: Boolean): List<String> =
        if (recognizedShare) listOf("DecGeneralDevInfo")
        else listOf("DecGeneralDevInfo", "DecQRCodeDevInfo", "DecDevInfo")

    /** A negative native result or an explicit false success flag is never an accepted share. */
    fun explicitlyRejected(success: Any?, result: Any?): Boolean {
        val numeric = when (result) {
            is Number -> result.toLong()
            is String -> result.toLongOrNull()
            else -> null
        }
        return booleanValue(success) == false || numeric?.let { it < 0 } == true
    }
}
