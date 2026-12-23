package com.bulut.kamera

import java.util.Locale

/** Bounded, distinct devices. Never log in twice to one recorder in an independent-device grid. */
internal object XmeyeMultiPolicy {
    const val MAX_DEVICES = 4
    fun normalized(uid: String): String = uid.trim().uppercase(Locale.ROOT)
    fun valid(uids: List<String>): Boolean {
        val keys = uids.map(::normalized)
        return keys.size in 2..MAX_DEVICES && keys.none { it.isBlank() } && keys.distinct().size == keys.size
    }
}
