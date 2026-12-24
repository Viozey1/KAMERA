package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class DahuaThirdRouteTest {
    @Test fun unifiedRouteRoundTripAndWirePreference() {
        for (transport in DahuaRoute.Transport.values()) {
            val route = DahuaRoute(DahuaRoute.Engine.UNIFIED, "dmss", transport, 1, 9, 8554)
            assertEquals(route, DahuaRoute.decode(route.encode()))
            assertEquals(if (transport == DahuaRoute.Transport.AUTO) "" else transport.name.lowercase(), route.preferredWire())
        }
    }
    @Test fun unifiedEngineCannotExceedNativeRealmCapacity() {
        assertTrue(runCatching {
            DahuaRoute(DahuaRoute.Engine.UNIFIED, "dmss", DahuaRoute.Transport.UDP, 1, 10)
        }.isFailure)
    }
    @Test fun authorizationDenialIsNeverClassifiedAsTransportFailure() {
        for (error in listOf("HTTP 403 timeout", "RTSP/1.0 401 timeout", "AUTHORIZATION_DENIED timeout"))
            assertEquals(DahuaEnginePolicy.FailureKind.AUTHORIZATION_DENIED, DahuaEnginePolicy.classifyFailure(error, true))
        assertEquals(DahuaEnginePolicy.FailureKind.CONNECTIVITY_OR_PROTOCOL,
            DahuaEnginePolicy.classifyFailure("PTCP video timeout", true))
    }
}
