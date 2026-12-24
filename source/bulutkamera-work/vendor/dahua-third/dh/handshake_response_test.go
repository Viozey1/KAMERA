package dh

import (
	"errors"
	"net"
	"testing"
	"time"
)

func localResponseSocket(t *testing.T) *net.UDPConn {
	t.Helper()
	s, err := net.ListenUDP("udp4", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = s.Close() })
	return s
}

func responseClient(t *testing.T, peer *net.UDPConn) *UDPClient {
	t.Helper()
	c, err := NewUDPClient(120 * time.Millisecond)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = c.Close() })
	if err := c.Connect("127.0.0.1", peer.LocalAddr().(*net.UDPAddr).Port); err != nil {
		t.Fatal(err)
	}
	return c
}

func sendResponse(t *testing.T, peer *net.UDPConn, c *UDPClient, data string) {
	t.Helper()
	_, err := peer.WriteToUDP([]byte(data), &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1), Port: c.LocalPort()})
	if err != nil {
		t.Fatal(err)
	}
}

func TestReadFinalIgnoresStaleAndProvisional(t *testing.T) {
	s := localResponseSocket(t)
	c := responseClient(t, s)
	sendResponse(t, s, c, "HTTP/1.1 200 OK\r\nCSeq: 1\r\n\r\n<body><Old>yes</Old></body>")
	sendResponse(t, s, c, "HTTP/1.1 100 Trying\r\nCSeq:2\r\n\r\n")
	sendResponse(t, s, c, "HTTP/1.1 100 Trying\r\nCSeq: 2\r\n\r\n")
	sendResponse(t, s, c, "HTTP/1.1 200 OK\r\ncseq:2\r\n\r\n<body><Fresh>yes</Fresh></body>")
	r, err := c.ReadFinal(2)
	if err != nil || r.Body["body/Fresh"] != "yes" {
		t.Fatalf("incorrect final response: %v", err)
	}
}

func TestReadFinalDenialIsTerminalEvenWithWrongSequence(t *testing.T) {
	s := localResponseSocket(t)
	c := responseClient(t, s)
	sendResponse(t, s, c, "HTTP/1.1 403 Forbidden\r\nCSeq: 1\r\n\r\n")
	_, err := c.ReadFinal(2)
	if !errors.Is(err, ErrAuthenticationFailed) {
		t.Fatalf("denial not honored: %v", err)
	}
}

func TestRelayAcknowledgementRequiresFinal200(t *testing.T) {
	agent, control := localResponseSocket(t), localResponseSocket(t)
	c := responseClient(t, agent)
	sendResponse(t, agent, c, "HTTP/1.1 100 Trying\r\nCSeq: 2\r\n\r\n")
	sendResponse(t, agent, c, "HTTP/1.1 200 OK\r\nCSeq: 1\r\n\r\n")
	if err := c.readRelayAck(2, control.LocalAddr().(*net.UDPAddr)); err == nil {
		t.Fatal("premature success")
	}
	sendResponse(t, agent, c, "HTTP/1.1 100 Trying\r\nCSeq: 2\r\n\r\n")
	sendResponse(t, agent, c, "HTTP/1.1 200 OK\r\nCSeq: 2\r\n\r\n")
	if err := c.readRelayAck(2, control.LocalAddr().(*net.UDPAddr)); err != nil {
		t.Fatal(err)
	}
}

func TestRelayAcknowledgementControlDenialIsTerminal(t *testing.T) {
	agent, control := localResponseSocket(t), localResponseSocket(t)
	c := responseClient(t, agent)
	sendResponse(t, control, c, "HTTP/1.1 403 Forbidden\r\nCSeq: 2\r\n\r\n")
	err := c.readRelayAck(2, control.LocalAddr().(*net.UDPAddr))
	if !errors.Is(err, ErrAuthenticationFailed) {
		t.Fatalf("denial not honored: %v", err)
	}
}
