package com.bulut.kamera

/** FunSDK Android enumeration, EMSG_START/STOP_SAVE_MEDIA_FILE, EMSG_SAVE_IMAGE_FILE. */
internal object XmeyeNativeMediaEvents {
    const val RECORD_START = 5505
    const val RECORD_STOP = 5506
    const val SNAPSHOT = 5507

    fun matches(expected: Int, actual: Int?, expectedPath: String, actualPath: String?): Boolean {
        if (expected <= 0) return false
        if (actual != null && actual != 0) return actual == expected
        // Fallback only when SDK reports our exact unique private file path.
        return actualPath != null && actualPath == expectedPath
    }
}
