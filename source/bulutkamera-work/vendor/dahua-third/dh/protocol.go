// Package dh implements the Dahua P2P protocol for camera connectivity.
package dh

import (
	cryptorand "crypto/rand"
	"crypto/sha1"
	"encoding/base64"
	"encoding/binary"
	"encoding/xml"
	"errors"
	"fmt"
	"net"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

// Constants for the Dahua P2P service
const (
	MainServer = "www.easy4ipcloud.com"
	MainPort   = 8800

	// Authentication credentials (public API credentials)
	Username = "cba1b29e32cb17aa46b8ff9e73c7f40b"
	UserKey  = "996103384cdf19179e19243e959bbf8b"

	// DefaultTimeout bounds each request/response exchange with the cloud.
	DefaultTimeout = 10 * time.Second
)

// Errors
var (
	ErrDeviceNotFound       = errors.New("device not found")
	ErrAuthenticationFailed = errors.New("authentication failed")
	ErrProfileAuthorizationRejected = errors.New("cloud application profile authorization rejected")
	ErrDeviceInfoUnavailable = errors.New("device authentication information unavailable")
	ErrTimeout              = errors.New("connection timeout")
	ErrInvalidResponse      = errors.New("invalid response from server")
)

// Response represents a parsed DH HTTP response
type Response struct {
	Version string
	Code    int
	Status  string
	Headers map[string]string
	Body    map[string]string // Flattened XML body
}

// XMLBody is used for parsing the XML body
type XMLBody struct {
	XMLName xml.Name
	Content string `xml:",innerxml"`
}

// parseXMLBody parses XML body into a flattened map with paths as keys
func parseXMLBody(xmlStr string) map[string]string {
	result := make(map[string]string)

	decoder := xml.NewDecoder(strings.NewReader(xmlStr))
	var stack []string

	for {
		token, err := decoder.Token()
		if err != nil {
			break
		}

		switch t := token.(type) {
		case xml.StartElement:
			stack = append(stack, t.Name.Local)
		case xml.EndElement:
			if len(stack) > 0 {
				stack = stack[:len(stack)-1]
			}
		case xml.CharData:
			text := strings.TrimSpace(string(t))
			if text != "" && len(stack) > 0 {
				key := strings.Join(stack, "/")
				result[key] = text
			}
		}
	}

	return result
}

// ParseResponse parses a DH HTTP response.
// Accepts both CRLF and LF line endings, since servers occasionally omit CR.
func ParseResponse(data string) (*Response, error) {
	// Normalize to CRLF so header/body separator handling is uniform.
	normalized := strings.ReplaceAll(strings.ReplaceAll(data, "\r\n", "\n"), "\n", "\r\n")
	parts := strings.SplitN(normalized, "\r\n\r\n", 2)
	if len(parts) < 2 {
		return nil, ErrInvalidResponse
	}

	head := parts[0]
	body := parts[1]

	lines := strings.Split(head, "\r\n")
	if len(lines) < 1 {
		return nil, ErrInvalidResponse
	}

	// Parse status line
	statusParts := strings.SplitN(lines[0], " ", 3)
	if len(statusParts) < 3 {
		return nil, ErrInvalidResponse
	}

	code, err := strconv.Atoi(statusParts[1])
	if err != nil {
		return nil, ErrInvalidResponse
	}

	// Parse headers
	headers := make(map[string]string)
	for _, line := range lines[1:] {
		if idx := strings.Index(line, ":"); idx > 0 {
			headers[strings.TrimSpace(line[:idx])] = strings.TrimSpace(line[idx+1:])
		}
	}

	// Parse XML body if present
	var bodyMap map[string]string
	if strings.TrimSpace(body) != "" {
		bodyMap = parseXMLBody(body)
	}

	return &Response{
		Version: statusParts[0],
		Code:    code,
		Status:  statusParts[2],
		Headers: headers,
		Body:    bodyMap,
	}, nil
}

// UDPClient wraps a UDP connection with DH protocol methods
type UDPClient struct {
	profile string
	conn    *net.UDPConn
	laddr   *net.UDPAddr
	raddr   *net.UDPAddr
	timeout time.Duration
	cseq    uint32

	// A single Dahua UDP socket talks to several cloud peers during one
	// handshake. Keep datagrams from non-current peers so switching raddr
	// cannot silently discard an asynchronous channel/agent response.
	pendingMu    sync.Mutex
	pending      map[string][][]byte
	pendingCount int

	// Last request metadata allows one safe WSSE retry after a 401/403
	// teaches us the cloud server's clock. Device-authenticated bodies are
	// deliberately never replayed because their nonce/HMAC must be rebuilt.
	lastRequestPath    string
	lastRequestBody    string
	lastRequestOptions RequestOptions
}

const maxPendingPeerDatagrams = 64

func (c *UDPClient) queuePending(addr *net.UDPAddr, data []byte) {
	if addr == nil || len(data) == 0 {
		return
	}
	c.pendingMu.Lock()
	defer c.pendingMu.Unlock()
	if c.pendingCount >= maxPendingPeerDatagrams {
		return
	}
	if c.pending == nil {
		c.pending = make(map[string][][]byte)
	}
	key := addr.String()
	c.pending[key] = append(c.pending[key], append([]byte(nil), data...))
	c.pendingCount++
}

func (c *UDPClient) takePending(addr *net.UDPAddr) ([]byte, bool) {
	if addr == nil {
		return nil, false
	}
	c.pendingMu.Lock()
	defer c.pendingMu.Unlock()
	key := addr.String()
	queue := c.pending[key]
	if len(queue) == 0 {
		return nil, false
	}
	data := queue[0]
	if len(queue) == 1 {
		delete(c.pending, key)
	} else {
		c.pending[key] = queue[1:]
	}
	c.pendingCount--
	return data, true
}

// NewUDPClient creates a new UDP client on a random port.
func NewUDPClient(timeout time.Duration) (*UDPClient, error) {
	return NewUDPClientPort(timeout, 0)
}

// NewUDPClientPort creates a new UDP client on a specific local port.
// Pass 0 for a random ephemeral port.
func NewUDPClientPort(timeout time.Duration, localPort int) (*UDPClient, error) { return NewUDPClientPortProfile(timeout, localPort, ProfileSmartPSS) }

func NewUDPClientPortProfile(timeout time.Duration, localPort int, profile string) (*UDPClient, error) {
	if profile != ProfileSmartPSS && profile != ProfileDMSS { return nil, ErrInvalidResponse }
	laddr, err := net.ResolveUDPAddr("udp", fmt.Sprintf("0.0.0.0:%d", localPort))
	if err != nil {
		return nil, err
	}

	conn, err := net.ListenUDP("udp", laddr)
	if err != nil {
		return nil, err
	}

	return &UDPClient{
		profile: profile,
		conn:    conn,
		laddr:   conn.LocalAddr().(*net.UDPAddr),
		timeout: timeout,
	}, nil
}

// LocalPort returns the local UDP port
func (c *UDPClient) LocalPort() int {
	return c.laddr.Port
}

// LocalIPFor returns the interface address selected by the OS for traffic to
// the relay agent. The UDP probe sends no payload and does not alter c's socket.
func (c *UDPClient) LocalIPFor(host string, port int) (string, error) {
	remote, err := net.ResolveUDPAddr("udp4", net.JoinHostPort(host, strconv.Itoa(port)))
	if err != nil { return "", err }
	probe, err := net.DialUDP("udp4", nil, remote)
	if err != nil { return "", err }
	defer probe.Close()
	local, ok := probe.LocalAddr().(*net.UDPAddr)
	if !ok || local.IP == nil || local.IP.To4() == nil { return "", ErrInvalidResponse }
	return local.IP.To4().String(), nil
}

// Connect sets the remote address
func (c *UDPClient) Connect(host string, port int) error {
	raddr, err := net.ResolveUDPAddr("udp", net.JoinHostPort(host, strconv.Itoa(port)))
	if err != nil {
		return err
	}
	c.raddr = raddr
	return nil
}

// Close closes the UDP connection
func (c *UDPClient) Close() error {
	return c.conn.Close()
}

// Send sends raw data to the remote address
func (c *UDPClient) Send(data []byte) error {
	if c.raddr == nil {
		return errors.New("not connected")
	}
	_, err := c.conn.WriteToUDP(data, c.raddr)
	return err
}

// SendTo sends raw data to a specific address without changing the default raddr.
func (c *UDPClient) SendTo(data []byte, addr *net.UDPAddr) error {
	_, err := c.conn.WriteToUDP(data, addr)
	return err
}

// SetWriteDeadline sets the deadline for writes on the UDP socket.
func (c *UDPClient) SetWriteDeadline(t time.Time) error {
	return c.conn.SetWriteDeadline(t)
}

// RecvFrom receives data with timeout and returns the source address.
func (c *UDPClient) RecvFrom(timeout time.Duration) ([]byte, *net.UDPAddr, error) {
	if timeout > 0 {
		if err := c.conn.SetReadDeadline(time.Now().Add(timeout)); err != nil {
			return nil, nil, err
		}
		defer func() { _ = c.conn.SetReadDeadline(time.Time{}) }()
	}
	buf := make([]byte, 65535)
	n, addr, err := c.conn.ReadFromUDP(buf)
	if err != nil {
		return nil, nil, err
	}
	return buf[:n], addr, nil
}

// Recv receives data from the current peer. Datagrams from other peers
// are queued by source address and returned if Connect later selects them.
func (c *UDPClient) Recv(timeout time.Duration) ([]byte, error) {
	if c.raddr == nil {
		return nil, errors.New("not connected")
	}
	if data, ok := c.takePending(c.raddr); ok {
		return data, nil
	}
	if timeout > 0 {
		if err := c.conn.SetReadDeadline(time.Now().Add(timeout)); err != nil {
			return nil, err
		}
		defer func() { _ = c.conn.SetReadDeadline(time.Time{}) }()
	}

	buf := make([]byte, 65535)
	for {
		n, addr, err := c.conn.ReadFromUDP(buf)
		if err != nil {
			return nil, err
		}
		if sameUDPAddr(addr, c.raddr) {
			return buf[:n], nil
		}
		// Keep the datagram for a later Connect() to this peer. The queue is
		// bounded so unsolicited UDP traffic cannot grow memory indefinitely.
		c.queuePending(addr, buf[:n])
	}
}

func sameUDPAddr(a, b *net.UDPAddr) bool {
	return a != nil && b != nil && a.Port == b.Port && a.IP.Equal(b.IP)
}

// generateAuth generates WSSE authentication header.
// The nonce must be unpredictable to prevent replay of the signed digest,
// so it's drawn from crypto/rand rather than math/rand.
func generateAuth() string {
	nonceBytes := RandomBytes(4)
	nonce := binary.BigEndian.Uint32(nonceBytes)
	currDate := nowAdjusted().UTC().Format("2006-01-02T15:04:05Z")

	// Generate password digest: SHA1(nonce + date + "DHP2P:" + username + ":" + userkey)
	pwd := fmt.Sprintf("%d%sDHP2P:%s:%s", nonce, currDate, Username, UserKey)
	hasher := sha1.New()
	hasher.Write([]byte(pwd))
	digest := base64.StdEncoding.EncodeToString(hasher.Sum(nil))

	return fmt.Sprintf("WSSE profile=\"UsernameToken\"\r\nX-WSSE: UsernameToken Username=\"%s\", PasswordDigest=\"%s\", Nonce=\"%d\", Created=\"%s\"",
		Username, digest, nonce, currDate)
}

type RequestOptions struct { Warmup bool; PCSRequestID string; Method string; Sequence uint32; ReuseSequence bool }

func (c *UDPClient) Request(path string, body string) error {
	_, err := c.RequestWithOptions(path, body, RequestOptions{})
	return err
}

func (c *UDPClient) RequestWithOptions(path, body string, options RequestOptions) (uint32, error) {
	c.lastRequestPath, c.lastRequestBody, c.lastRequestOptions = path, body, options
	if c.profile != ProfileDMSS {
		if options.ReuseSequence {
			c.cseq = options.Sequence
		} else {
			c.cseq++
		}
		method := options.Method
		if method == "" { method = "DHGET"; if body != "" { method = "DHPOST" } }
		req := fmt.Sprintf("%s %s HTTP/1.1\r\nCSeq: %d\r\nAuthorization: %s\r\n\r\n%s", method, path, c.cseq, generateAuth(), body)
		return c.cseq, c.Send([]byte(req))
	}
	if options.ReuseSequence { c.cseq = options.Sequence } else { c.cseq = uint32(int32(binary.BigEndian.Uint32(RandomBytes(4)))) }
	method := options.Method
	if method == "" { method = "NFGET"; if body != "" { method = "NFPOST" } }
	var b strings.Builder
	b.WriteString(fmt.Sprintf("%s %s HTTP/1.1\r\n", method, path))
	if !options.Warmup { b.WriteString("X-Version: 6.7.15\r\nX-Sversion: 1.1.0\r\n") }
	if options.PCSRequestID != "" { b.WriteString("x-pcs-request-id: "+options.PCSRequestID+"\r\n") }
	b.WriteString("X-ToUType: Client/Dmss_Android\r\n")
	b.WriteString(fmt.Sprintf("CSeq: %d\r\n", int32(c.cseq)))
	if !options.Warmup { b.WriteString(generateDMSSAuth()) }
	if body != "" { b.WriteString(fmt.Sprintf("Content-Type: \r\nContent-Length: %d\r\n", len(body))) }
	b.WriteString("\r\n"); b.WriteString(body)
	return c.cseq, c.Send([]byte(b.String()))
}

// Read reads and parses a DH HTTP response
func (c *UDPClient) Read() (*Response, error) {
	data, err := c.Recv(c.timeout)
	if err != nil {
		return nil, err
	}
	return checkedResponse(data)
}

// ReadFinal waits for a final response to the selected request. The channel
// response may arrive after other requests on the same UDP socket, so callers
// pass its original sequence number rather than the most recent one.
func (c *UDPClient) ReadFinal(expected uint32) (*Response, error) {
	deadline := time.Now().Add(c.timeout)
	retriedAfterClockSync := false
	for {
		remaining := time.Until(deadline)
		if remaining <= 0 {
			return nil, ErrTimeout
		}
		data, err := c.Recv(remaining)
		if err != nil {
			if transportTimeout(err) { return nil, fmt.Errorf("UDP response timeout: %w", ErrTimeout) }
			return nil, err
		}
		if authorizationDenied(data) {
			clockUpdated := updateServerTimeFromResponse(data)
			if clockUpdated && !retriedAfterClockSync && c.lastRequestBody == "" && c.lastRequestPath != "" {
				opts := c.lastRequestOptions
				if c.profile == ProfileDMSS {
					opts.Sequence, opts.ReuseSequence = expected, true
				}
				seq, sendErr := c.RequestWithOptions(c.lastRequestPath, "", opts)
				if sendErr != nil {
					return nil, sendErr
				}
				expected = seq
				retriedAfterClockSync = true
				deadline = time.Now().Add(c.timeout)
				continue
			}
			return nil, ErrAuthenticationFailed
		}
		r, err := ParseResponse(string(data))
		if err != nil {
			return nil, err
		}
		updateServerTimeFromResponse(data)
		if !strings.HasPrefix(r.Version, "HTTP/") && !strings.HasPrefix(r.Version, "DHP2P/") && !strings.HasPrefix(r.Version, "DHHTTP/") {
			return nil, ErrInvalidResponse
		}
		for k, value := range r.Headers {
			if strings.EqualFold(k, "CSeq") && value != c.formatCSeq(expected) {
				r = nil
				break
			}
		}
		if r == nil || r.Code >= 100 && r.Code < 200 {
			continue
		}
		return checkedResponse(data)
	}
}

// updateServerTimeFromResponse reads ServerTime from a response header or XML body.
func updateServerTimeFromResponse(data []byte) bool {
	response, err := ParseResponse(string(data))
	if err != nil || response == nil {
		return false
	}
	for key, value := range response.Headers {
		if strings.EqualFold(strings.TrimSpace(key), "ServerTime") {
			return updateServerTime(value)
		}
	}
	for key, value := range response.Body {
		leaf := key
		if i := strings.LastIndex(leaf, "/"); i >= 0 {
			leaf = leaf[i+1:]
		}
		if strings.EqualFold(leaf, "ServerTime") {
			return updateServerTime(value)
		}
	}
	return false
}

func updateServerTime(value string) bool {
	value = strings.TrimSpace(value)
	if value == "" {
		return false
	}
	var serverTime time.Time
	var err error
	for _, layout := range []string{"2006-01-02T15:04:05", time.RFC3339, "2006-01-02 15:04:05"} {
		if layout == "2006-01-02T15:04:05" || layout == "2006-01-02 15:04:05" {
			serverTime, err = time.ParseInLocation(layout, value, time.Local)
		} else {
			serverTime, err = time.Parse(layout, value)
		}
		if err == nil {
			break
		}
	}
	if err != nil {
		return false
	}
	serverTimeOffset.Store(int64(time.Since(serverTime).Round(time.Second) / time.Second))
	return true
}

func nowAdjusted() time.Time {
	return time.Now().Add(-time.Duration(serverTimeOffset.Load()) * time.Second)
}

var serverTimeOffset atomic.Int64

func (c *UDPClient) formatCSeq(value uint32) string {
	if c.profile == ProfileDMSS { return strconv.FormatInt(int64(int32(value)), 10) }
	return strconv.FormatUint(uint64(value), 10)
}

// readRelayAck requires the device/agent's terminal acknowledgement, not just
// an intermediate dispatch response. Main-server denials queued while waiting
// for the agent are also terminal. No media is opened on a provisional reply.
func (c *UDPClient) readRelayAck(expected uint32, control *net.UDPAddr) error {
	deadline := time.Now().Add(c.timeout)
	for {
		for !sameUDPAddr(control, c.raddr) {
			data, ok := c.takePending(control)
			if !ok {
				break
			}
			if authorizationDenied(data) {
				return ErrAuthenticationFailed
			}
		}
		remaining := time.Until(deadline)
		if remaining <= 0 {
			return ErrTimeout
		}
		var data []byte
		var peer *net.UDPAddr
		if queued, ok := c.takePending(c.raddr); ok {
			data, peer = queued, c.raddr
		} else {
			var err error
			data, peer, err = c.RecvFrom(remaining)
			if err != nil {
				if transportTimeout(err) { return ErrTimeout }
				return err
			}
		}
		if !sameUDPAddr(peer, c.raddr) && !sameUDPAddr(peer, control) {
			c.queuePending(peer, data)
			continue
		}
		if authorizationDenied(data) {
			return ErrAuthenticationFailed
		}
		// The final relay acknowledgement is from the selected agent.
		if !sameUDPAddr(peer, c.raddr) {
			continue
		}
		r, err := ParseResponse(string(data))
		if err != nil {
			continue
		}
		if !strings.HasPrefix(r.Version, "HTTP/") && !strings.HasPrefix(r.Version, "DHP2P/") && !strings.HasPrefix(r.Version, "DHHTTP/") {
			continue
		}
		match := true
		for k, value := range r.Headers {
			if strings.EqualFold(k, "CSeq") && value != "0" && value != c.formatCSeq(expected) {
				match = false
			}
		}
		if !match || r.Code >= 100 && r.Code < 200 {
			continue
		}
		if r.Code != 200 {
			return fmt.Errorf("relay acknowledgement HTTP %d", r.Code)
		}
		return nil
	}
}

// Authorization rejection cannot be interpreted as a missing field or timeout.
func checkedResponse(data []byte) (*Response, error) {
	if authorizationDenied(data) {
		return nil, ErrAuthenticationFailed
	}
	response, err := ParseResponse(string(data))
	if err != nil {
		return nil, err
	}
	if response.Code != 100 && (response.Code < 200 || response.Code >= 300) {
		return nil, fmt.Errorf("cloud HTTP %d", response.Code)
	}
	return response, nil
}

func authorizationDenied(data []byte) bool {
	line, _, _ := strings.Cut(string(data), "\n")
	fields := strings.Fields(line)
	return len(fields) >= 2 && (strings.HasPrefix(fields[0], "HTTP/") || strings.HasPrefix(fields[0], "DHP2P/") || strings.HasPrefix(fields[0], "DHHTTP/")) && (fields[1] == "401" || fields[1] == "403")
}

// ReadRaw reads raw data
func (c *UDPClient) ReadRaw(timeout time.Duration) ([]byte, error) {
	data, err := c.Recv(timeout)
	if err == nil && authorizationDenied(data) {
		return nil, ErrAuthenticationFailed
	}
	return data, err
}

// splitHostPort validates a host:port address received from the P2P service.
func splitHostPort(address string) (string, int, error) {
	host, rawPort, err := net.SplitHostPort(address)
	if err != nil {
		return "", 0, ErrInvalidResponse
	}
	port, err := strconv.Atoi(rawPort)
	if err != nil || port < 1 || port > 65535 {
		return "", 0, ErrInvalidResponse
	}
	return host, port, nil
}

// ipToBytes converts an IPv4 host:port to bytes with inversion.
func ipToBytes(address string) ([]byte, error) {
	host, port, err := splitHostPort(address)
	if err != nil {
		return nil, err
	}
	ip := net.ParseIP(host).To4()
	if ip == nil {
		return nil, ErrInvalidResponse
	}

	result := make([]byte, 6)
	result[0] = byte(port >> 8)
	result[1] = byte(port)
	result[2] = ip[0]
	result[3] = ip[1]
	result[4] = ip[2]
	result[5] = ip[3]

	// Invert all bytes
	for i := range result {
		result[i] = ^result[i]
	}

	return result, nil
}

// RandomBytes generates cryptographically random bytes for protocol nonces
// and IDs that feed into HMAC authentication. crypto/rand.Read on current
// platforms does not fail in practice; we panic on error because a broken
// RNG indicates a fundamentally unhealthy system.
func RandomBytes(n int) []byte {
	b := make([]byte, n)
	if _, err := cryptorand.Read(b); err != nil {
		panic(fmt.Errorf("crypto/rand failed: %w", err))
	}
	return b
}

// formatIdentify formats the identify bytes as fixed-width hex ("00 ff 1a 05")
// so the device sees consistent field widths regardless of byte value.
func formatIdentify(id []byte) string {
	parts := make([]string, len(id))
	for i, b := range id {
		parts[i] = fmt.Sprintf("%02x", b)
	}
	return strings.Join(parts, " ")
}


// PathInterfaceMTU returns the MTU of the local interface selected for the
// authorized peer. This is not a claim that every hop shares that MTU.
func (c *UDPClient) PathInterfaceMTU() int {
    if c.raddr == nil { return 0 }
    ip, err := c.LocalIPFor(c.raddr.IP.String(), c.raddr.Port)
    if err != nil { return 0 }
    selected := net.ParseIP(ip)
    interfaces, err := net.Interfaces()
    if err != nil { return 0 }
    for _, iface := range interfaces {
        addresses, err := iface.Addrs()
        if err != nil { continue }
        for _, address := range addresses {
            if network, ok := address.(*net.IPNet); ok && network.IP.Equal(selected) { return iface.MTU }
        }
    }
    return 0
}
