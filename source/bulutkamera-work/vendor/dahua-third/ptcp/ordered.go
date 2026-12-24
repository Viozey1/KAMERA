package ptcp

// OrderedReceiver accepts complete media datagrams in byte-offset order.
// It is owned by the tunnel's single reader goroutine. The session mutex
// protects the ACK state against concurrent heartbeat and writer packets.
// Offsets wrap at 2^32; the buffered window is deliberately much smaller.
type OrderedReceiver struct {
	session *Session
	pending map[uint32]*Packet
	pendingBytes int
}

const (
	maxPendingPackets = 256
	maxPendingBytes = 2 * 1024 * 1024
)

func NewOrderedReceiver(session *Session) *OrderedReceiver {
	return &OrderedReceiver{session: session, pending: make(map[uint32]*Packet)}
}

// Receive returns only contiguous, previously undelivered packets. ACK-only
// packets update peer acknowledgements without consuming receive bytes.
func (r *OrderedReceiver) Receive(p *Packet) (ready []*Packet, ack bool) {
	s := r.session
	s.mu.Lock()
	defer s.mu.Unlock()

	if int32(p.Header.Recv-s.peerRecv) >= 0 && int32(s.sent-p.Header.Recv) >= 0 {
		s.peerRecv = p.Header.Recv
		if int32(p.Header.RMID-s.peerRMID) >= 0 {
			s.peerRMID = p.Header.RMID
		}
	}
	if int32(p.Header.Sent-s.peerSent) >= 0 {
		s.peerSent = p.Header.Sent
	}
	n := p.Body.Len()
	if n == 0 {
		return nil, false
	}
	offset := int32(p.Header.Sent-s.recv)
	if offset < 0 {
		return nil, true // old/duplicate; repeat current contiguous ACK
	}
	if offset > 0 {
		if offset <= maxPendingBytes && int64(offset)+int64(n) <= maxPendingBytes && len(r.pending) < maxPendingPackets && r.pendingBytes+n <= maxPendingBytes {
			if _, exists := r.pending[p.Header.Sent]; !exists {
				// The protocol parser may reference its read buffer; retain
				// a private copy for packets held across read calls.
				if copyPacket, err := ParsePacket(p.Serialize()); err == nil {
					r.pending[p.Header.Sent] = copyPacket
					r.pendingBytes += n
				}
			}
		}
		return nil, true // report gap, never ACK across it
	}

	for p != nil {
		ready = append(ready, p)
		s.recv += uint32(p.Body.Len())
		s.rmid = p.Header.LMID
		// Remove stale overlaps as well as the delivered offset so the
		// bounded queue cannot retain entries indefinitely.
		for start := range r.pending {
			if int32(start-s.recv) < 0 {
				r.pendingBytes -= r.pending[start].Body.Len()
				delete(r.pending, start)
			}
		}
		p = r.pending[s.recv]
		if p != nil {
			r.pendingBytes -= p.Body.Len()
			delete(r.pending, s.recv)
		}
	}
	return ready, true
}
