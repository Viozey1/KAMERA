package com.bulut.kamera

/** Constants checked against the DEX in the successful 1744 APK, not guessed. */
internal enum class XmeyePtzCommand(val command: Int, val label: String) {
    UP(0, "Yukarı"), DOWN(1, "Aşağı"), LEFT(2, "Sol"), RIGHT(3, "Sağ"),
    ZOOM_IN(9, "Optik yakınlaştır"), ZOOM_OUT(8, "Optik uzaklaştır");

    fun permitted(horizontal: Boolean, vertical: Boolean, optical: Boolean): Boolean = when (this) {
        LEFT, RIGHT -> horizontal
        UP, DOWN -> vertical
        ZOOM_IN, ZOOM_OUT -> optical
    }
}

internal data class XmeyePtzTarget(val channel: Int, val reportedDirections: XmeyeDeviceCapabilities.Directions)
