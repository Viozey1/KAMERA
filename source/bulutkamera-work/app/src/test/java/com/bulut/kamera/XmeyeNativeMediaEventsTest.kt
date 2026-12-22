package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class XmeyeNativeMediaEventsTest {
    @Test fun documentedEventsAreDistinct() {
        assertEquals(5505, XmeyeNativeMediaEvents.RECORD_START)
        assertEquals(5506, XmeyeNativeMediaEvents.RECORD_STOP)
        assertEquals(5507, XmeyeNativeMediaEvents.SNAPSHOT)
    }

    @Test fun nativeCallbackRequiresCorrectSequenceOrExactPrivatePath() {
        val path = "/private/xm-one.mp4"
        assertTrue(XmeyeNativeMediaEvents.matches(12, 12, path, null))
        assertFalse(XmeyeNativeMediaEvents.matches(12, 13, path, path))
        assertTrue(XmeyeNativeMediaEvents.matches(12, 0, path, path))
        assertTrue(XmeyeNativeMediaEvents.matches(12, null, path, path))
        assertFalse(XmeyeNativeMediaEvents.matches(12, 0, path, "/private/xm-other.mp4"))
        assertFalse(XmeyeNativeMediaEvents.matches(12, null, path, null))
        assertFalse(XmeyeNativeMediaEvents.matches(0, 0, path, path))
    }
}
