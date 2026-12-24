package com.bulut.kamera

/**
 * A saved camera connection profile.
 *
 * Passwords are deliberately excluded from this model and are stored separately
 * by CameraRepository using an Android Keystore-backed AES-GCM key.
 */
data class CameraProfile(
    val id: String,
    val name: String,
    val brand: String = "Genel RTSP",
    val host: String,
    val rtspPort: Int = 554,
    val username: String = "admin",
    val rtspPath: String = "",
    val channel: Int = 1,
    val useSubStream: Boolean = true,
    val isFavorite: Boolean = false,
    val isP2p: Boolean = false,
    val serialNumber: String = "",
    val relay: Boolean = false,
    val p2pType: Int = 1,
    val p2pMode: Int = 0,
    val p2pApp: String = "",
    val channelsJson: String = "",
    val httpPort: Int = 80,
    val deviceUserId: String = "",
    val deviceType: Int = 0,
    val routeVerifiedAt: Long = 0,
    val routeFailCount: Int = 0,
    val directTransport: String = "",
    val directPath: String = "",
    val channelsFetchedAt: Long = 0,
    val directRouteChannel: Int = 0,
    val directRouteSubStream: Boolean = true
) {
    init {
        require(id.isNotBlank()) { "Kamera kimliği boş olamaz" }
        require(name.isNotBlank()) { "Kamera adı boş olamaz" }
        require(host.isNotBlank()) { "Kamera adresi boş olamaz" }
        require(rtspPort in 1..65535) { "RTSP portu geçersiz" }
        require(channel >= 1) { "Kanal numarası en az 1 olmalı" }
    }
}
