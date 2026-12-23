package com.bulut.kamera

/** Layout only: discovery determines the actual number of channels. */
internal data class XmeyeGridPlan(
    val channels: List<Int>,
    val columns: Int,
    val rows: Int
) {
    val capacity: Int get() = columns * rows

    companion object {
        const val MAX_CHANNELS = 32

        /** One stream per distinct device in multi-device monitoring. */
        fun previewChannel(reportedCount: Int?, requested: Int): XmeyeGridPlan {
            val count = reportedCount?.takeIf { it in 1..64 }
            val channel = if (count != null) requested.coerceIn(0, count - 1) else requested.coerceIn(0, 63)
            return XmeyeGridPlan(listOf(channel), 1, 1)
        }

        fun forDevice(reportedCount: Int?, fallbackIndex: Int): XmeyeGridPlan {
            val count = reportedCount?.takeIf { it in 1..64 }
                ?: return XmeyeGridPlan(listOf(fallbackIndex.coerceAtLeast(0)), 1, 1)
            val channels = (0 until count.coerceAtMost(MAX_CHANNELS)).toList()
            return when (channels.size) {
                1 -> XmeyeGridPlan(channels, 1, 1)
                in 2..4 -> XmeyeGridPlan(channels, 2, 2)
                in 5..8 -> XmeyeGridPlan(channels, 4, 2)
                in 9..16 -> XmeyeGridPlan(channels, 4, 4)
                else -> XmeyeGridPlan(channels, 8, 4)
            }
        }
    }
}

/** An event must identify the exact request or its native player. */
internal object XmeyeMediaRoute {
    data class Target(val sequence: Int, val handle: Int)

    fun resolve(targets: List<Target>, sequence: Int?, sender: Int?, allowSingleFallback: Boolean): Target? {
        if (sequence != null && sequence != 0) {
            return targets.singleOrNull { it.sequence == sequence }
        }
        if (sender != null && sender >= 0) {
            return targets.singleOrNull { it.handle >= 0 && it.handle == sender }
        }
        return if (allowSingleFallback) targets.singleOrNull() else null
    }
}
