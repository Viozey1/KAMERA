package dh

import (
    "bytes"
    "errors"
    "testing"
    "time"

    "github.com/blackjid/dahua-p2p/ptcp"
)

type scriptedSyncPeer struct {
    writes [][]byte
    reads int
    deny bool
    silent bool
}
func (p *scriptedSyncPeer) Send(data []byte) error {
    p.writes = append(p.writes, append([]byte(nil),data...))
    return nil
}
func (p *scriptedSyncPeer) ReadRaw(wait time.Duration) ([]byte,error) {
    p.reads++
    if p.deny { return nil, ErrAuthenticationFailed }
    if p.silent || p.reads == 1 {
        if p.silent { time.Sleep(wait) }
        return nil, ErrTimeout
    }
    return ptcp.NewSession().Send(ptcp.NewSyncBody()).Serialize(), nil
}

func TestSyncRetriesOriginalFrame(t *testing.T) {
    p := &scriptedSyncPeer{}
    session, err := handshakePTCPSync(p,time.Second)
    if err != nil { t.Fatal(err) }
    if len(p.writes)!=2 || !bytes.Equal(p.writes[0],p.writes[1]) { t.Fatal("SYNC retransmission advanced the original frame") }
    if session.Stats().Sent != 4 || session.Stats().Recv != 4 { t.Fatalf("unexpected session counters: %+v",session.Stats()) }
}

func TestSyncDoesNotAcceptSilentPeer(t *testing.T) {
    p := &scriptedSyncPeer{silent:true}
    session, err := handshakePTCPSync(p,20*time.Millisecond)
    if session != nil || !errors.Is(err,ErrTimeout) { t.Fatalf("silent peer accepted: %v",err) }
}
func TestSyncAuthorizationDenialIsTerminal(t *testing.T) {
    p := &scriptedSyncPeer{deny:true}
    session, err := handshakePTCPSync(p,time.Second)
    if session != nil || !errors.Is(err,ErrAuthenticationFailed) || len(p.writes)!=1 { t.Fatalf("permission denial not terminal: %v",err) }
}
