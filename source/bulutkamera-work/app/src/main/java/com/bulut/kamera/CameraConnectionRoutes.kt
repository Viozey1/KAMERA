package com.bulut.kamera

internal fun CameraProfile.supportsRouteMemory(): Boolean = !brand.contains("XMEye", true) &&
    (!isP2p || brand.contains("Dahua", true) || brand.contains("Imou", true))

internal fun CameraProfile.savedRoute(): SavedRoute = SavedRoute(
    if (isP2p) "p2p" else "direct", p2pType, p2pMode, p2pApp,
    directPath, rtspPort, directTransport, routeVerifiedAt, routeFailCount
)

internal fun CameraProfile.clearRouteMemory(): CameraProfile = copy(
    p2pType = 1, p2pMode = if (relay) 1 else 0, p2pApp = "",
    directPath = "", directTransport = "", directRouteChannel = 0,
    routeVerifiedAt = 0, routeFailCount = 0
)

internal fun CameraProfile.sameConnection(other: CameraProfile): Boolean =
    id == other.id && isP2p == other.isP2p && serialNumber == other.serialNumber &&
        host == other.host && rtspPort == other.rtspPort && httpPort == other.httpPort &&
        username == other.username && brand == other.brand && rtspPath == other.rtspPath &&
        channel == other.channel && relay == other.relay

/** Per-open state; never serialized. Callbacks from a previous card cannot update this session. */
internal class RoutePlaybackSession(val profile: CameraProfile?, val password: String) {
    var firstFrame = false
    var routeFailureRecorded = false
    var authorizationDenied = false
    var p2pCandidate: SavedRoute? = null
    var fastP2p = false
    var directFast = false
}
