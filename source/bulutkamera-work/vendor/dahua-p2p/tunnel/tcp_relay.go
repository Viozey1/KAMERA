package tunnel

import (
	"time"

	"github.com/blackjid/dahua-p2p/dh"
	"github.com/blackjid/dahua-p2p/ptcp"
)

type tcpRelayTransport interface {
	Close() error
	SetWriteDeadline(time.Time) error
	InitialSession() uint32
	WriteFrame(byte, uint32, uint32, []byte) error
	ReadFrame(time.Time) (dh.TOUFrame, error)
}

// TCP framing cannot be resumed after a partial frame timeout. Close the
// transport on any read failure instead of reinterpreting remaining bytes.
func (t *Tunnel) tcpRelayReader() {
	defer t.Close()
	for {
		frame, err := t.tcpRelay.ReadFrame(time.Now().Add(30 * time.Second))
		if err != nil {
			return
		}
		t.ackHeartbeat()
		switch frame.Type {
		case dh.TOUAck:
			if frame.AckValue != 0 {
				continue
			}
			t.connChMu.Lock()
			if ch, ok := t.connCh[frame.Session]; ok {
				ch <- true
				delete(t.connCh, frame.Session)
			}
			t.connChMu.Unlock()
		case dh.TOUData:
			if len(frame.Data) == 0 {
				continue
			}
			t.realmsMu.RLock()
			c := t.realms[frame.Session]
			t.realmsMu.RUnlock()
			if c == nil {
				continue
			}
			select {
			case c.dataCh <- frame.Data:
			default:
				// Closing the channel is safer than silently dropping data.
				t.errorf("payload channel full, closing TCP relay")
				return
			}
		case dh.TOUSyn:
			// We only open client-initiated sessions. Never accept unsolicited
			// remote ports; they have not been requested by a local client.
			return
		case dh.TOUKeepalive, dh.TOUService:
		}
	}
}

func (t *Tunnel) tcpRelayHeartbeat() {
	ticker := time.NewTicker(6 * time.Second)
	defer ticker.Stop()
	for {
		select {
		case <-t.done:
			return
		case <-ticker.C:
			if err := t.sendPacket(ptcp.NewHeartbeatBody()); err != nil {
				_ = t.Close()
				return
			}
		}
	}
}

func (t *Tunnel) setTransportWriteDeadline(deadline time.Time) error {
	if t.tcpRelay != nil {
		limit := time.Now().Add(10 * time.Second)
		if deadline.IsZero() || deadline.After(limit) {
			deadline = limit
		}
		return t.tcpRelay.SetWriteDeadline(deadline)
	}
	return t.client.SetWriteDeadline(deadline)
}
