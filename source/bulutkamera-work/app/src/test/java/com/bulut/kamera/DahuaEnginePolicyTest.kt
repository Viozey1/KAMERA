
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
    @Test fun channelDiscoveryTransportFailureIsEligible() {
        val error = IllegalStateException("Discovery failed", java.net.ConnectException("Failed to connect to /127.0.0.1:18080"))
        assertTrue(DahuaEnginePolicy.discoveryTransportFailure(error))
        assertTrue(DahuaEnginePolicy.mayTrySecond("P2P_DISCOVERY_TRANSPORT_FAILURE"))
        assertFalse(DahuaEnginePolicy.discoveryTransportFailure(IllegalStateException("Dahua kanal listesi boş döndü")))
    }

    @Test fun discoveryAuthorizationHasPriorityOverTransportError() {
        val error = IllegalStateException("HTTP 403 Forbidden", java.net.ConnectException("connection refused"))
        assertFalse(DahuaEnginePolicy.discoveryTransportFailure(error))
        assertFalse(DahuaEnginePolicy.discoveryTransportFailure(DahuaChannelDiscovery.AuthorizationDenied()))
        assertFalse(DahuaEnginePolicy.mayTrySecond("P2P_DISCOVERY_TRANSPORT_FAILURE: code=403"))
    }

    @Test fun allowsOnlyConnectivityOrProtocolFailure() {
        assertTrue(DahuaEnginePolicy.mayTrySecond("P2P_LEGACY_PROTOCOL_UNSUPPORTED"))
        assertTrue(DahuaEnginePolicy.mayTrySecond("P2P response timeout"))
        assertTrue(DahuaEnginePolicy.mayTrySecond("", true))
        assertFalse(DahuaEnginePolicy.mayTrySecond("gerekli portlar eksik"))
        assertFalse(DahuaEnginePolicy.mayTrySecond("unknown error"))
    }
}
