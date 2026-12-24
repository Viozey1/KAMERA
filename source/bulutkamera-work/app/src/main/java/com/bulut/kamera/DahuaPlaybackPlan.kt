package com.bulut.kamera

/** Only playback preferences: never a session or an authorization grant. */
internal enum class DahuaPlaybackMethod { DIRECT_RTSP, HTTP_MPEG_TS }

internal data class DahuaPlaybackAttempt(val method: DahuaPlaybackMethod, val sub: Boolean)

internal class DahuaPlaybackPlan(requestedSub: Boolean, val rememberedMethod: DahuaPlaybackMethod?) {
    // Build 147: exhaust both direct Media3 qualities before entering the
    // additional RTSP -> MPEG-TS -> HTTP pipeline. A cached HTTP success is
    // still recorded, but must not mask a newly restored direct route.
    val attempts = listOf(
        DahuaPlaybackAttempt(DahuaPlaybackMethod.DIRECT_RTSP, requestedSub),
        DahuaPlaybackAttempt(DahuaPlaybackMethod.DIRECT_RTSP, !requestedSub),
        DahuaPlaybackAttempt(DahuaPlaybackMethod.HTTP_MPEG_TS, requestedSub),
        DahuaPlaybackAttempt(DahuaPlaybackMethod.HTTP_MPEG_TS, !requestedSub)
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

        // Preserve only protocol status (never URLs, passwords or raw response bodies).
        private val rtspStatus = Regex("""(?i)\b(?:DESCRIBE|SETUP|PLAY|OPTIONS|GET_PARAMETER)\s+[1-5][0-9]{2}\b""")
        fun protocolStatus(details: String, httpStatus: Int?): String? =
            httpStatus?.takeIf { it in 100..599 }?.let { "HTTP $it" }
                ?: rtspStatus.find(details)?.value

        const val FIRST_FRAME_TIMEOUT_MS = 25_000L
        const val MAX_ATTEMPTS = 4
        const val ROUTE_TRIAL_TIMEOUT_MS = FIRST_FRAME_TIMEOUT_MS * MAX_ATTEMPTS + 5_000L
    }
}
