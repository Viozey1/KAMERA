package com.bulut.kamera

/** Only playback preferences: never a session or an authorization grant. */
internal enum class DahuaPlaybackMethod { DIRECT_RTSP, HTTP_MPEG_TS }

internal data class DahuaPlaybackAttempt(val method: DahuaPlaybackMethod, val sub: Boolean)

internal class DahuaPlaybackPlan(requestedSub: Boolean, remembered: DahuaPlaybackMethod?) {
    private val first = remembered ?: DahuaPlaybackMethod.DIRECT_RTSP
    private val second = if (first == DahuaPlaybackMethod.DIRECT_RTSP)
        DahuaPlaybackMethod.HTTP_MPEG_TS else DahuaPlaybackMethod.DIRECT_RTSP

    val attempts = listOf(
        DahuaPlaybackAttempt(first, requestedSub),
        DahuaPlaybackAttempt(second, requestedSub),
        DahuaPlaybackAttempt(first, !requestedSub),
        DahuaPlaybackAttempt(second, !requestedSub)
    )
    private var nextIndex = 0

    /** Explicit authorization failures must never advance to another method. */
    fun next(authorizationDenied: Boolean = false): DahuaPlaybackAttempt? {
        if (authorizationDenied) nextIndex = attempts.size
        return attempts.getOrNull(nextIndex)?.also { nextIndex++ }
    }

    companion object {
        // Media3 RTSP terminal errors can report e.g. "DESCRIBE 401"
        // without the HTTP reason phrase. Match methods rather than bare numbers.
        private val rtspDenied = Regex("""(?i)\b(?:DESCRIBE|SETUP|PLAY|OPTIONS|GET_PARAMETER)\s+(?:401|403)\b""")
        fun authorizationDenied(details: String): Boolean =
            DahuaEnginePolicy.authorizationDenied(details) || rtspDenied.containsMatchIn(details)

        const val FIRST_FRAME_TIMEOUT_MS = 25_000L
        const val MAX_ATTEMPTS = 4
        const val ROUTE_TRIAL_TIMEOUT_MS = FIRST_FRAME_TIMEOUT_MS * MAX_ATTEMPTS + 5_000L
    }
}
