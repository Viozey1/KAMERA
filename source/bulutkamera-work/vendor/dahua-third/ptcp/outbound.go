package ptcp

import (
	"errors"
	"time"
)

var ErrOutboundWindow = errors.New("PTCP outbound window full")
var ErrOutboundRetry = errors.New("PTCP outbound acknowledgement timeout")

const (
	retryBase = 500 * time.Millisecond
	maxRetries = 5
	maxOutboundPackets = 512
	maxOutboundBytes = 2 * 1024 * 1024
)

type outstandingPacket struct {
	packet *Packet
	lastSent time.Time
	retries int
}

// OutboundQueue is accessed under the tunnel's send permit. Session methods
// remain separately synchronized with the inbound reader.
type OutboundQueue struct {
	session *Session
	pending []outstandingPacket
	bytes int
}

func NewOutboundQueue(session *Session) *OutboundQueue {
	return &OutboundQueue{session: session}
}

func (q *OutboundQueue) prune() {
	ack := q.session.Stats().PeerRecv
	for len(q.pending)>0 {
		p := q.pending[0].packet
		if int32(ack-(p.Header.Sent+uint32(p.Body.Len()))) < 0 { break }
		q.bytes -= p.Body.Len()
		q.pending[0] = outstandingPacket{}
		q.pending = q.pending[1:]
	}
}

func (q *OutboundQueue) Send(body *Body, now time.Time) (*Packet,error) {
	q.prune()
	n := body.Len()
	if n>0 && (len(q.pending)>=maxOutboundPackets || q.bytes+n>maxOutboundBytes) {
		return nil,ErrOutboundWindow
	}
	p := q.session.Send(body)
	if n>0 {
		// Preserve the original body and byte offset even after caller
		// reuses its input buffer.
		saved,err := ParsePacket(p.Serialize())
		if err!=nil { return nil,err }
		q.pending=append(q.pending,outstandingPacket{packet:saved,lastSent:now})
		q.bytes+=n
	}
	return p,nil
}

// Due returns retransmissions with their original byte offsets and PIDs,
// current ACKs and fresh message IDs. Retrying never advances Sent.
func (q *OutboundQueue) Due(now time.Time) ([]*Packet,error) {
	q.prune()
	var packets []*Packet
	for i := range q.pending {
		p := &q.pending[i]
		if now.Sub(p.lastSent) < retryBase * time.Duration(1<<p.retries) { continue }
		if p.retries>=maxRetries { return nil,ErrOutboundRetry }
		p.retries++
		p.lastSent=now
		packets=append(packets,q.session.retryPacket(p.packet))
	}
	return packets,nil
}

func (s *Session) retryPacket(p *Packet) *Packet {
	s.mu.Lock()
	defer s.mu.Unlock()
	h := *p.Header
	h.Recv = s.recv
	h.RMID = s.rmid
	h.LMID = s.id
	s.id++
	return NewPacket(&h,p.Body)
}
