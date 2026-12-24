package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class DahuaPlaybackPlanTest {
    @Test fun directReferenceBothQualitiesThenHttpForEveryCachedMethod() {
        for (sub in listOf(false, true)) {
            for (remembered in listOf(null, DahuaPlaybackMethod.DIRECT_RTSP, DahuaPlaybackMethod.HTTP_MPEG_TS)) {
                val plan = DahuaPlaybackPlan(sub, remembered)
                assertEquals(remembered, plan.rememberedMethod)
                assertEquals(DahuaPlaybackAttempt(DahuaPlaybackMethod.DIRECT_RTSP, sub), plan.next())
                assertEquals(DahuaPlaybackAttempt(DahuaPlaybackMethod.DIRECT_RTSP, !sub), plan.next())
                assertEquals(DahuaPlaybackAttempt(DahuaPlaybackMethod.HTTP_MPEG_TS, sub), plan.next())
                assertEquals(DahuaPlaybackAttempt(DahuaPlaybackMethod.HTTP_MPEG_TS, !sub), plan.next())
                assertNull(plan.next())
            }
        }
    }

    @Test fun protocolStatusKeepsOnlySafeDiagnostic() {
        assertEquals("HTTP 502", DahuaPlaybackPlan.protocolStatus("RTSP DESCRIBE failed", 502))
        assertEquals("HTTP 504", DahuaPlaybackPlan.protocolStatus("", 504))
        assertEquals("DESCRIBE 404", DahuaPlaybackPlan.protocolStatus("DESCRIBE 404 rtsp://user:password@host", null))
        assertNull(DahuaPlaybackPlan.protocolStatus("rtsp://user:password@host", null))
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
