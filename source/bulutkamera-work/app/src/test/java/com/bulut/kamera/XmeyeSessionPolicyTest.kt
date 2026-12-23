package com.bulut.kamera

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.assertEquals
import org.junit.Test

class XmeyeSessionPolicyTest {
    @Test fun temporaryNetworkFailuresCanRetry() {
        listOf(-10005, -11307, -79004, -79020, -79027).forEach {
            assertTrue(XmeyeSessionPolicy.isTransientLoginFailure(it))
        }
    }

    @Test fun badCredentialsLockedAccountsAndUnknownErrorsNeverRetry() {
        listOf(-11301, -11302, -11303, -11304, -11318, -200003, -70126, -123456, 0).forEach {
            assertFalse(XmeyeSessionPolicy.isTransientLoginFailure(it))
        }
    }

    @Test fun rejectedLoginCannotBeTreatedAsSuccessful() {
        // Observed on a real recorder: arg1=-11307, arg3=0.
        assertFalse(XmeyeSessionPolicy.isLoginAccepted(-11307))
        assertFalse(XmeyeSessionPolicy.isLoginAccepted(-11301))
        assertTrue(XmeyeSessionPolicy.isLoginAccepted(0))
        assertTrue(XmeyeSessionPolicy.isLoginAccepted(1))
    }

    @Test fun onlineStateRequiresPositiveSdkCode() {
        assertTrue(XmeyeSessionPolicy.isDeviceOnline(1))
        assertTrue(XmeyeSessionPolicy.isDeviceOnline(2))
        assertFalse(XmeyeSessionPolicy.isDeviceOnline(0))
        assertFalse(XmeyeSessionPolicy.isDeviceOnline(-1))
    }

    @Test fun defaultRouteChangeRestartsOnlyRecoverableSessions() {
        val none = XmeyeSessionPolicy.NetworkAction.NONE
        val wait = XmeyeSessionPolicy.NetworkAction.WAIT
        val reconnect = XmeyeSessionPolicy.NetworkAction.RECONNECT
        assertEquals(none, XmeyeSessionPolicy.networkTransition("wifi", "wifi", true))
        assertEquals(none, XmeyeSessionPolicy.networkTransition(null, null, true))
        assertEquals(wait, XmeyeSessionPolicy.networkTransition("wifi", null, true))
        assertEquals(reconnect, XmeyeSessionPolicy.networkTransition(null, "mobile", true))
        assertEquals(reconnect, XmeyeSessionPolicy.networkTransition("wifi", "mobile", true))
        assertEquals(none, XmeyeSessionPolicy.networkTransition("wifi", "mobile", false))
        assertEquals(none, XmeyeSessionPolicy.networkTransition(null, "mobile", false))
    }

    @Test fun gridHandshakeBudgetPreservesSpacingAndRetryDelay() {
        assertEquals(null, XmeyeSessionPolicy.gridOpenDelay(3, 0L, 1000L, 2000L))
        assertEquals(null, XmeyeSessionPolicy.gridOpenDelay(0, null, 1000L, 2000L))
        assertEquals(0L, XmeyeSessionPolicy.gridOpenDelay(0, 0L, 0L, 10L))
        assertEquals(250L, XmeyeSessionPolicy.gridOpenDelay(2, 0L, 1000L, 1100L))
        assertEquals(1900L, XmeyeSessionPolicy.gridOpenDelay(0, 3000L, 1000L, 1100L))
        assertEquals(0L, XmeyeSessionPolicy.gridOpenDelay(2, 0L, 1000L, 1400L))
    }

    @Test fun reducedLoadSerializesHandshakeWithoutReducingChannelCapacity() {
        assertEquals(null, XmeyeSessionPolicy.gridOpenDelay(1, 0L, 1000L, 2000L, true))
        assertEquals(900L, XmeyeSessionPolicy.gridOpenDelay(0, 0L, 1000L, 1100L, true))
        assertEquals(0L, XmeyeSessionPolicy.gridOpenDelay(0, 0L, 1000L, 2000L, true))
    }

    @Test fun sdkLinkageErrorsDoNotTriggerNetworkRetries() {
        assertTrue(XmeyeSessionPolicy.isSdkLinkageFailure(UnsatisfiedLinkError()))
        assertTrue(XmeyeSessionPolicy.isSdkLinkageFailure(NoClassDefFoundError()))
        assertTrue(XmeyeSessionPolicy.isSdkLinkageFailure(IllegalStateException(ClassNotFoundException())))
        assertFalse(XmeyeSessionPolicy.isSdkLinkageFailure(java.io.IOException()))
        assertFalse(XmeyeSessionPolicy.isSdkLinkageFailure(IllegalStateException()))
    }

    @Test fun vendorMediaEventsAreDistinct() {
        assertEquals(5513, XmeyeSessionPolicy.NET_DISCONNECT)
        assertEquals(5517, XmeyeSessionPolicy.BUFFER_END)
        assertEquals(5518, XmeyeSessionPolicy.PLAY_ERROR)
    }
}
