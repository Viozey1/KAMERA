package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class DahuaPlaybackPlanTest {
    @Test fun directReferenceFirstThenHttpSameQuality() {
        val plan = DahuaPlaybackPlan(false, null)
        assertEquals(DahuaPlaybackAttempt(DahuaPlaybackMethod.DIRECT_RTSP, false), plan.next())
        assertEquals(DahuaPlaybackAttempt(DahuaPlaybackMethod.HTTP_MPEG_TS, false), plan.next())
        assertEquals(DahuaPlaybackAttempt(DahuaPlaybackMethod.DIRECT_RTSP, true), plan.next())
        assertEquals(DahuaPlaybackAttempt(DahuaPlaybackMethod.HTTP_MPEG_TS, true), plan.next())
        assertNull(plan.next())
    }

    @Test fun rememberedHttpFirstButDirectStillAvailable() {
        val plan = DahuaPlaybackPlan(true, DahuaPlaybackMethod.HTTP_MPEG_TS)
        assertEquals(DahuaPlaybackAttempt(DahuaPlaybackMethod.HTTP_MPEG_TS, true), plan.next())
        assertEquals(DahuaPlaybackAttempt(DahuaPlaybackMethod.DIRECT_RTSP, true), plan.next())
        assertEquals(DahuaPlaybackAttempt(DahuaPlaybackMethod.HTTP_MPEG_TS, false), plan.next())
        assertEquals(DahuaPlaybackAttempt(DahuaPlaybackMethod.DIRECT_RTSP, false), plan.next())
        assertNull(plan.next())
    }

    @Test fun explicitDenialTerminatesAllFallbacks() {
        val plan = DahuaPlaybackPlan(false, null)
        assertNotNull(plan.next())
        assertNull(plan.next(authorizationDenied = DahuaPlaybackPlan.authorizationDenied("RTSP 403 Forbidden")))
        assertNull(plan.next())
    }

    @Test fun terminalRtspMethodStatusesAreAuthorizationFailures() {
        assertTrue(DahuaPlaybackPlan.authorizationDenied("DESCRIBE 401"))
        assertTrue(DahuaPlaybackPlan.authorizationDenied("SETUP 403"))
        assertTrue(DahuaPlaybackPlan.authorizationDenied("Response code: 401"))
        assertFalse(DahuaPlaybackPlan.authorizationDenied("channel 401 / timeout"))
        assertFalse(DahuaPlaybackPlan.authorizationDenied("DESCRIBE 404"))
    }

    @Test fun routeTrialAllowsAllFirstFrameTimeouts() {
        assertTrue(DahuaPlaybackPlan.ROUTE_TRIAL_TIMEOUT_MS >
            DahuaPlaybackPlan.MAX_ATTEMPTS * DahuaPlaybackPlan.FIRST_FRAME_TIMEOUT_MS)
        assertEquals(DahuaPlaybackPlan.MAX_ATTEMPTS, DahuaPlaybackPlan(true, null).attempts.size)
    }
}
