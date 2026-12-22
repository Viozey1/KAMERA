package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class XmeyeSharePolicyTest {
    @Test fun knownSharesCannotFallbackToOtherNativeDecoders() {
        assertEquals(listOf("DecGeneralDevInfo"), XmeyeSharePolicy.decoderNames(true))
        assertTrue(XmeyeSharePolicy.decoderNames(false).contains("DecQRCodeDevInfo"))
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
