package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class XmeyeGridPlanTest {
    @Test fun exactLayoutCapacities() {
        val sizes = mapOf(1 to 1, 2 to 4, 4 to 4, 5 to 8, 7 to 8, 8 to 8, 9 to 16, 16 to 16, 17 to 32, 32 to 32)
        for ((count, capacity) in sizes) {
            val plan = XmeyeGridPlan.forDevice(count, 0)
            assertEquals(capacity, plan.capacity)
            assertEquals((0 until count).toList(), plan.channels)
        }
    }

    @Test fun unknownChannelCountPreservesExistingChannelAndDoesNotInventOthers() {
        assertEquals(listOf(3), XmeyeGridPlan.forDevice(null, 3).channels)
        assertEquals(listOf(0), XmeyeGridPlan.forDevice(0, -1).channels)
        assertEquals(32, XmeyeGridPlan.forDevice(64, 0).channels.size)
    }

    @Test fun callbacksAreRoutedBySequenceOrUniqueNativeHandle() {
        val first = XmeyeMediaRoute.Target(11, 41)
        val second = XmeyeMediaRoute.Target(12, 42)
        val targets = listOf(first, second)
        assertEquals(second, XmeyeMediaRoute.resolve(targets, 12, 41, false))
        assertEquals(first, XmeyeMediaRoute.resolve(targets, 0, 41, false))
        assertNull(XmeyeMediaRoute.resolve(targets, 99, 41, false))
        assertNull(XmeyeMediaRoute.resolve(targets, null, null, false))
        assertNull(XmeyeMediaRoute.resolve(targets, null, 99, true))
        assertNull(XmeyeMediaRoute.resolve(listOf(first), null, 99, true))
        assertEquals(first, XmeyeMediaRoute.resolve(listOf(first), null, null, true))
        assertNull(XmeyeMediaRoute.resolve(listOf(first), null, null, false))
    }
}
