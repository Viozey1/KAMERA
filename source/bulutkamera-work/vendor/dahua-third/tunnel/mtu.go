package tunnel

// 28 bytes IPv4+UDP overhead and 36 bytes PTCP framing. The interface MTU
// cannot guarantee the remote path MTU; never increase the conservative cap.
func safePayloadSize(mtu int) int {
    if mtu <= 0 { return maxPayloadSize }
    payload := mtu - 64
    if payload > maxPayloadSize { return maxPayloadSize }
    if payload < 128 { return 128 }
    return payload
}
