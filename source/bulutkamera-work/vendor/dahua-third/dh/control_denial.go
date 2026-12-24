package dh

import (
    "net"
    "time"
)

// The control and media sockets are separate. At handoff check already
// received control traffic, preserving unrelated datagrams for the reader.
func pendingControlDenial(c *UDPClient,peer *net.UDPAddr) bool {
    if c==nil || peer==nil {return false}
    for { packet,ok:=c.takePending(peer);if !ok {break};if authorizationDenied(packet){return true} }
    deadline:=time.Now().Add(25*time.Millisecond)
    for time.Now().Before(deadline) {
        packet,from,err:=c.RecvFrom(time.Until(deadline))
        if err!=nil {break}
        if sameUDPAddr(from,peer) && authorizationDenied(packet) {return true}
        // Non-control data belongs to the eventual selected peer, not here.
        if !sameUDPAddr(from,peer) || sameUDPAddr(c.raddr,peer) {c.queuePending(from,packet)}
    }
    return false
}
