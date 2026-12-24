package ptcp

import "testing"

func mediaPacket(start, id uint32, value byte) *Packet {
	return NewPacket(&Header{Sent:start, LMID:id}, NewPayloadBody(1, []byte{value}))
}

func TestOrderedReceiverGapAndDuplicate(t *testing.T) {
	s := NewSession()
	r := NewOrderedReceiver(s)
	a := mediaPacket(0, 1, 'A')
	b := mediaPacket(13, 2, 'B')
	c := mediaPacket(26, 3, 'C')
	for _, p := range []*Packet{c,b,b} {
		if got, ack := r.Receive(p); len(got)!=0 || !ack || s.Stats().Recv!=0 {
			t.Fatal("gap advanced ACK or delivered data")
		}
	}
	got, ack := r.Receive(a)
	if len(got)!=3 || !ack || s.Stats().Recv!=39 { t.Fatal("gap did not drain") }
	for i,p := range got { if p.Body.Data[0]!=byte('A'+i) { t.Fatal("out of order") } }
	if got,_ := r.Receive(a); len(got)!=0 || s.Stats().Recv!=39 { t.Fatal("duplicate delivered") }
}

func TestOrderedReceiverWrap(t *testing.T) {
	s:=NewSession()
	s.recv= ^uint32(0)-5
	r:=NewOrderedReceiver(s)
	a:=mediaPacket(s.recv,1,'A')
	b:=mediaPacket(s.recv+13,2,'B')
	r.Receive(b)
	got,_:=r.Receive(a)
	if len(got)!=2 || s.Stats().Recv!=20 { t.Fatalf("wrap failed: %d",s.Stats().Recv) }
}

func TestOrderedReceiverBoundAndEmpty(t *testing.T) {
	s:=NewSession()
	r:=NewOrderedReceiver(s)
	for i:=1;i<=maxPendingPackets+10;i++ { r.Receive(mediaPacket(uint32(i*13),uint32(i),'X')) }
	if len(r.pending)!=maxPendingPackets { t.Fatal("unbounded pending queue") }
	if got,ack:=r.Receive(NewPacket(&Header{Sent:999},NewEmptyBody())); len(got)!=0 || ack || s.Stats().Recv!=0 { t.Fatal("empty consumed bytes") }
}
