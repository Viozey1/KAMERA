package dh

import (
    "errors"
    "fmt"
    "net"
    "time"

    "github.com/blackjid/dahua-p2p/ptcp"
)

// A timeout from the UDP socket is a transport timeout, never a permission denial.
func transportTimeout(err error) bool {
    if errors.Is(err, ErrTimeout) { return true }
    var ne net.Error
    return errors.As(err, &ne) && ne.Timeout()
}

type syncPeer interface {
    Send([]byte) error
    ReadRaw(time.Duration) ([]byte, error)
}

// Do not start application realms until the selected peer has answered SYNC.
// Retransmit the original frame at the same byte offset, not a new SYNC body.
func handshakePTCPSync(peer syncPeer, timeout time.Duration) (*ptcp.Session, error) {
    if timeout <= 0 { timeout = DefaultTimeout }
    session := ptcp.NewSession()
    wire := session.Send(ptcp.NewSyncBody()).Serialize()
    ordered := ptcp.NewOrderedReceiver(session)
    deadline := time.Now().Add(timeout)
    for time.Now().Before(deadline) {
        if err := peer.Send(wire); err != nil { return nil, err }
        window := time.Now().Add(500*time.Millisecond)
        if window.After(deadline) { window = deadline }
        for time.Now().Before(window) {
            raw, err := peer.ReadRaw(time.Until(window))
            if err != nil {
                if errors.Is(err, ErrAuthenticationFailed) { return nil, err }
                if transportTimeout(err) { break }
                return nil, err
            }
            p, err := ptcp.ParsePacket(raw)
            if err != nil { continue }
            if p.Body.Type != ptcp.BodyTypeSync && p.Body.Type != ptcp.BodyTypeEmpty { continue }
            ready, _ := ordered.Receive(p)
            for _, received := range ready {
                if received.Body.Type == ptcp.BodyTypeSync {
                    if err := peer.Send(session.Send(ptcp.NewEmptyBody()).Serialize()); err != nil {return nil,err}
                    return session,nil
                }
            }
            // A pure ACK must explicitly acknowledge the four-byte outbound SYN.
            if p.Body.Type == ptcp.BodyTypeEmpty && p.Header.Recv == 4 && p.Header.RMID == 0 { return session,nil }
        }
    }
    return nil, fmt.Errorf("PTCP SYNC peer acknowledgement missing: %w", ErrTimeout)
}
