package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class XmeyeSharePolicyTest {
    @Test fun knownSharesCannotFallbackToOtherNativeDecoders() {
        assertEquals(listOf("DecGeneralDevInfo"), XmeyeSharePolicy.decoderNames(true))
        assertTrue(XmeyeSharePolicy.decoderNames(false).contains("DecQRCodeDevInfo"))
    }

    @Test fun explicitValidityFlagsAndAmbiguity() {
        assertTrue(XmeyeSharePolicy.explicitlyExpired(true, null))
        assertTrue(XmeyeSharePolicy.explicitlyExpired(null, "false"))
        assertFalse(XmeyeSharePolicy.explicitlyExpired(null, null))
        assertFalse(XmeyeSharePolicy.explicitlyExpired(1, 0))
        assertEquals("a", XmeyeSharePolicy.uniqueRecord(listOf("a", "a")))
        assertNull(XmeyeSharePolicy.uniqueRecord(listOf("a", "b")))
        assertTrue(XmeyeSharePolicy.bounded("abc", 3))
        assertFalse(XmeyeSharePolicy.bounded("şş", 3))
        assertTrue(XmeyeSharePolicy.explicitlyRejected("false", null))
    }

    @Test fun explicitRejectionIsNotAValidShare() {
        assertTrue(XmeyeSharePolicy.explicitlyRejected(false, null))
        assertTrue(XmeyeSharePolicy.explicitlyRejected(null, -1))
        assertTrue(XmeyeSharePolicy.explicitlyRejected(null, "-42"))
        assertFalse(XmeyeSharePolicy.explicitlyRejected(true, 0))
        assertFalse(XmeyeSharePolicy.explicitlyRejected(null, null))
        assertFalse(XmeyeSharePolicy.explicitlyRejected(null, 100))
    }
}
