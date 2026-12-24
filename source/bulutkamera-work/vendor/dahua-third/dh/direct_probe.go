package dh

import (
    "fmt"
    "net"
    "time"
)

// A single prepared transaction survives relay control traffic. It does not
// grant access: the regular STUN confirmation, PTCP SYNC and device sign
// challenge still have to finish before a direct media route is accepted.
type directPunchPlan struct {
    cookie, transID, invertedCID []byte
    public, local *net.UDPAddr
    ports []int
}

func newDirectPunchPlan(cid []byte, publicAddr, localAddr string) (*directPunchPlan, error) {
    public, err := net.ResolveUDPAddr("udp4", publicAddr)
    if err != nil || public == nil || public.IP.To4() == nil || public.Port < 1 { return nil, ErrInvalidResponse }
    var local *net.UDPAddr
    if localAddr != "" {
        local, _ = net.ResolveUDPAddr("udp4", localAddr)
        if local != nil && (local.IP.To4() == nil || local.Port < 1) { local = nil }
    }
    inverted := make([]byte,len(cid))
    for i,b := range cid { inverted[i] = ^b }
    return &directPunchPlan{cookie:RandomBytes(4), transID:RandomBytes(12), invertedCID:inverted, public:public, local:local, ports:devicePortCandidates(public.Port)},nil
}

func (p *directPunchPlan) send(c *UDPClient, opts HandshakeOptions) {
    for _, port := range p.ports {
        target := &net.UDPAddr{IP:p.public.IP,Port:port}
        probe, err := buildPunchProbe(p.cookie,p.transID,p.invertedCID,target.String())
        if err == nil { if err = c.SendTo(probe,target); err != nil { opts.trace("NAT candidate send failed: %s",err) } }
    }
    if p.local != nil && !sameUDPAddr(p.local,p.public) {
        probe, err := buildPunchProbe(p.cookie,p.transID,p.invertedCID,p.local.String())
        if err == nil { _ = c.SendTo(probe,p.local) }
    }
}

// Recv/ReadRaw may have queued an early STUN reply while the agent was
// selected. Recover only datagrams from the advertised peer candidates.
// No other peer's pending datagram is consumed here.
func (c *UDPClient) readPreparedPunch(timeout time.Duration, p *directPunchPlan) ([]byte,*net.UDPAddr,error) {
    // Before consuming a success reply, detect all already buffered explicit
    // denials from the selected direct candidates.
    c.pendingMu.Lock()
    for address, queue := range c.pending {
        from, err := net.ResolveUDPAddr("udp",address)
        if err != nil || !isExpectedPunchPeer(from,p.public,p.ports,p.local) { continue }
        for _, packet := range queue {
            if authorizationDenied(packet) { c.pendingMu.Unlock(); return nil,nil,ErrAuthenticationFailed }
        }
    }
    for address, queue := range c.pending {
        from, err := net.ResolveUDPAddr("udp",address)
        if err != nil || !isExpectedPunchPeer(from,p.public,p.ports,p.local) || len(queue)==0 { continue }
        packet := queue[0]
        if len(queue)==1 { delete(c.pending,address) } else { c.pending[address]=queue[1:] }
        c.pendingCount--
        c.pendingMu.Unlock()
        return packet,from,nil
    }
    c.pendingMu.Unlock()
    if timeout<=0 { return nil,nil,fmt.Errorf("direct candidate window: %w",ErrTimeout) }
    return c.RecvFrom(timeout)
}

func (c *UDPClient) pendingDirectDenial(p *directPunchPlan) bool {
    c.pendingMu.Lock()
    defer c.pendingMu.Unlock()
    for address,queue := range c.pending {
        from,err := net.ResolveUDPAddr("udp",address)
        if err!=nil || !isExpectedPunchPeer(from,p.public,p.ports,p.local) { continue }
        for _,packet := range queue { if authorizationDenied(packet) { return true } }
    }
    return false
}

func punchConfirmation(cookie,transaction,invertedID []byte) []byte {
    b:=[]byte{0xfe,0xfe,0xff,0xf3}
    b=append(b,cookie...);b=append(b,transaction...)
    b=append(b,0x7f,0xd6,0xff,0xf7);return append(b,invertedID...)
}
func crossPunchReply(packet,invertedID []byte) []byte {
    if len(packet)<20 || string(packet[:4])!=punchProbeMagic {return nil}
    b:=[]byte{0xfe,0xfe,0xff,0xe7}
    b=append(b,packet[4:20]...);b=append(b,0x7f,0xd6,0xff,0xf7)
    b=append(b,invertedID...)
    if len(packet)>=40 {b=append(b,0xff,0xfb,0xff,0xf7,0xff,0xfe);b=append(b,packet[34:40]...)}
    return b
}
