package main

// Android process adapter. The upstream RTSP proxy is reused; HTTP is passed
// through to the device's own CGI authentication without altering responses.
import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	"github.com/blackjid/dahua-p2p"
	"github.com/blackjid/dahua-p2p/dh"
)

const androidMaxStreams = 9 // RTSP streams plus HTTP and private control realms.

type androidConfig struct {
	VideoToken string
	DeviceAuthType int
	Serial             string
	Username           string
	Password           string
	Streams            int
	PreferredTransport string
	AppProfile string
}

type androidListener struct {
	net.Listener
	http bool
	private bool
}

func readAndroidConfig(input io.Reader) (androidConfig, error) {
	var cfg androidConfig
	err := json.NewDecoder(input).Decode(&cfg)
	if err != nil || strings.TrimSpace(cfg.Serial) == "" || strings.TrimSpace(cfg.Username) == "" ||
		cfg.Password == "" || cfg.DeviceAuthType < 0 || cfg.DeviceAuthType > 1 || !dh.ValidPreferredTransport(cfg.PreferredTransport) || (cfg.AppProfile != "" && cfg.AppProfile != dh.ProfileSmartPSS && cfg.AppProfile != dh.ProfileDMSS) || cfg.Streams < 1 || cfg.Streams > androidMaxStreams {
		return androidConfig{}, errors.New("invalid config")
	}
	return cfg, nil
}

func androidError(code string) int {
	fmt.Println("BK_ERROR " + code)
	return 1
}

// Only these fixed labels are allowed across the Android process boundary.
func androidHandshakeStage(stage string) bool {
	switch stage {
	case "CLOUD_PROBE", "DEVICE_LOOKUP", "DEVICE_PROBE", "DEVICE_INFO", "DEVICE_INFO_INCOMPLETE", "DEVICE_INFO_INVALID", "RELAY_LOOKUP", "RELAY_AGENT", "RELAY_START", "P2P_CHANNEL", "RELAY_CHANNEL", "UDP_MEDIA", "DIRECT_MEDIA", "TCP_RELAY":
		return true
	}
	return false
}

func androidHandshakeError(err error) string {
	switch {
	case errors.Is(err, dh.ErrProfileAuthorizationRejected):
		return "PROFILE_AUTHORIZATION_DENIED"
	case errors.Is(err, dh.ErrDeviceInfoUnavailable):
		return "DEVICE_INFO_UNAVAILABLE"
	case errors.Is(err, dh.ErrAuthenticationFailed):
		return "AUTHORIZATION_DENIED"
	case errors.Is(err, dh.ErrDeviceNotFound):
		return "DEVICE_NOT_FOUND"
	case errors.Is(err, dh.ErrInvalidResponse):
		return "INVALID_RESPONSE"
	case errors.Is(err, dh.ErrRelayJoinUnconfirmed):
		return "RELAY_JOIN_UNCONFIRMED"
	case errors.Is(err, dh.ErrTimeout):
		return "HANDSHAKE_TIMEOUT"
	}
	var dnsErr *net.DNSError
	if errors.As(err, &dnsErr) {
		return "DNS_FAILED"
	}
	var netErr net.Error
	if errors.As(err, &netErr) && netErr.Timeout() {
		return "HANDSHAKE_TIMEOUT"
	}
	return "HANDSHAKE_FAILED"
}

func runAndroid() int {
	// All process output is fixed, structured status; never print the upstream
	// request, device credential, response body, network address or raw error.
	log.SetOutput(io.Discard)
	cfg, err := readAndroidConfig(os.Stdin)
	if err != nil || !validVideoToken(cfg.VideoToken) {
		return androidError("INVALID_CONFIG")
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	var denied atomic.Bool

	// Android keeps stdin open for the lifetime of this child. EOF also
	// handles abrupt parent termination. Bound cleanup even during handshake.
	go func() {
		_, _ = io.Copy(io.Discard, os.Stdin)
		cancel()
	}()
	go func() {
		<-ctx.Done()
		time.Sleep(2 * time.Second)
		os.Exit(0)
	}()

	var listeners []androidListener
	var ports []string
	closeListeners := func() {
		for _, l := range listeners {
			_ = l.Close()
		}
	}
	defer closeListeners()
	for i := 0; i <= cfg.Streams; i++ {
		port := 1554 + i
		isHTTP := i == cfg.Streams
		if isHTTP {
			port = 18080
		}
		l, err := net.Listen("tcp4", "127.0.0.1:"+strconv.Itoa(port))
		if err != nil {
			return androidError("PORT_UNAVAILABLE")
		}
		listeners = append(listeners, androidListener{Listener:l,http:isHTTP})
		ports = append(ports, strconv.Itoa(port))
	}
	privateListener,err:=net.Listen("tcp4","127.0.0.1:13777")
	if err!=nil {return androidError("PORT_UNAVAILABLE")}
	listeners=append(listeners,androidListener{Listener:privateListener,private:true})
	ports=append(ports,"13777")
	videoListener, err := net.Listen("tcp4", "127.0.0.1:"+strconv.Itoa(videoPort))
	if err != nil { return androidError("PORT_UNAVAILABLE") }
	defer videoListener.Close()
	videoServer := &http.Server{Handler:videoHandler(cfg), ReadHeaderTimeout:5*time.Second, MaxHeaderBytes:16<<10,
		BaseContext:func(net.Listener) context.Context{return ctx}}
	defer videoServer.Close()
	ports=append(ports,strconv.Itoa(videoPort))
	fmt.Println("BK_PROGRESS HANDSHAKE")

	client, err := dahua.ConnectWithConfig(dahua.Config{
		Serial: cfg.Serial, Username: cfg.Username, Password: cfg.Password,
		Timeout: 6 * time.Second, MaxRealms: cfg.Streams + 2,
		RequireDeviceAuth:  cfg.DeviceAuthType == 1,
		ForceLegacyAuth:    cfg.DeviceAuthType == 0,
		PreferredTransport: cfg.PreferredTransport,
		AppProfile: cfg.AppProfile,
		Trace: func(format string, args ...any) {
			if format == "handshake stage %s" && len(args) == 1 {
				if stage, ok := args[0].(string); ok && androidHandshakeStage(stage) {
					fmt.Println("BK_STAGE " + stage)
				}
			}
			if format == "relay device join unconfirmed; waiting for retained session to expire" { fmt.Println("BK_PROGRESS RELAY_BUSY") }
			// The upstream health report contains numeric counters only.
			if strings.HasPrefix(format, "ptcp counters ") && len(args) == 8 {
				fmt.Printf("BK_HEALTH "+format+"\n", args...)
			}
		},
		Error: func(format string, _ ...any) {
			if format == "AUTHORIZATION_DENIED" { denied.Store(true);fmt.Println("BK_ERROR AUTHORIZATION_DENIED");cancel() }
			if strings.HasPrefix(format, "direct RTSP data path silent") || strings.HasPrefix(format, "direct P2P path silent") {
				fmt.Println("BK_PROGRESS FORCE_RELAY")
			}
			if strings.HasPrefix(format, "relay data path is zombie") {
				fmt.Println("BK_PROGRESS ALTERNATE_RELAY")
			}
			if strings.HasPrefix(format, "too many missed heartbeats") ||
				strings.HasPrefix(format, "device stopped consuming") ||
				strings.HasPrefix(format, "payload channel full") ||
				strings.HasPrefix(format, "too many read errors") {
				fmt.Println("BK_PROGRESS LINK_UNSTABLE")
			}
		},
	})
	if err != nil {
		return androidError(androidHandshakeError(err))
	}
	b := &bridge{
		client: client, cancel: cancel,
		slots:       make(chan struct{}, cfg.Streams+2),
		connections: make(map[net.Conn]struct{}),
	}
	defer b.shutdown()
	client.SetOnClose(cancel)
	if ctx.Err() != nil {
		return androidError("TUNNEL_CLOSED")
	}

	fmt.Println("BK_PROFILE " + client.Profile())
	fmt.Printf("BK_ROUTE %s %d\n", client.Transport(), client.RTSPPort())
	go func(){ if err:=videoServer.Serve(videoListener); err!=nil && !errors.Is(err,http.ErrServerClosed) {cancel()} }()
	fmt.Println("BK_READY " + strings.Join(ports, ","))
	go func() { <-ctx.Done(); _ = videoServer.Close(); closeListeners() }()
	var wg sync.WaitGroup
	for _, listener := range listeners {
		wg.Add(1)
		go func(l androidListener) {
			defer wg.Done()
			defer cancel()
			serveAndroid(ctx, b, l)
		}(listener)
	}
	wg.Wait()
	if denied.Load() {return androidError("AUTHORIZATION_DENIED")}
	return androidError("TUNNEL_CLOSED")
}

func serveAndroid(ctx context.Context, b *bridge, listener androidListener) {
	for {
		conn, err := listener.Accept()
		if err != nil {
			return
		}
		select {
		case b.slots <- struct{}{}:
			b.track(conn)
			b.wg.Add(1)
			go func() {
				defer func() {
					_ = conn.Close()
					b.untrack(conn)
					<-b.slots
					b.wg.Done()
				}()
				if listener.http {
					handleAndroidControl(ctx, b, conn,b.client.HTTPPort())
				} else if listener.private {
					handleAndroidControl(ctx,b,conn,b.client.PrivPort())
				} else {
					handleAndroidRTSP(ctx, b, conn)
				}
			}()
		default:
			_ = conn.Close()
		}
	}
}

func handleAndroidControl(ctx context.Context, b *bridge, local net.Conn, remotePort uint32) {
	// Serialize realm establishment with upstream RTSP negotiation. The
	// original HTTP request (including Digest Authorization) is unchanged.
	lockCtx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()
	if b.client.LockNegotiate(lockCtx) != nil {
		return
	}
	b.client.WaitSettle()
	remote, err := b.client.Dial(remotePort)
	b.client.DoneNegotiate()
	b.client.UnlockNegotiate()
	if err != nil {
		if b.client.IsClosed() || b.client.IsRetired() {
			b.cancel()
		}
		return
	}
	defer remote.Close()
	deadline := time.Now().Add(30 * time.Second)
	_ = local.SetDeadline(deadline)
	_ = remote.SetDeadline(deadline)
	_ = copyBoth(local, local, remote, remote)
}

// Validate the initial RTSP request then transport the original byte stream.
// Subsequent Digest challenges go back to the actual player unchanged.
func handleAndroidRTSP(ctx context.Context,b *bridge,local net.Conn) {
    progress := func(stage string) {
        if addr,ok:=local.LocalAddr().(*net.TCPAddr); ok && addr.Port>=1554 && addr.Port<1554+androidMaxStreams {
            fmt.Printf("BK_RTSP %d %s\n",addr.Port,stage)
        }
    }
    _=local.SetReadDeadline(time.Now().Add(initialRequestTimeout))
    reader:=bufio.NewReaderSize(local,maxRTSPHeaderBytes)
    var first bytes.Buffer
    line,err:=copyRTSPMessage(&first,reader)
    if err!=nil || !validRTSPRequest(line) {progress("REQUEST_INVALID");return}
    _=local.SetReadDeadline(time.Time{})
    progress("BIND_PENDING")
    remote,finish,err:=b.openRealm(ctx)
    if err!=nil {
        progress("BIND_FAILED")
        if b.client.IsClosed() || b.client.IsRetired() {b.cancel()}
        return
    }
    defer remote.Close()
    // BIND is serialized until confirmed; RTSP negotiation is not.
    finish()
    fmt.Println("BK_PROGRESS RTSP_BOUND")
    progress("BOUND")
    _=forwardAndroidRTSP(local,reader,remote,first.Bytes(),progress)
}

func forwardAndroidRTSP(local net.Conn,reader io.Reader,remote net.Conn,first []byte,progress ...func(string)) error {
    notify := func(stage string) { if len(progress)>0 && progress[0]!=nil {progress[0](stage)} }
    if err:=writeAll(remote,first);err!=nil{notify("REQUEST_FAILED");return err}
    fmt.Println("BK_PROGRESS RTSP_REQUEST_QUEUED")
    notify("REQUEST_QUEUED")
    return copyBoth(local,reader,remote,&firstRTSPRead{Reader:remote,progress:notify})
}

type firstRTSPRead struct {io.Reader; printed bool; progress func(string)}
func (r *firstRTSPRead) Read(p []byte)(int,error){
    n,err:=r.Reader.Read(p)
    if n>0 && !r.printed {r.printed=true;fmt.Println("BK_PROGRESS RTSP_RESPONSE_BYTES");if r.progress!=nil {r.progress("RESPONSE_BYTES")}}
    return n,err
}
