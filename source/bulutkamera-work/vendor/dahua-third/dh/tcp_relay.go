package dh

// TCP relay is a separate TOU transport, not PTCP over a TCP socket.
// Wire reference: the repository's dh-fwd/core/{tou,tcp_relay,tunnel}.go.
// The DMSS report independently identifies the TCP relay channel and bind
// stages, but does not establish complete wire compatibility.
import (
	"bufio"
	"crypto/rand"
	"encoding/binary"
	"encoding/xml"
	"errors"
	"fmt"
	"io"
	"net"
	"strconv"
	"strings"
	"time"
)

const (
	TOUData        byte = 0
	TOUSyn         byte = 1
	TOUAck         byte = 2
	TOUKeepalive   byte = 3
	TOUService     byte = 4
	touHeaderSize       = 12
	maxTOUData          = 65536 - touHeaderSize
	maxBindHeaders      = 16384
	maxBindBody         = 65536
)

type TOUFrame struct {
	Type     byte
	Session  uint32
	Data     []byte
	AckValue uint32
}

// TCPRelay owns one bound TCP socket. A single reader and serialized writers
// are required; the tunnel supplies that serialization.
type TCPRelay struct {
	conn           net.Conn
	reader         *bufio.Reader
	initialSession uint32
}

func (r *TCPRelay) Close() error                       { return r.conn.Close() }
func (r *TCPRelay) SetWriteDeadline(t time.Time) error { return r.conn.SetWriteDeadline(t) }
func (r *TCPRelay) InitialSession() uint32             { return r.initialSession }

func encodeTOU(kind byte, session uint32, port uint32, data []byte) ([]byte, error) {
	size := touHeaderSize
	switch kind {
	case TOUData:
		if len(data) > maxTOUData {
			return nil, ErrInvalidResponse
		}
		size += len(data)
	case TOUSyn:
		if port == 0 || port > 65535 {
			return nil, ErrInvalidResponse
		}
		size = 20
	case TOUAck:
		size = 16
	case TOUKeepalive, TOUService:
	default:
		return nil, ErrInvalidResponse
	}
	b := make([]byte, size)
	b[0] = 0x10 | kind
	binary.BigEndian.PutUint32(b[4:8], session)
	if kind == TOUData {
		binary.BigEndian.PutUint16(b[2:4], uint16(len(data)))
		copy(b[12:], data)
	} else if kind == TOUSyn {
		binary.BigEndian.PutUint16(b[14:16], uint16(port))
		b[16], b[19] = 127, 1
	}
	return b, nil
}

func decodeTOU(rd io.Reader) (TOUFrame, error) {
	var h [touHeaderSize]byte
	if _, err := io.ReadFull(rd, h[:]); err != nil {
		return TOUFrame{}, err
	}
	if h[0]>>4 != 1 {
		return TOUFrame{}, ErrInvalidResponse
	}
	f := TOUFrame{Type: h[0] & 15, Session: binary.BigEndian.Uint32(h[4:8])}
	n := int(binary.BigEndian.Uint16(h[2:4]))
	switch f.Type {
	case TOUData:
		if n > maxTOUData {
			return TOUFrame{}, ErrInvalidResponse
		}
		f.Data = make([]byte, n)
		_, err := io.ReadFull(rd, f.Data)
		return f, err
	case TOUSyn:
		var tail [8]byte
		_, err := io.ReadFull(rd, tail[:])
		return f, err
	case TOUAck:
		var tail [4]byte
		_, err := io.ReadFull(rd, tail[:])
		f.AckValue = binary.BigEndian.Uint32(tail[:])
		return f, err
	case TOUKeepalive, TOUService:
		return f, nil
	default:
		return TOUFrame{}, ErrInvalidResponse
	}
}

func writeAll(w io.Writer, data []byte) error {
	for len(data) > 0 {
		n, err := w.Write(data)
		if err != nil {
			return err
		}
		if n <= 0 || n > len(data) {
			return io.ErrShortWrite
		}
		data = data[n:]
	}
	return nil
}

func (r *TCPRelay) WriteFrame(kind byte, session, port uint32, data []byte) error {
	b, err := encodeTOU(kind, session, port, data)
	if err != nil {
		return err
	}
	if err = writeAll(r.conn, b); err != nil {
		// A partial TCP frame poisons stream alignment. Never retry it.
		_ = r.Close()
	}
	return err
}

func (r *TCPRelay) ReadFrame(deadline time.Time) (TOUFrame, error) {
	if err := r.conn.SetReadDeadline(deadline); err != nil {
		return TOUFrame{}, err
	}
	return decodeTOU(r.reader)
}

// Read one bind response, preserving any coalesced binary bytes in rd.
// Do not accept a non-200 response or unbounded/malformed header/body.
func readTCPBind(rd *bufio.Reader) error {
	budget := maxBindHeaders
	line := func() (string, error) {
		s, err := rd.ReadSlice('\n')
		budget -= len(s)
		if err != nil || budget < 0 {
			return "", ErrInvalidResponse
		}
		return strings.TrimRight(string(s), "\r\n"), nil
	}
	status, err := line()
	if err != nil {
		return err
	}
	if authorizationDenied([]byte(status)) {
		return ErrAuthenticationFailed
	}
	fields := strings.Fields(status)
	if len(fields) < 2 || !(strings.HasPrefix(fields[0], "HTTP/") || strings.HasPrefix(fields[0], "DHHTTP/") || strings.HasPrefix(fields[0], "DHP2P/")) {
		return ErrInvalidResponse
	}
	if fields[1] != "200" {
		return fmt.Errorf("TCP relay bind rejected")
	}
	length := 0
	seenLength := false
	for {
		s, err := line()
		if err != nil {
			return err
		}
		if s == "" {
			break
		}
		k, v, ok := strings.Cut(s, ":")
		if !ok {
			return ErrInvalidResponse
		}
		switch strings.ToLower(strings.TrimSpace(k)) {
		case "content-length":
			if seenLength {
				return ErrInvalidResponse
			}
			seenLength = true
			length, err = strconv.Atoi(strings.TrimSpace(v))
			if err != nil || length < 0 || length > maxBindBody {
				return ErrInvalidResponse
			}
		case "transfer-encoding":
			return ErrInvalidResponse
		}
	}
	_, err = io.CopyN(io.Discard, rd, int64(length))
	return err
}

func attachTCPRelay(address, token string, port uint32, timeout time.Duration) (*TCPRelay, error) {
	return attachTCPRelayProfile(address, token, port, timeout, ProfileSmartPSS)
}

func attachTCPRelayProfile(address, token string, port uint32, timeout time.Duration, profile string) (*TCPRelay, error) {
	if token == "" || len(token) > 4096 {
		return nil, ErrInvalidResponse
	}
	conn, err := net.DialTimeout("tcp", address, timeout)
	if err != nil {
		return nil, fmt.Errorf("TCP relay dial failed: %w", err)
	}
	r := &TCPRelay{conn: conn, reader: bufio.NewReaderSize(conn, maxBindHeaders)}
	success := false
	defer func() {
		if !success {
			_ = r.Close()
		}
	}()
	deadline := time.Now().Add(timeout)
	if err = conn.SetDeadline(deadline); err != nil {
		return nil, err
	}
	body, err := xml.Marshal(struct {
		XMLName xml.Name `xml:"body"`
		Token   string   `xml:"Token"`
	}{Token: token})
	if err != nil {
		return nil, ErrInvalidResponse
	}
	// Match the second motor's existing DHPOST/WSSE dialect. The DMSS NFPOST
	// profile is not assumed or emulated.
	var req string
	if profile == ProfileDMSS {
		cseq := int32(binary.BigEndian.Uint32(RandomBytes(4)))
		req = fmt.Sprintf("NFPOST /tcprelay/client-bind HTTP/1.1\r\nX-Version: 6.7.15\r\nX-Sversion: 1.1.0\r\nX-ToUType: Client/Dmss_Android\r\nCSeq: %d\r\n%sContent-Type: \r\nContent-Length: %d\r\n\r\n%s",
			cseq, generateDMSSAuth(), len(body), body)
	} else {
		req = fmt.Sprintf("DHPOST /tcprelay/client-bind HTTP/1.1\r\nCSeq: 1\r\nAuthorization: %s\r\nContent-Type: \r\nContent-Length: %d\r\n\r\n%s", generateAuth(), len(body), body)
	}
	if err = writeAll(conn, []byte(req)); err != nil {
		return nil, fmt.Errorf("TCP relay bind write: %w", err)
	}
	if err = readTCPBind(r.reader); err != nil {
		return nil, fmt.Errorf("TCP relay bind: %w", err)
	}
	var id [4]byte
	if _, err = rand.Read(id[:]); err != nil {
		return nil, err
	}
	r.initialSession = binary.BigEndian.Uint32(id[:])
	if r.initialSession == 0 {
		r.initialSession = 1
	}
	if err = r.WriteFrame(TOUSyn, r.initialSession, port, nil); err != nil {
		return nil, err
	}
	for {
		f, e := r.ReadFrame(deadline)
		if e != nil {
			return nil, fmt.Errorf("TCP relay SYN acknowledgement: %w", e)
		}
		if f.Type == TOUAck && f.Session == r.initialSession && f.AckValue == 0 {
			break
		}
		if f.Type != TOUKeepalive && f.Type != TOUService {
			return nil, ErrInvalidResponse
		}
	}
	if err = conn.SetDeadline(time.Time{}); err != nil {
		return nil, err
	}
	success = true
	return r, nil
}

func permitsTCPRelay(policy string) bool {
	for _, p := range strings.FieldsFunc(strings.ToLower(policy), func(r rune) bool {
		return r == ' ' || r == ',' || r == ';' || r == '|' || r == '\t' || r == '\n'
	}) {
		if p == "tcprelay" {
			return true
		}
	}
	return false
}

// Only a transport failure following a successful, authenticated channel
// grant may trigger TCP relay. Explicit denials are always terminal.
func canFallbackTCP(udpErr error, authenticated bool, response *Response) bool {
	return udpErr != nil && !errors.Is(udpErr, ErrAuthenticationFailed) &&
		authenticated && response != nil && response.Code == 200 &&
		permitsTCPRelay(response.Body["body/Policy"])
}

// Request a fresh dedicated agent only after authenticated P2P negotiation.
// No reuse of UDP tokens, no anonymous request, no retry after denial.
func requestTCPRelay(c *UDPClient, opts HandshakeOptions, key []byte, salt string, port uint32) (*TCPRelay, error) {
	if len(key) == 0 || salt == "" || opts.DeviceUsername == "" || opts.DevicePassword == "" {
		return nil, ErrAuthenticationFailed
	}
	host, cloudPort := MainServer, MainPort
	if c.profile == ProfileDMSS { host, cloudPort = DMSSMainServer, DMSSMainPort }
	if err := c.Connect(host, cloudPort); err != nil {
		return nil, err
	}
	return requestTCPRelayOnPeer(c, opts, key, salt, port)
}

func requestTCPRelayOnPeer(c *UDPClient, opts HandshakeOptions, key []byte, salt string, port uint32) (*TCPRelay, error) {
	if len(key) == 0 || salt == "" || opts.DeviceUsername == "" || opts.DevicePassword == "" {
		return nil, ErrAuthenticationFailed
	}
	// A prior asynchronous rejection from the same control server must
	// not be ignored simply because the UDP media peer had been selected.
	for {
		pending, ok := c.takePending(c.raddr)
		if !ok {
			break
		}
		if authorizationDenied(pending) {
			return nil, ErrAuthenticationFailed
		}
	}
	nonce := GetDeviceNonce()
	if c.profile == ProfileDMSS { nonce = int(int32(binary.BigEndian.Uint32(RandomBytes(4)))) }
	body := "<body>" + GetDeviceAuth(opts.DeviceUsername, key, nonce, salt, "") + "</body>"
	expectedSeq, err := c.RequestWithOptions(fmt.Sprintf("/device/%s/tcprelay-channel", opts.Serial), body, RequestOptions{})
	if err != nil { return nil, err }
	expected := c.formatCSeq(expectedSeq)
	deadline := time.Now().Add(opts.Timeout)
	for time.Now().Before(deadline) {
		raw, err := c.ReadRaw(time.Until(deadline))
		if err != nil {
			return nil, err
		}
		if authorizationDenied(raw) {
			return nil, ErrAuthenticationFailed
		}
		resp, err := ParseResponse(string(raw))
		if err != nil {
			continue
		}
		// A delayed UDP relay-channel response must not be mistaken for the
		// TCP agent grant. Fail closed if the grant cannot be correlated.
		var seq string
		for k, v := range resp.Headers {
			if strings.EqualFold(k, "CSeq") {
				seq = v
			}
		}
		if seq != expected {
			continue
		}
		if !strings.HasPrefix(resp.Version, "HTTP/") && !strings.HasPrefix(resp.Version, "DHP2P/") && !strings.HasPrefix(resp.Version, "DHHTTP/") {
			return nil, ErrInvalidResponse
		}
		if resp.Code == 100 {
			continue
		}
		if resp.Code != 200 {
			return nil, fmt.Errorf("TCP relay allocation status %d", resp.Code)
		}
		addr, token := resp.Body["body/Agent"], resp.Body["body/Token"]
		host, _, err := splitHostPort(addr)
		if err != nil || host == "" || token == "" {
			return nil, ErrInvalidResponse
		}
		return attachTCPRelayProfile(addr, token, port, opts.Timeout, c.profile)
	}
	return nil, ErrTimeout
}


// UnbindRelayAgent releases an allocated relay token on tunnel shutdown.
// It is best-effort and bounded; a missing response must never block teardown.
func UnbindRelayAgent(host string, port int, token, profile string) {
	if host == "" || port < 1 || port > 65535 || token == "" { return }
	if profile != ProfileDMSS { profile = ProfileSmartPSS }
	c, err := NewUDPClientPortProfile(time.Second, 0, profile)
	if err != nil { return }
	defer c.Close()
	if c.Connect(host, port) != nil { return }
	seq, err := c.RequestWithOptions("/relay/unbind/"+token, "", RequestOptions{})
	if err == nil { _, _ = c.ReadFinal(seq) }
}
