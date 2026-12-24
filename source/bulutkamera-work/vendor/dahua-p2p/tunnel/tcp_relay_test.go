package tunnel

import (
	"io"
	"sync"
	"testing"
	"time"

	"github.com/blackjid/dahua-p2p/dh"
)

type fakeTOU struct {
	incoming chan dh.TOUFrame
	outgoing chan dh.TOUFrame
	closed   chan struct{}
	once     sync.Once
}

func (f *fakeTOU) Close() error                     { f.once.Do(func() { close(f.closed) }); return nil }
func (f *fakeTOU) InitialSession() uint32           { return 1 }
func (f *fakeTOU) SetWriteDeadline(time.Time) error { return nil }
func (f *fakeTOU) WriteFrame(kind byte, id, port uint32, data []byte) error {
	select {
	case f.outgoing <- dh.TOUFrame{Type: kind, Session: id, Data: append([]byte(nil), data...), AckValue: port}:
		return nil
	case <-f.closed:
		return io.EOF
	}
}
func (f *fakeTOU) ReadFrame(deadline time.Time) (dh.TOUFrame, error) {
	select {
	case x := <-f.incoming:
		return x, nil
	case <-f.closed:
		return dh.TOUFrame{}, io.EOF
	case <-time.After(time.Until(deadline)):
		return dh.TOUFrame{}, io.EOF
	}
}

func TestTCPRelayRealmDataAndClose(t *testing.T) {
	f := &fakeTOU{incoming: make(chan dh.TOUFrame, 8), outgoing: make(chan dh.TOUFrame, 8), closed: make(chan struct{})}
	tn := &Tunnel{tcpRelay: f, done: make(chan struct{}), realms: make(map[uint32]*Conn), connCh: make(map[uint32]chan bool), trace: nopLog, errorf: nopLog}
	go tn.tcpRelayReader()
	defer tn.Close()
	type result struct {
		c   *Conn
		err error
	}
	opened := make(chan result, 1)
	go func() { c, err := tn.Dial(554); opened <- result{c, err} }()
	var syn dh.TOUFrame
	select {
	case syn = <-f.outgoing:
	case <-time.After(time.Second):
		t.Fatal("no SYN")
	}
	if syn.Type != dh.TOUSyn || syn.AckValue != 554 {
		t.Fatal("not TOU SYN")
	}
	f.incoming <- dh.TOUFrame{Type: dh.TOUAck, Session: syn.Session ^ 1}
	select {
	case <-opened:
		t.Fatal("accepted unrelated ACK")
	case <-time.After(20 * time.Millisecond):
	}
	f.incoming <- dh.TOUFrame{Type: dh.TOUAck, Session: syn.Session}
	var c *Conn
	select {
	case r := <-opened:
		if r.err != nil {
			t.Fatal(r.err)
		}
		c = r.c
	case <-time.After(time.Second):
		t.Fatal("no realm")
	}
	if _, err := c.Write([]byte("request")); err != nil {
		t.Fatal(err)
	}
	select {
	case data := <-f.outgoing:
		if data.Type != dh.TOUData || data.Session != syn.Session || string(data.Data) != "request" {
			t.Fatal("bad data")
		}
	case <-time.After(time.Second):
		t.Fatal("no data")
	}
	f.incoming <- dh.TOUFrame{Type: dh.TOUData, Session: syn.Session, Data: []byte("response")}
	_ = c.SetReadDeadline(time.Now().Add(time.Second))
	b := make([]byte, 8)
	if _, err := io.ReadFull(c, b); err != nil || string(b) != "response" {
		t.Fatalf("read %q %v", b, err)
	}
	if err := tn.Close(); err != nil {
		t.Fatal(err)
	}
	if _, err := c.Read(b); err != io.EOF {
		t.Fatalf("expected EOF, got %v", err)
	}
}
