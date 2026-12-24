package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class DahuaRouteTest {
    @Test fun allKnownRoutesRoundTripWithoutSecrets() {
        for (transport in DahuaRoute.Transport.values()) {
            val routes = listOf(
                DahuaRoute(DahuaRoute.Engine.UNIFIED, "dmss", transport, 0, 9),
                DahuaRoute(DahuaRoute.Engine.UNIFIED, "easy4ip", transport, 1, 7, 8554)
            )
            for (route in routes) {
                val encoded = route.encode()
                assertEquals(route, DahuaRoute.decode(encoded))
                for (secret in listOf("password", "token", "salt", "serial", "address"))
                    assertFalse(encoded.contains(secret, ignoreCase = true))
                assertTrue(encoded.contains("localRtspBase"))
            }
        }
    }

    @Test fun invalidAndObsoleteRoutesFailClosed() {
        val valid = DahuaRoute(DahuaRoute.Engine.UNIFIED, "easy4ip", DahuaRoute.Transport.TCP, 1, 7).encode()
        for (raw in listOf(null, "", "{}", valid.replace("\"version\":1", "\"version\":2"),
            valid.replace("\"easy4ip\"", "\"other\""), valid.replace("\"streams\":7", "\"streams\":10"),
            valid.replace("\"TCP\"", "\"UNKNOWN\""), valid.replace("18080", "80"),
            valid.replace("\"remoteRtspPort\":554", "\"remoteRtspPort\":65536")))
            assertNull(raw, DahuaRoute.decode(raw))
    }

    @Test fun legacyEngineNamesMigrateToUnified() {
        val base = DahuaRoute(DahuaRoute.Engine.UNIFIED, "dmss", DahuaRoute.Transport.UDP, 1, 9).encode()
        for (legacy in listOf("PRIMARY", "SECONDARY", "THIRD")) {
            val migrated = DahuaRoute.decode(base.replace("UNIFIED", legacy))
            assertNotNull(legacy, migrated)
            assertEquals(DahuaRoute.Engine.UNIFIED, migrated!!.engine)
            assertTrue(migrated.encode().contains("\"engine\":\"UNIFIED\""))
        }
    }

    @Test fun denialNeverTriggersRediscovery() {
        assertTrue(DahuaRoute.mayRediscover("timeout", false))
        assertFalse(DahuaRoute.mayRediscover("timeout", true))
        for (detail in listOf("HTTP/1.1 403", "RTSP/1.0 401", "RTSP 403", "AUTHORIZATION_DENIED"))
            assertFalse(detail, DahuaRoute.mayRediscover(detail, false))
    }

    @Test fun unverifiedMediaRouteDoesNotRepeatFailedTransport() {
        val direct = DahuaRoute.Transport.DIRECT
        val udp = DahuaRoute.Transport.UDP
        val tcp = DahuaRoute.Transport.TCP
        assertEquals(udp, DahuaRoute.nextMediaTransport(direct, false, false))
        assertEquals(tcp, DahuaRoute.nextMediaTransport(udp, false, false))
        assertEquals(udp, DahuaRoute.nextMediaTransport(tcp, false, false))
        assertEquals(tcp, DahuaRoute.nextMediaTransport(direct, true, false))
        assertNull(DahuaRoute.nextMediaTransport(direct, true, true))
        assertNull(DahuaRoute.nextMediaTransport(udp, false, true))
    }

    @Test fun observedTransportUsesPathOrPreference() {
        val t = DahuaRoute.Transport.values().associateBy { it.name }
        assertEquals(t["DIRECT"], DahuaRoute.observedTransport("Connected via direct path!", t.getValue("AUTO")))
        assertEquals(t["UDP"], DahuaRoute.observedTransport("Using relay path", t.getValue("AUTO")))
        assertEquals(t["TCP"], DahuaRoute.observedTransport("", t.getValue("TCP")))
        assertEquals(t["UDP"], DahuaRoute.observedTransport("TCP relay unavailable", t.getValue("TCP")))
    }
}
