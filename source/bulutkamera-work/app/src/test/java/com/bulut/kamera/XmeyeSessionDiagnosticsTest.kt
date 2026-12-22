package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class XmeyeSessionDiagnosticsTest {
    @Test fun countersNeverShowNegativeOrWrappedTraffic() {
        assertEquals(512L, XmeyeSessionDiagnostics.counterDelta(100L, 612L))
        assertEquals(0L, XmeyeSessionDiagnostics.counterDelta(50L, 50L))
        assertNull(XmeyeSessionDiagnostics.counterDelta(-1L, 512L))
        assertNull(XmeyeSessionDiagnostics.counterDelta(512L, -1L))
        assertNull(XmeyeSessionDiagnostics.counterDelta(512L, 100L))
    }

    @Test fun formattingDistinguishesUnavailableAndZero() {
        assertEquals("ölçülemedi", XmeyeSessionDiagnostics.formatBytes(null))
        assertEquals("ölçülemedi", XmeyeSessionDiagnostics.formatBytes(-1L))
        assertEquals("0 B", XmeyeSessionDiagnostics.formatBytes(0L))
        assertEquals("1.0 KiB", XmeyeSessionDiagnostics.formatBytes(1024L))
        assertEquals("2.0 MiB", XmeyeSessionDiagnostics.formatBytes(2L * 1024 * 1024))
    }
}
