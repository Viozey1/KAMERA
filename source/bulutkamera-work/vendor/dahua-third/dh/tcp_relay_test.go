package dh

import (
	"bufio"
	"bytes"
	"errors"
	"fmt"
	"io"
	"net"
	"strings"
	"testing"
	"time"
)

func TestTCPBindResponseAlignment(t *testing.T) {
	data, _ := encodeTOU(TOUAck, 42, 0, nil)
	raw := append([]byte("HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\n<ok>"), data...)
	rd := bufio.NewReader(bytes.NewReader(raw))
	if err := readTCPBind(rd); err != nil {
		t.Fatal(err)
	}
	f, err := decodeTOU(rd)
	if err != nil || f.Type != TOUAck || f.Session != 42 {
		t.Fatalf("unaligned frame: %+v %v", f, err)
	}
}

func TestTCPBindRejections(t *testing.T) {
	for _, status := range []string{"401 Unauthorized", "403 Forbidden", "500 Error", "302 Redirect"} {
		err := readTCPBind(bufio.NewReader(strings.NewReader("HTTP/1.1 " + status + "\r\n\r\n")))
		if err == nil {
			t.Fatalf("accepted %s", status)
		}
		if strings.HasPrefix(status, "40") && !errors.Is(err, ErrAuthenticationFailed) {
			t.Fatalf("lost auth failure: %v", err)
		}
	}
	for _, headers := range []string{"Content-Length: -1", "Content-Length: 9999999", "Content-Length: 0\r\nContent-Length: 0", "Transfer-Encoding: chunked", "Content-Length: 1"} {
		if err := readTCPBind(bufio.NewReader(strings.NewReader("HTTP/1.1 200 OK\r\n" + headers + "\r\n\r\n"))); err == nil {
			t.Errorf("accepted %s", headers)
		}
	}
}

type shortWriter struct{ bytes.Buffer }

func (w *shortWriter) Write(b []byte) (int, error) {
	if len(b) > 2 {
		b = b[:2]
	}
	return w.Buffer.Write(b)
}

type shortReader struct{ io.Reader }

func (r shortReader) Read(b []byte) (int, error) {
	if len(b) > 1 {
		b = b[:1]
	}
	return r.Reader.Read(b)
}

func TestTOUWireAndPartialIO(t *testing.T) {
	syn, err := encodeTOU(TOUSyn, 0x01020304, 554, nil)
	if err != nil || !bytes.Equal(syn, []byte{0x11, 0, 0, 0, 1, 2, 3, 4, 0, 0, 0, 0, 0, 0, 2, 42, 127, 0, 0, 1}) {
		t.Fatalf("SYN mismatch: %x %v", syn, err)
	}
	data, err := encodeTOU(TOUData, 42, 0, []byte("RTSP"))
	if err != nil {
		t.Fatal(err)
	}
	w := &shortWriter{}
	if err = writeAll(w, data); err != nil {
		t.Fatal(err)
	}
	f, err := decodeTOU(shortReader{w})
	if err != nil || f.Session != 42 || string(f.Data) != "RTSP" {
		t.Fatalf("frame mismatch: %+v %v", f, err)
	}
	for _, bad := range [][]byte{data[:13], append([]byte{0x20}, data[1:]...), append([]byte{0x15}, data[1:]...)} {
		if _, err = decodeTOU(bytes.NewReader(bad)); err == nil {
			t.Fatal("accepted bad frame")
		}
	}
}

func TestTCPAttach(t *testing.T) {
	for _, status := range []string{"200 OK", "401 Unauthorized", "403 Forbidden", "503 Error"} {
		t.Run(status, func(t *testing.T) {
			ln, err := net.Listen("tcp4", "127.0.0.1:0")
			if err != nil {
				t.Fatal(err)
			}
			defer ln.Close()
			server := make(chan error, 1)
			go func() {
				c, e := ln.Accept()
				if e != nil {
					server <- e
					return
				}
				defer c.Close()
				_ = c.SetDeadline(time.Now().Add(time.Second))
				rd := bufio.NewReader(c)
				line, e := rd.ReadString('\n')
				if e != nil || line != "DHPOST /tcprelay/client-bind HTTP/1.1\r\n" {
					server <- fmt.Errorf("bad bind request")
					return
				}
				var size int
				for {
					line, e = rd.ReadString('\n')
					if e != nil {
						server <- e
						return
					}
					if line == "\r\n" {
						break
					}
					fmt.Sscanf(line, "Content-Length: %d", &size)
				}
				b := make([]byte, size)
				if _, e = io.ReadFull(rd, b); e != nil || string(b) != "<body><Token>test&amp;token</Token></body>" {
					server <- fmt.Errorf("bad token body")
					return
				}
				_, e = fmt.Fprintf(c, "HTTP/1.1 %s\r\nContent-Length: 2\r\n\r\nOK", status)
				if e != nil {
					server <- e
					return
				}
				if status != "200 OK" {
					if _, e = rd.ReadByte(); e == nil {
						server <- fmt.Errorf("SYN sent after rejection")
						return
					}
					server <- nil
					return
				}
				f, e := decodeTOU(rd)
				if e != nil || f.Type != TOUSyn {
					server <- fmt.Errorf("missing SYN")
					return
				}
				ack, _ := encodeTOU(TOUAck, f.Session, 0, nil)
				server <- writeAll(c, ack)
			}()
			r, err := attachTCPRelay(ln.Addr().String(), "test&token", 554, time.Second)
			if status == "200 OK" {
				if err != nil {
					t.Fatal(err)
				}
				r.Close()
			} else {
				if err == nil {
					r.Close()
					t.Fatal("rejected bind accepted")
				}
				if strings.HasPrefix(status, "40") && !errors.Is(err, ErrAuthenticationFailed) {
					t.Fatal(err)
				}
			}
			if err = <-server; err != nil {
				t.Fatal(err)
			}
		})
	}
}

func TestTCPAllocationAuthorizationAndCorrelation(t *testing.T) {
	for _, status := range []string{"403 Forbidden", "401 Unauthorized", "503 Error", "200 OK"} {
		t.Run(status, func(t *testing.T) {
			u, err := net.ListenUDP("udp4", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1)})
			if err != nil {
				t.Fatal(err)
			}
			defer u.Close()
			c, err := NewUDPClient(100 * time.Millisecond)
			if err != nil {
				t.Fatal(err)
			}
			defer c.Close()
			if err = c.Connect("127.0.0.1", u.LocalAddr().(*net.UDPAddr).Port); err != nil {
				t.Fatal(err)
			}
			opts := HandshakeOptions{Serial: "TEST", Timeout: 100 * time.Millisecond, DeviceUsername: "user", DevicePassword: "test"}
			if _, err = requestTCPRelayOnPeer(c, opts, nil, "", 554); !errors.Is(err, ErrAuthenticationFailed) {
				t.Fatal("anonymous allocation accepted")
			}
			done := make(chan error, 1)
			go func() {
				_ = u.SetDeadline(time.Now().Add(time.Second))
				b := make([]byte, 4096)
				n, peer, e := u.ReadFromUDP(b)
				if e != nil {
					done <- e
					return
				}
				if !strings.Contains(string(b[:n]), "/device/TEST/tcprelay-channel") || !strings.Contains(string(b[:n]), "DevAuth") {
					done <- fmt.Errorf("missing authenticated request")
					return
				}
				// A stale grant must not be consumed. No TCP dial may result.
				_, _ = u.WriteToUDP([]byte("HTTP/1.1 200 OK\r\nCSeq: 0\r\n\r\n<body><Agent>127.0.0.1:1</Agent><Token>stale</Token></body>"), peer)
				_, e = u.WriteToUDP([]byte("HTTP/1.1 "+status+"\r\nCSeq: 1\r\n\r\n"), peer)
				done <- e
			}()
			_, err = requestTCPRelayOnPeer(c, opts, GetDeviceKey("user", "test", "salt"), "salt", 554)
			if err == nil {
				t.Fatal("invalid grant accepted")
			}
			if strings.HasPrefix(status, "40") && !errors.Is(err, ErrAuthenticationFailed) {
				t.Fatal(err)
			}
			if status == "200 OK" && !errors.Is(err, ErrInvalidResponse) {
				t.Fatalf("stale response consumed: %v", err)
			}
			if e := <-done; e != nil {
				t.Fatal(e)
			}
		})
	}
}

func TestTCPRelayPolicy(t *testing.T) {
	if !permitsTCPRelay("direct,relay,tcprelay") || permitsTCPRelay("notcprelay") || permitsTCPRelay("") {
		t.Fatal("policy gate incorrect")
	}
}

func TestTCPFallbackGate(t *testing.T) {
	grant := &Response{Code: 200, Body: map[string]string{"body/Policy": "tcprelay"}}
	if !canFallbackTCP(ErrTimeout, true, grant) {
		t.Fatal("eligible fallback refused")
	}
	for _, err := range []error{ErrAuthenticationFailed, fmt.Errorf("wrapped: %w", ErrAuthenticationFailed), nil} {
		if canFallbackTCP(err, true, grant) {
			t.Fatal("fallback allowed after denial or success")
		}
	}
	if canFallbackTCP(ErrTimeout, false, grant) || canFallbackTCP(ErrTimeout, true, nil) ||
		canFallbackTCP(ErrTimeout, true, &Response{Code: 403, Body: grant.Body}) ||
		canFallbackTCP(ErrTimeout, true, &Response{Code: 200}) {
		t.Fatal("fallback permitted without authenticated grant")
	}
}

func TestTCPRelayPendingDenialStopsRequest(t *testing.T) {
	c, err := NewUDPClient(time.Second)
	if err != nil {
		t.Fatal(err)
	}
	defer c.Close()
	if err = c.Connect("127.0.0.1", 1); err != nil {
		t.Fatal(err)
	}
	c.queuePending(c.raddr, []byte("HTTP/1.1 403 Forbidden\r\n\r\n"))
	opts := HandshakeOptions{Serial: "TEST", DeviceUsername: "user", DevicePassword: "test", Timeout: time.Second}
	_, err = requestTCPRelayOnPeer(c, opts, GetDeviceKey("user", "test", "salt"), "salt", 554)
	if !errors.Is(err, ErrAuthenticationFailed) || c.cseq != 0 {
		t.Fatalf("sent TCP request after denial: %v", err)
	}
}

func TestTCPRelayReadTimeout(t *testing.T) {
	local, remote := net.Pipe()
	defer local.Close()
	defer remote.Close()
	relay := &TCPRelay{conn: local, reader: bufio.NewReader(local)}
	start := time.Now()
	_, err := relay.ReadFrame(start.Add(30 * time.Millisecond))
	var ne net.Error
	if !errors.As(err, &ne) || !ne.Timeout() {
		t.Fatalf("expected bounded read timeout: %v", err)
	}
}

func TestTCPRelayAllocationAndAttach(t *testing.T) {
	udp, err := net.ListenUDP("udp4", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if err != nil {
		t.Fatal(err)
	}
	defer udp.Close()
	tcp, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer tcp.Close()
	c, err := NewUDPClient(time.Second)
	if err != nil {
		t.Fatal(err)
	}
	defer c.Close()
	if err = c.Connect("127.0.0.1", udp.LocalAddr().(*net.UDPAddr).Port); err != nil {
		t.Fatal(err)
	}
	done := make(chan error, 1)
	go func() {
		_ = udp.SetDeadline(time.Now().Add(time.Second))
		b := make([]byte, 4096)
		_, peer, e := udp.ReadFromUDP(b)
		if e != nil {
			done <- e
			return
		}
		response := fmt.Sprintf("HTTP/1.1 200 OK\r\nCSeq: 1\r\n\r\n<body><Agent>%s</Agent><Token>fresh</Token></body>", tcp.Addr())
		if _, e = udp.WriteToUDP([]byte(response), peer); e != nil {
			done <- e
			return
		}
		_ = tcp.(*net.TCPListener).SetDeadline(time.Now().Add(time.Second))
		conn, e := tcp.Accept()
		if e != nil {
			done <- e
			return
		}
		defer conn.Close()
		_ = conn.SetDeadline(time.Now().Add(time.Second))
		rd := bufio.NewReader(conn)
		var size int
		for {
			line, e := rd.ReadString('\n')
			if e != nil {
				done <- e
				return
			}
			if line == "\r\n" {
				break
			}
			fmt.Sscanf(line, "Content-Length: %d", &size)
		}
		body := make([]byte, size)
		if _, e = io.ReadFull(rd, body); e != nil || string(body) != "<body><Token>fresh</Token></body>" {
			done <- fmt.Errorf("wrong grant token")
			return
		}
		if _, e = io.WriteString(conn, "HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n"); e != nil {
			done <- e
			return
		}
		syn, e := decodeTOU(rd)
		if e != nil || syn.Type != TOUSyn {
			done <- fmt.Errorf("missing SYN")
			return
		}
		ack, _ := encodeTOU(TOUAck, syn.Session, 0, nil)
		if e = writeAll(conn, ack); e != nil {
			done <- e
			return
		}
		frame, e := decodeTOU(rd)
		if e != nil || frame.Type != TOUKeepalive {
			done <- fmt.Errorf("missing keepalive")
			return
		}
		done <- nil
	}()
	opts := HandshakeOptions{Serial: "TEST", DeviceUsername: "user", DevicePassword: "test", Timeout: time.Second}
	r, err := requestTCPRelayOnPeer(c, opts, GetDeviceKey("user", "test", "salt"), "salt", 554)
	if err != nil {
		t.Fatal(err)
	}
	defer r.Close()
	if err = r.WriteFrame(TOUKeepalive, 0, 0, nil); err != nil {
		t.Fatal(err)
	}
	if err = <-done; err != nil {
		t.Fatal(err)
	}
}
