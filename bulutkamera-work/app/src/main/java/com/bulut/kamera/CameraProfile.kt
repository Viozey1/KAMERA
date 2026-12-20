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
    val host: String,
    val rtspPort: Int = 554,
    val username: String = "admin",
    val rtspPath: String = "",
    val channel: Int = 1,
    val useSubStream: Boolean = true,
    val isFavorite: Boolean = false
) {
    init {
        require(id.isNotBlank()) { "Kamera kimliği boş olamaz" }
        require(name.isNotBlank()) { "Kamera adı boş olamaz" }
        require(host.isNotBlank()) { "Kamera adresi boş olamaz" }
        require(rtspPort in 1..65535) { "RTSP portu geçersiz" }
        require(channel >= 1) { "Kanal numarası en az 1 olmalı" }
    }
}
