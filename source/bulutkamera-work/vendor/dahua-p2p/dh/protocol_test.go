package dh

import (
	"fmt"
	"net"
	"strings"
	"testing"
	"time"

	"github.com/blackjid/dahua-p2p/ptcp"
)

func TestParseResponseCRLF(t *testing.T) {
	raw := "DHP2P/1.0 200 OK\r\n" +
		"CSeq: 1\r\n" +
		"Content-Type: text/xml\r\n" +
		"\r\n" +
		"<body><US>p2p.example.com:443</US></body>"
	r, err := ParseResponse(raw)
	if err != nil {
		t.Fatalf("ParseResponse: %v", err)
	}
	if r.Code != 200 {
		t.Fatalf("code: got %d, want 200", r.Code)
	}
	if r.Status != "OK" {
		t.Fatalf("status: got %q, want OK", r.Status)
	}
	if got := r.Body["body/US"]; got != "p2p.example.com:443" {
		t.Fatalf("body/US: got %q", got)
	}
	if got := r.Headers["CSeq"]; got != "1" {
		t.Fatalf("CSeq: got %q", got)
	}
}

func TestParseResponseLFOnly(t *testing.T) {
	// Some servers emit bare LFs. ParseResponse should accept them.
	raw := "DHP2P/1.0 200 OK\n" +
		"CSeq: 2\n" +
		"\n" +
		"<body><Token>abcdef</Token></body>"
	r, err := ParseResponse(raw)
	if err != nil {
		t.Fatalf("ParseResponse(LF): %v", err)
	}
	if r.Code != 200 {
		t.Fatalf("code: got %d, want 200", r.Code)
	}
	if got := r.Body["body/Token"]; got != "abcdef" {
		t.Fatalf("body/Token: got %q", got)
	}
}

func TestParseResponseBadFormat(t *testing.T) {
	if _, err := ParseResponse("not a response"); err != ErrInvalidResponse {
		t.Fatalf("expected ErrInvalidResponse, got %v", err)
	}
}

func TestParseResponseShortStatusLine(t *testing.T) {
	raw := "BAD\r\n\r\n"
	if _, err := ParseResponse(raw); err != ErrInvalidResponse {
		t.Fatalf("expected ErrInvalidResponse, got %v", err)
	}
}

func TestFormatIdentifyFixedWidth(t *testing.T) {
	// All bytes must render as exactly two hex digits so the device sees
	// consistent field widths.
	got := formatIdentify([]byte{0x00, 0x0f, 0xff, 0x05})
	want := "00 0f ff 05"
	if got != want {
		t.Fatalf("formatIdentify: got %q, want %q", got, want)
	}

	// Every field between spaces must be exactly 2 chars.
	for _, part := range strings.Split(got, " ") {
		if len(part) != 2 {
			t.Fatalf("non-2-char part %q in %q", part, got)
		}
	}
}

func TestIPToBytes(t *testing.T) {
	got, err := ipToBytes("192.168.1.10:554")
	if err != nil {
		t.Fatal(err)
	}
	if len(got) != 6 {
		t.Fatalf("length: got %d, want 6", len(got))
	}
	// Output is the inverted bytes: port (big-endian) then IP.
	// 554 = 0x022A → before invert: 0x02, 0x2A
	// Inverted: ~0x02, ~0x2A, ~192, ~168, ~1, ~10
	want := []byte{^byte(0x02), ^byte(0x2A), ^byte(192), ^byte(168), ^byte(1), ^byte(10)}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("byte %d: got %#x, want %#x", i, got[i], want[i])
		}
	}
}

func TestIPToBytesBadInput(t *testing.T) {
	for _, address := range []string{"no-colon", "not-an-ip:554", "192.168.1.10:0", "192.168.1.10:99999"} {
		if _, err := ipToBytes(address); err != ErrInvalidResponse {
			t.Fatalf("ipToBytes(%q) error = %v, want ErrInvalidResponse", address, err)
		}
	}
}

func TestSameUDPAddr(t *testing.T) {
	a, err := net.ResolveUDPAddr("udp", "192.0.2.1:8800")
	if err != nil {
		t.Fatal(err)
	}
	b, err := net.ResolveUDPAddr("udp", "192.0.2.1:8800")
	if err != nil {
		t.Fatal(err)
	}
	other, err := net.ResolveUDPAddr("udp", "192.0.2.2:8800")
	if err != nil {
		t.Fatal(err)
	}
	if !sameUDPAddr(a, b) || sameUDPAddr(a, other) || sameUDPAddr(a, nil) {
		t.Fatal("sameUDPAddr did not enforce exact peer identity")
	}
}

func TestRandomBytesLength(t *testing.T) {
	for _, n := range []int{1, 4, 8, 16, 64} {
		b := RandomBytes(n)
		if len(b) != n {
			t.Fatalf("RandomBytes(%d) returned %d bytes", n, len(b))
		}
	}
}

func TestRandomBytesNotConstant(t *testing.T) {
	// crypto/rand must produce variability; same-length successive calls
	// should not be equal.
	a := RandomBytes(16)
	b := RandomBytes(16)
	equal := true
	for i := range a {
		if a[i] != b[i] {
			equal = false
			break
		}
	}
	if equal {
		t.Fatalf("two successive RandomBytes(16) were identical: %x", a)
	}
}

func TestHandshakeSocketKeepsLocalPortAcrossProtocolPeers(t *testing.T) {
	// Dahua expects one source port across cloud discovery, P2P info,
	// channel negotiation, relay-agent negotiation and the final media path.
	client, err := NewUDPClientPort(time.Second, 0)
	if err != nil {
		t.Fatalf("create handshake socket: %v", err)
	}
	defer client.Close()

	localPort := client.LocalPort()
	for _, peer := range []struct {
		host string
		port int
	}{
		{host: "127.0.0.1", port: 8800},
		{host: "127.0.0.1", port: 8801},
		{host: "127.0.0.1", port: 9000},
	} {
		if err := client.Connect(peer.host, peer.port); err != nil {
			t.Fatalf("connect socket to %s:%d: %v", peer.host, peer.port, err)
		}
		if got := client.LocalPort(); got != localPort {
			t.Fatalf("local UDP port changed: got %d, want %d", got, localPort)
		}
	}
}

func TestDevicePortCandidatesUseBoundedObservedWindow(t *testing.T) {
	ports := devicePortCandidates(8800)
	if len(ports) != 41 {
		t.Fatalf("candidate count = %d, want 41", len(ports))
	}
	if ports[0] != 8775 || ports[len(ports)-1] != 8815 {
		t.Fatalf("candidate range = %d..%d, want 8775..8815", ports[0], ports[len(ports)-1])
	}
}

func TestDevicePortCandidatesClipAtValidUDPRange(t *testing.T) {
	low := devicePortCandidates(10)
	if len(low) != 25 || low[0] != 1 || low[len(low)-1] != 25 {
		t.Fatalf("low-bound candidates = %v", low)
	}
	high := devicePortCandidates(65530)
	if len(high) != 31 || high[0] != 65505 || high[len(high)-1] != 65535 {
		t.Fatalf("high-bound candidates = %v", high)
	}
	if devicePortCandidates(0) != nil || devicePortCandidates(65536) != nil {
		t.Fatal("invalid base port must produce no candidates")
	}
}

func TestBuildPunchProbeEncodesEachExactCandidateAddress(t *testing.T) {
	cookie := []byte{1, 2, 3, 4}
	transID := make([]byte, 12)
	invertedCID := make([]byte, 8)
	first, err := buildPunchProbe(cookie, transID, invertedCID, "192.0.2.10:8775")
	if err != nil {
		t.Fatal(err)
	}
	second, err := buildPunchProbe(cookie, transID, invertedCID, "192.0.2.10:8776")
	if err != nil {
		t.Fatal(err)
	}
	if len(first) != 44 || len(second) != 44 {
		t.Fatalf("probe lengths = %d and %d, want 44", len(first), len(second))
	}
	if string(first[:4]) != punchProbeMagic || string(second[:4]) != punchProbeMagic {
		t.Fatal("probe magic is incorrect")
	}
	if string(first[38:]) == string(second[38:]) {
		t.Fatal("candidate-specific encoded destination port was reused")
	}
	want, err := ipToBytes("192.0.2.10:8775")
	if err != nil {
		t.Fatal(err)
	}
	if string(first[38:]) != string(want) {
		t.Fatal("probe does not encode its exact destination")
	}
}

func TestValidPunchResponseAndExpectedPeerFiltering(t *testing.T) {
	if !validPunchResponse(append([]byte(punchResponseMagic), make([]byte, 16)...)) {
		t.Fatal("valid device response magic was rejected")
	}
	if validPunchResponse([]byte("HTTP/1.0 200")) {
		t.Fatal("unrelated packet was accepted as a punch response")
	}
	public, _ := net.ResolveUDPAddr("udp", "192.0.2.10:8800")
	local, _ := net.ResolveUDPAddr("udp", "192.168.1.10:554")
	candidate, _ := net.ResolveUDPAddr("udp", "192.0.2.10:8799")
	wrongPort, _ := net.ResolveUDPAddr("udp", "192.0.2.10:9000")
	wrongHost, _ := net.ResolveUDPAddr("udp", "192.0.2.11:8799")
	ports := devicePortCandidates(public.Port)
	if !isExpectedPunchPeer(candidate, public, ports, local) ||
		!isExpectedPunchPeer(local, public, ports, local) {
		t.Fatal("valid public candidate or LAN peer was rejected")
	}
	if isExpectedPunchPeer(wrongPort, public, ports, local) ||
		isExpectedPunchPeer(wrongHost, public, ports, local) ||
		isExpectedPunchPeer(nil, public, ports, local) {
		t.Fatal("unrelated peer was accepted")
	}
}

func TestBuildPunchProbeRejectsMalformedIdentifiers(t *testing.T) {
	if _, err := buildPunchProbe([]byte{1}, make([]byte, 12), make([]byte, 8), "192.0.2.10:554"); err == nil {
		t.Fatal("expected malformed cookie to be rejected")
	}
	if _, err := buildPunchProbe(make([]byte, 4), make([]byte, 12), make([]byte, 8), "hostname:554"); err == nil {
		t.Fatal("expected non-IPv4 destination to be rejected")
	}
}

func TestPerformRelayHandshakeEstablishesPTCPSync(t *testing.T) {
	server, err := net.ListenUDP("udp", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if err != nil {
		t.Fatal(err)
	}
	defer server.Close()

	serverResult := make(chan error, 1)
	go func() {
		_ = server.SetReadDeadline(time.Now().Add(2 * time.Second))
		buf := make([]byte, 2048)
		n, peer, readErr := server.ReadFromUDP(buf)
		if readErr != nil {
			serverResult <- readErr
			return
		}
		request, parseErr := ptcp.ParsePacket(buf[:n])
		if parseErr != nil {
			serverResult <- parseErr
			return
		}
		if request.Body.Type != ptcp.BodyTypeSync {
			serverResult <- fmt.Errorf("request body type = %v, want SYNC", request.Body.Type)
			return
		}
		response := ptcp.NewSession().Send(ptcp.NewSyncBody())
		_, writeErr := server.WriteToUDP(response.Serialize(), peer)
		serverResult <- writeErr
	}()

	client, err := NewUDPClient(time.Second)
	if err != nil {
		t.Fatal(err)
	}
	defer client.Close()
	if err := client.Connect("127.0.0.1", server.LocalAddr().(*net.UDPAddr).Port); err != nil {
		t.Fatal(err)
	}

	session, err := performRelayHandshake(client, "127.0.0.1", server.LocalAddr().(*net.UDPAddr).Port, HandshakeOptions{Timeout: time.Second})
	if err != nil {
		t.Fatalf("performRelayHandshake: %v", err)
	}
	if session == nil {
		t.Fatal("relay handshake returned a nil PTCP session")
	}
	if err := <-serverResult; err != nil {
		t.Fatalf("fake relay server: %v", err)
	}
}

func TestUDPClientQueuesDatagramsFromOtherPeers(t *testing.T) {
	mainServer, err := net.ListenUDP("udp", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if err != nil {
		t.Fatal(err)
	}
	defer mainServer.Close()
	agentServer, err := net.ListenUDP("udp", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if err != nil {
		t.Fatal(err)
	}
	defer agentServer.Close()

	client, err := NewUDPClient(time.Second)
	if err != nil {
		t.Fatal(err)
	}
	defer client.Close()
	if err := client.Connect("127.0.0.1", mainServer.LocalAddr().(*net.UDPAddr).Port); err != nil {
		t.Fatal(err)
	}
	clientAddr := &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1), Port: client.LocalPort()}

	go func() {
		time.Sleep(20 * time.Millisecond)
		_, _ = agentServer.WriteToUDP([]byte("agent-response"), clientAddr)
		time.Sleep(20 * time.Millisecond)
		_, _ = mainServer.WriteToUDP([]byte("main-response"), clientAddr)
	}()

	mainResponse, err := client.Recv(time.Second)
	if err != nil {
		t.Fatalf("read main response: %v", err)
	}
	if string(mainResponse) != "main-response" {
		t.Fatalf("main response = %q", mainResponse)
	}

	if err := client.Connect("127.0.0.1", agentServer.LocalAddr().(*net.UDPAddr).Port); err != nil {
		t.Fatal(err)
	}
	agentResponse, err := client.Recv(time.Second)
	if err != nil {
		t.Fatalf("read queued agent response: %v", err)
	}
	if string(agentResponse) != "agent-response" {
		t.Fatalf("queued agent response = %q, want agent-response", agentResponse)
	}
}

