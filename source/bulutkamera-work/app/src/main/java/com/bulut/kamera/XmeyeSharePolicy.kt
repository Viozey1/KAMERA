package com.bulut.kamera

/** No assumption about infoTime units or expiration; respect an explicit native rejection. */
internal object XmeyeSharePolicy {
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
        return success == false || numeric?.let { it < 0 } == true
    }
}
