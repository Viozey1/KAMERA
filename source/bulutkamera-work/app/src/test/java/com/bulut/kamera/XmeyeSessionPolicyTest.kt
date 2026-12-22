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

    @Test fun vendorMediaEventsAreDistinct() {
        assertEquals(5513, XmeyeSessionPolicy.NET_DISCONNECT)
        assertEquals(5517, XmeyeSessionPolicy.BUFFER_END)
        assertEquals(5518, XmeyeSessionPolicy.PLAY_ERROR)
    }
}
