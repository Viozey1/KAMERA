package com.bulut.kamera

import org.junit.Assert.assertEquals
import org.junit.Test

class XmeyeDeviceCapabilitiesTest {
    @Test fun onlyDocumentedRouteCodesAreRecognized() {
        val r = XmeyeDeviceCapabilities
        assertEquals(XmeyeDeviceCapabilities.Route.P2P, r.route(0))
        assertEquals(XmeyeDeviceCapabilities.Route.RELAY, r.route(1))
        assertEquals(XmeyeDeviceCapabilities.Route.DIRECT_IP, r.route(2))
        assertEquals(XmeyeDeviceCapabilities.Route.UNKNOWN, r.route(-1))
        assertEquals(XmeyeDeviceCapabilities.Route.UNKNOWN, r.route(3))
    }

    @Test fun ptzDirectionsRespectExplicitAxisLimits() {
        val r = XmeyeDeviceCapabilities
        assertEquals(XmeyeDeviceCapabilities.Directions(true, true), r.directionFlags(listOf(true, null, null)))
        assertEquals(XmeyeDeviceCapabilities.Directions(true, false), r.directionFlags(listOf(true, true, false)))
        assertEquals(XmeyeDeviceCapabilities.Directions(false, true), r.directionFlags(listOf(true, false, true)))
        assertEquals(XmeyeDeviceCapabilities.Directions(), r.directionFlags(listOf(false, null, null)))
        assertEquals(XmeyeDeviceCapabilities.Directions(), r.directionFlags(listOf("true", null, null)))
    }

    @Test fun capabilityRequiresExplicitBooleanAndAbsenceIsNotUnsupported() {
        val r = XmeyeDeviceCapabilities
        assertEquals(XmeyeDeviceCapabilities.Ptz.REPORTED, r.ptzFlags(listOf(true, null, false)))
        assertEquals(XmeyeDeviceCapabilities.Ptz.REPORTED, r.ptzFlags(listOf(false, true, null)))
        assertEquals(XmeyeDeviceCapabilities.Ptz.NOT_REPORTED, r.ptzFlags(listOf(false, false, false)))
        assertEquals(XmeyeDeviceCapabilities.Ptz.UNKNOWN, r.ptzFlags(listOf(false, null, false)))
        assertEquals(XmeyeDeviceCapabilities.Ptz.UNKNOWN, r.ptzFlags(listOf("true", 1, null)))
        assertEquals(XmeyeDeviceCapabilities.Ptz.UNKNOWN, r.ptzFlags(emptyList()))
    }
}
