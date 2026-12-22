package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class XmeyeArchiveDateTest {
    @Test fun dateValidationUsesDeviceCalendarNotPhoneTimezone() {
        assertArrayEquals(intArrayOf(2024, 2, 29), XmeyeArchiveDate.parseDay("2024-02-29"))
        assertNull(XmeyeArchiveDate.parseDay("2025-02-29"))
        assertNull(XmeyeArchiveDate.parseDay("2026-12-32"))
        assertNull(XmeyeArchiveDate.parseDay("2026-2-01"))
        assertNull(XmeyeArchiveDate.parseDay("1999-01-01"))
        assertEquals("2026-12-23 00:00:00", XmeyeArchiveDate.stamp(2026, 12, 23, 0, 0, 0))
        assertNull(XmeyeArchiveDate.stamp(2026, 12, 23, 24, 0, 0))
    }

    @Test fun nativeRecordPayloadBoundsAreChecked() {
        assertTrue(XmeyeArchiveDate.validPayload(2, 200, 400))
        assertFalse(XmeyeArchiveDate.validPayload(2, 200, 399))
        assertFalse(XmeyeArchiveDate.validPayload(129, 200, 25800))
        assertFalse(XmeyeArchiveDate.validPayload(1, 0, 1))
        assertFalse(XmeyeArchiveDate.validPayload(1, 200, 131073))
    }
}
