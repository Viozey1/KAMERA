
package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class DahuaEnginePolicyTest {
    @Test fun rejectsAuthorizationEvenWithTimeout() {
        listOf("HTTP/1.1 403 Forbidden", "code=403", "HTTP 401", "device authentication failed",
            "AUTHORIZATION_DENIED", "yetkilendirme reddedildi").forEach {
            assertTrue(DahuaEnginePolicy.authorizationDenied(it))
            assertFalse(DahuaEnginePolicy.mayTrySecond("$it timeout", true))
        }
    }
    @Test fun allowsOnlyConnectivityOrProtocolFailure() {
        assertTrue(DahuaEnginePolicy.mayTrySecond("P2P_LEGACY_PROTOCOL_UNSUPPORTED"))
        assertTrue(DahuaEnginePolicy.mayTrySecond("P2P response timeout"))
        assertTrue(DahuaEnginePolicy.mayTrySecond("", true))
        assertFalse(DahuaEnginePolicy.mayTrySecond("gerekli portlar eksik"))
        assertFalse(DahuaEnginePolicy.mayTrySecond("unknown error"))
    }
}
