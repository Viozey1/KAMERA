
package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class DahuaEnginePolicyTest {
    @Test fun rejectsAuthorizationEvenWithTimeout() {
        listOf("HTTP/1.1 403 Forbidden", "code=403", "HTTP 401", "device authentication failed",
            "AUTHORIZATION_DENIED", "yetkilendirme reddedildi").forEach {
            assertTrue(DahuaEnginePolicy.authorizationDenied(it))
            assertEquals(DahuaEnginePolicy.FailureKind.AUTHORIZATION_DENIED, DahuaEnginePolicy.classifyFailure("$it timeout", true))
        }
    }
    @Test fun channelDiscoveryTransportFailureIsEligible() {
        val error = IllegalStateException("Discovery failed", java.net.ConnectException("Failed to connect to /127.0.0.1:18080"))
        assertTrue(DahuaEnginePolicy.discoveryTransportFailure(error))
        assertFalse(DahuaEnginePolicy.discoveryTransportFailure(IllegalStateException("Dahua kanal listesi boş döndü")))
    }

    @Test fun discoveryAuthorizationHasPriorityOverTransportError() {
        val error = IllegalStateException("HTTP 403 Forbidden", java.net.ConnectException("connection refused"))
        assertFalse(DahuaEnginePolicy.discoveryTransportFailure(error))
        assertFalse(DahuaEnginePolicy.discoveryTransportFailure(DahuaChannelDiscovery.AuthorizationDenied()))
    }

    @Test fun classifiesTransportFailuresWithoutSelectingAnotherEngine() {
        assertEquals(DahuaEnginePolicy.FailureKind.CONNECTIVITY_OR_PROTOCOL,
            DahuaEnginePolicy.classifyFailure("P2P_LEGACY_PROTOCOL_UNSUPPORTED"))
        assertEquals(DahuaEnginePolicy.FailureKind.CONNECTIVITY_OR_PROTOCOL,
            DahuaEnginePolicy.classifyFailure("P2P response timeout"))
        assertEquals(DahuaEnginePolicy.FailureKind.CONNECTIVITY_OR_PROTOCOL,
            DahuaEnginePolicy.classifyFailure("", true))
        assertEquals(DahuaEnginePolicy.FailureKind.UNKNOWN,
            DahuaEnginePolicy.classifyFailure("gerekli portlar eksik"))
        assertEquals(DahuaEnginePolicy.FailureKind.UNKNOWN,
            DahuaEnginePolicy.classifyFailure("unknown error"))
    }
    @Test fun neutralAuthorizationLogDoesNotBlockTransportFallback() {
        val details = "P2P yetkilendirme parametreleri hazır; connection timed out"
        assertFalse(DahuaEnginePolicy.authorizationDenied(details))
        assertEquals(DahuaEnginePolicy.FailureKind.CONNECTIVITY_OR_PROTOCOL, DahuaEnginePolicy.classifyFailure(details))
        assertEquals(DahuaEnginePolicy.FailureKind.CONNECTIVITY_OR_PROTOCOL,
            DahuaEnginePolicy.classifyFailure(details))
    }

    @Test fun explicitStatusFormatsCannotBeMaskedByTimeout() {
        listOf("relay-channel rejected (code 403: Forbidden)", "HTTP/1.1 403",
            "DHP2P/1.0 401", "p2p-channel: terminal 403", "status: 401",
            "403: Forbidden", "yetkilendirme reddedildi", "AUTHORIZATION_DENIED").forEach {
            assertTrue(it, DahuaEnginePolicy.authorizationDenied(it))
            assertEquals(DahuaEnginePolicy.FailureKind.AUTHORIZATION_DENIED,
                DahuaEnginePolicy.classifyFailure("$it timeout", true))
        }
    }

    @Test fun missingMiddlePortDoesNotBecomeReady() {
        assertEquals(3, DahuaEnginePolicy.contiguousRtspPortCount(
            "Ayakta portlar: 1554, 1555, 1556, 1558, 18080 | Düşen portlar: 1557", 1554))
        assertEquals(0, DahuaEnginePolicy.contiguousRtspPortCount(
            "Ayakta portlar: 1555, 18080 | Düşen portlar: 1554", 1554))
        assertEquals(4, DahuaEnginePolicy.contiguousRtspPortCount(
            "Ayakta portlar: 1554, 1555, 1556, 1557, 18080 | Düşen portlar: yok", 1554))
    }

    @Test fun arbitraryNumericFieldsAreNotStatusCodes() {
        assertFalse(DahuaEnginePolicy.authorizationDenied("serial=403123 port=403 counters=401"))
        assertEquals(DahuaEnginePolicy.FailureKind.UNKNOWN,
            DahuaEnginePolicy.classifyFailure("yetkilendirme bilgisi alındı; port=403"))
    }

}
