package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class XmeyeMultiPolicyTest {
    @Test fun distinctDevicesOnly() {
        assertFalse(XmeyeMultiPolicy.valid(listOf("abc")))
        assertFalse(XmeyeMultiPolicy.valid(listOf("abc", " ABC ")))
        assertFalse(XmeyeMultiPolicy.valid(listOf("abc", "")))
        assertTrue(XmeyeMultiPolicy.valid(listOf("abc", "def")))
        assertTrue(XmeyeMultiPolicy.valid(listOf("a", "b", "c", "d")))
        assertFalse(XmeyeMultiPolicy.valid(listOf("a", "b", "c", "d", "e")))
    }

    @Test fun onePreviewChannelPerDevice() {
        assertEquals(listOf(2), XmeyeGridPlan.previewChannel(4, 2).channels)
        assertEquals(listOf(3), XmeyeGridPlan.previewChannel(4, 9).channels)
        assertEquals(listOf(0), XmeyeGridPlan.previewChannel(null, -1).channels)
    }
}
