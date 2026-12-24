package dh

import (
	"errors"
	"fmt"
	"net"
	"strconv"
	"strings"
	"time"

	"github.com/blackjid/dahua-p2p/ptcp"
)

// DirectRecovery is the STUN material needed to re-open a direct NAT path.
type DirectRecovery struct {
	Packet     []byte
	LocalAddr  *net.UDPAddr
	PublicAddr *net.UDPAddr
}

// HandshakeResult contains the result of a successful P2P handshake
type HandshakeResult struct {
	RePunch   *DirectRecovery
	Client    *UDPClient
	TCPRelay  *TCPRelay
	Session   *ptcp.Session
	RTSPPort  uint32
	Transport string // direct, udp, or tcp
	Profile string // smartpss or dmss
	RelayAgentHost string
	RelayAgentPort int
	RelayToken string
}

// HandshakeOptions contains options for the P2P handshake
type HandshakeOptions struct {
	DirectRecovery     *DirectRecovery
	Serial             string
	Timeout            time.Duration
	PreferredTransport string // empty = normal discovery
	AppProfile string // smartpss or dmss cloud identity

	// Device authentication credentials (required for devices with per-device randsalt)
	DeviceUsername    string
	DevicePassword    string
	RequireDeviceAuth bool
	ForceLegacyAuth bool // Explicitly use the legacy Type-0 channel body.

	// P2PPort is the local UDP port for the device connection.
	// Use a fixed port with k8s hostPort to bypass pod-level NAT.
	// 0 means random ephemeral port (default).
	P2PPort int

	// Trace reports handshake progress. This package owns no logger, so the
	// caller wires it to one; while nil, nothing is formatted. Failures are
	// reported through the returned error, not here.
	Trace func(format string, v ...any)
}

// trace is the nil-safe accessor for the caller's Trace hook.
func (o HandshakeOptions) trace(format string, v ...any) {
	if o.Trace != nil {
		o.Trace(format, v...)
	}
}

// usesDeviceAuth preserves automatic Type-1 behavior unless Type-0 is explicitly selected.
func usesDeviceAuth(opts HandshakeOptions, randsalt string) bool {
	return !opts.ForceLegacyAuth && opts.DeviceUsername != "" && opts.DevicePassword != "" && randsalt != ""
}

// ValidPreferredTransport accepts only predefined path hints, never endpoints.
func ValidPreferredTransport(value string) bool {
	switch value {
	case "", "direct", "udp", "tcp":
		return true
	}
	return false
}

// Handshake performs the full P2P handshake and returns a socket with an
// established PTCP or TOU session to the device or its authorized relay agent.
//
// Direct PTCP is preferred, followed by UDP relay and (only when the
// authenticated channel advertises it) a dedicated TCP relay.
//
// All UDP sockets opened here are closed on any error path via the deferred
// cleanup below. On success deviceClient is nilled out so the defer leaves the
// caller's socket alone.
func handshakeSmartPSS(opts HandshakeOptions) (result *HandshakeResult, err error) {
	if !ValidPreferredTransport(opts.PreferredTransport) {
		return nil, ErrInvalidResponse
	}
	if opts.Timeout == 0 {
		opts.Timeout = DefaultTimeout
	}

	stage := func(name string) { opts.trace("handshake stage %s", name) }
	stage("CLOUD_PROBE")
	var mainClient, deviceClient *UDPClient
	defer func() {
		if err == nil {
			return
		}
		if mainClient != nil {
			mainClient.Close()
		}
		if deviceClient != nil {
			deviceClient.Close()
		}
	}()

	// Step 1: Connect to main server and get P2P server info
	mainClient, err = NewUDPClientPort(opts.Timeout, opts.P2PPort)
	if err != nil {
		return nil, fmt.Errorf("failed to create main client: %w", err)
	}

	if err = mainClient.Connect(MainServer, MainPort); err != nil {
		return nil, fmt.Errorf("failed to connect to main server: %w", err)
	}

	opts.trace("connected to main server %s:%d", MainServer, MainPort)

	// Probe P2P server
	if err = mainClient.Request("/probe/p2psrv", ""); err != nil {
		return nil, fmt.Errorf("failed to probe p2psrv: %w", err)
	}
	if _, err = mainClient.ReadFinal(mainClient.cseq); err != nil {
		if errors.Is(err, ErrAuthenticationFailed) { return nil, fmt.Errorf("SmartPSS cloud probe rejected: %w", ErrProfileAuthorizationRejected) }
		return nil, fmt.Errorf("failed to read probe response: %w", err)
	}

	stage("DEVICE_LOOKUP")
	// Get P2P server for device
	if err = mainClient.Request(fmt.Sprintf("/online/p2psrv/%s", opts.Serial), ""); err != nil {
		return nil, fmt.Errorf("failed to get p2psrv: %w", err)
	}
	p2pResp, err := mainClient.ReadFinal(mainClient.cseq)
	if err != nil {
		if strings.Contains(err.Error(), "cloud HTTP 404") { return nil, ErrDeviceNotFound }
		if errors.Is(err, ErrAuthenticationFailed) { return nil, fmt.Errorf("SmartPSS device lookup rejected: %w", ErrProfileAuthorizationRejected) }
		return nil, fmt.Errorf("failed to read p2psrv response: %w", err)
	}

	p2psrv, ok := p2pResp.Body["body/US"]
	if !ok {
		err = ErrDeviceNotFound
		return nil, err
	}

	opts.trace("P2P server %s", p2psrv)

	// Step 2: Connect to P2P server and probe device
	p2pHost, p2pPort, err := splitHostPort(p2psrv)
	if err != nil {
		return nil, fmt.Errorf("invalid P2P server address %q: %w", p2psrv, err)
	}

	if err = mainClient.Connect(p2pHost, p2pPort); err != nil {
		return nil, fmt.Errorf("failed to connect to p2p server: %w", err)
	}

	stage("DEVICE_PROBE")
	// Probe device
	if err = mainClient.Request(fmt.Sprintf("/probe/device/%s", opts.Serial), ""); err != nil {
		return nil, fmt.Errorf("failed to probe device: %w", err)
	}
	if _, err = mainClient.ReadFinal(mainClient.cseq); err != nil {
		if errors.Is(err, ErrAuthenticationFailed) { return nil, fmt.Errorf("SmartPSS device probe rejected: %w", ErrProfileAuthorizationRejected) }
		return nil, fmt.Errorf("failed to read device probe response: %w", err)
	}

	stage("DEVICE_INFO")
	// Query device info to get randsalt
	if err = mainClient.Request(fmt.Sprintf("/info/device/%s", opts.Serial), ""); err != nil {
		return nil, fmt.Errorf("failed to request device info: %w", err)
	}
	infoResp, err := mainClient.ReadFinal(mainClient.cseq)
	if err != nil {
		if errors.Is(err, ErrAuthenticationFailed) { return nil, fmt.Errorf("SmartPSS device info rejected: %w", ErrProfileAuthorizationRejected) }
		return nil, fmt.Errorf("failed to read device info response: %w", err)
	}

	rtspPort := uint32(554)
	var randsalt string
	if infoField, ok := infoResp.Body["body/Info"]; ok && infoField != "" {
		deviceInfo, decErr := DecryptDeviceInfo(infoField)
		if decErr != nil {
			opts.trace("could not decrypt device info: %s", decErr)
		} else {
			randsalt = deviceInfo.RandSalt
			if deviceInfo.RTSPPort > 0 && deviceInfo.RTSPPort <= 65535 {
				rtspPort = uint32(deviceInfo.RTSPPort)
			}
			opts.trace("device info randsalt_present=%t rtspport=%d", randsalt != "", deviceInfo.RTSPPort)
		}
	}

	if opts.RequireDeviceAuth && (opts.DeviceUsername == "" || opts.DevicePassword == "" || randsalt == "") {
		return nil, ErrDeviceInfoUnavailable
	}

	stage("RELAY_LOOKUP")
	// Step 3: Return to the main server on the same UDP socket.
	if err = mainClient.Connect(MainServer, MainPort); err != nil {
		return nil, fmt.Errorf("failed to reconnect main socket: %w", err)
	}
	udpSetupStage := "RELAY_LOOKUP"
	var relayAddr string
	udpSetupErr := func() error {
		if err := mainClient.Request("/online/relay", ""); err != nil {
			return err
		}
		relayResp, err := mainClient.ReadFinal(mainClient.cseq)
		if err != nil {
			return err
		}
		relayAddr = relayResp.Body["body/Address"]
		rememberRelayDispatcher(relayAddr)
		if relayAddr == "" {
			return ErrInvalidResponse
		}
		return nil
	}()
	if errors.Is(udpSetupErr, ErrAuthenticationFailed) {
		return nil, udpSetupErr
	}
	// A failed UDP dispatcher cannot grant access. Continue to the ordinary
	// authenticated device channel solely to learn whether TCP is permitted.

	// Step 4: Keep the same UDP socket for channel, relay-agent and media traffic.
	// The local source port advertised in LocalAddr must remain stable.
	opts.trace("step 4: requesting P2P channel from main socket port=%d", mainClient.LocalPort())
	deviceClient = mainClient
	mainClient = nil // ownership transferred; cleanup now happens through deviceClient

	if err = deviceClient.Connect(MainServer, MainPort); err != nil {
		return nil, fmt.Errorf("failed to connect device client: %w", err)
	}

	// Generate identify
	cid := RandomBytes(8)
	localAddr := fmt.Sprintf("127.0.0.1:%d", deviceClient.LocalPort())

	var deviceKey []byte
	var deviceNonce int

	needsAuth := usesDeviceAuth(opts, randsalt)

	if needsAuth {
		deviceKey = GetDeviceKey(opts.DeviceUsername, opts.DevicePassword, randsalt)
		deviceNonce = GetDeviceNonce()

		encAddr, encErr := EncryptAddr(deviceKey, deviceNonce, localAddr)
		if encErr != nil {
			err = fmt.Errorf("failed to encrypt address: %w", encErr)
			return nil, err
		}

		authXML := GetDeviceAuth(opts.DeviceUsername, deviceKey, deviceNonce, randsalt, encAddr)
		body := fmt.Sprintf("<body>%s<Identify>%s</Identify><IpEncrptV2>true</IpEncrptV2><LocalAddr>%s</LocalAddr><version>5.0.0</version></body>",
			authXML, formatIdentify(cid), encAddr)

		if err = deviceClient.Request(fmt.Sprintf("/device/%s/p2p-channel", opts.Serial), body); err != nil {
			return nil, fmt.Errorf("failed to request p2p channel: %w", err)
		}
	} else {
		body := fmt.Sprintf("<body><Identify>%s</Identify><IpEncrpt>true</IpEncrpt><LocalAddr>%s</LocalAddr><version>5.0.0</version></body>",
			formatIdentify(cid), localAddr)

		if err = deviceClient.Request(fmt.Sprintf("/device/%s/p2p-channel", opts.Serial), body); err != nil {
			return nil, fmt.Errorf("failed to request p2p channel: %w", err)
		}
	}

	channelSeq := deviceClient.cseq
	var agentAddr, agentHost string
	var agentPort int
	var agentToken string
	if udpSetupErr == nil {
		udpSetupErr = func() error {
			release, err := acquireRelayAllocation(4 * time.Second)
			if err != nil { return err }
			defer release()
			udpSetupStage = "RELAY_AGENT"
			stage(udpSetupStage)
			var lastErr error
			for _, dispatcher := range relayDispatcherCandidates(relayAddr) {
				if wait := relayDispatcherBackoffLeft(dispatcher); wait > 0 {
					if wait > 2*time.Second { wait = 2*time.Second }
					timer := time.NewTimer(wait)
					<-timer.C
				}
				relayHost, relayPort, splitErr := splitHostPort(dispatcher)
				if splitErr != nil { penalizeRelayDispatcher(dispatcher); lastErr=splitErr; continue }
				if err=deviceClient.Connect(relayHost,relayPort); err!=nil { penalizeRelayDispatcher(dispatcher); lastErr=err; continue }
				if err=deviceClient.Request("/relay/agent",""); err!=nil { penalizeRelayDispatcher(dispatcher); lastErr=err; continue }
				oldAllocTimeout := deviceClient.timeout
				deviceClient.timeout = relayAgentAllocTimeout
				agentResp, readErr := deviceClient.ReadFinal(deviceClient.cseq)
				deviceClient.timeout = oldAllocTimeout
				if readErr!=nil {
					if errors.Is(readErr,ErrAuthenticationFailed) { return readErr }
					penalizeRelayDispatcher(dispatcher); lastErr=readErr; continue
				}
				token, candidateAgent := agentResp.Body["body/Token"],agentResp.Body["body/Agent"]
				if token==""||candidateAgent=="" { penalizeRelayDispatcher(dispatcher); lastErr=ErrInvalidResponse; continue }
				candidateHost,candidatePort,parseErr:=splitHostPort(candidateAgent)
				if parseErr!=nil { penalizeRelayDispatcher(dispatcher); lastErr=parseErr; continue }
				udpSetupStage="RELAY_START"
				stage(udpSetupStage)
				if err=deviceClient.Connect(candidateHost,candidatePort); err!=nil { penalizeRelayDispatcher(dispatcher); lastErr=err; continue }
				localIP,ipErr:=deviceClient.LocalIPFor(candidateHost,candidatePort)
				if ipErr!=nil { penalizeRelayDispatcher(dispatcher); lastErr=ipErr; continue }
				body:=fmt.Sprintf("<body><Client>%s:%d</Client></body>",localIP,deviceClient.LocalPort())
				started := false
				authRetries := 0
				for attempt := 0; attempt < relayStartRetries+relayStartAuthRetries; attempt++ {
					if err = deviceClient.Request(fmt.Sprintf("/relay/start/%s", token), body); err != nil {
						lastErr = err
						break
					}
					oldTimeout := deviceClient.timeout
					deviceClient.timeout = relayStartRetransDelay
					_, startErr := deviceClient.ReadFinal(deviceClient.cseq)
					deviceClient.timeout = oldTimeout
					if startErr == nil {
						started = true
						break
					}
					if errors.Is(startErr, ErrAuthenticationFailed) {
						authRetries++
						if authRetries > relayStartAuthRetries {
							lastErr = startErr
							break
						}
						continue
					}
					lastErr = startErr
					if !errors.Is(startErr, ErrTimeout) {
						break
					}
				}
				if !started {
					penalizeRelayDispatcher(dispatcher)
					if lastErr == nil { lastErr = ErrTimeout }
					continue
				}
				forgiveRelayDispatcher(dispatcher)
				agentToken,agentAddr=token,candidateAgent
				agentHost,agentPort=candidateHost,candidatePort
				return nil
			}
			if lastErr==nil { lastErr=ErrInvalidResponse }
			return lastErr
		}()
	}
	if errors.Is(udpSetupErr, ErrAuthenticationFailed) {
		return nil, udpSetupErr
	}
	if udpSetupErr != nil {
		opts.trace("UDP relay setup unavailable; awaiting authenticated channel")
	}

	// Return to the main server; any channel response received while the
	// agent was being allocated is now waiting in the peer-specific queue.
	if err = deviceClient.Connect(MainServer, MainPort); err != nil {
		return nil, fmt.Errorf("reconnect main server for channel response: %w", err)
	}

	// Step 7: Read P2P channel response from device
	opts.trace("step 7: reading P2P channel response from device")
	stage("P2P_CHANNEL")
	channelResp, err := deviceClient.ReadFinal(channelSeq)
	if err != nil {
		return nil, fmt.Errorf("failed to read p2p channel response: %w", err)
	}

	if channelResp.Code != 200 {
		return nil, ErrInvalidResponse
	}

	deviceLAddr, ok := channelResp.Body["body/LocalAddr"]
	if !ok {
		err = ErrInvalidResponse
		return nil, err
	}

	// Decrypt local address if using authenticated mode
	if needsAuth {
		respNonceStr := channelResp.Body["body/Nonce"]
		if respNonceStr == "" {
			return nil, fmt.Errorf("authenticated P2P response omitted nonce: %w", ErrAuthenticationFailed)
		}
		respNonce, nonceErr := strconv.Atoi(respNonceStr)
		if nonceErr != nil {
			return nil, fmt.Errorf("invalid authenticated P2P nonce: %w", ErrAuthenticationFailed)
		}
		decAddr, decErr := DecryptAddr(deviceKey, respNonce, deviceLAddr)
		if decErr != nil {
			return nil, fmt.Errorf("could not decrypt authenticated device address: %w", ErrAuthenticationFailed)
		}
		deviceLAddr = decAddr
	}

	devicePubAddr, ok := channelResp.Body["body/PubAddr"]
	if !ok {
		err = ErrInvalidResponse
		return nil, err
	}

	opts.trace("device address pub=%s local=%s", devicePubAddr, deviceLAddr)

	deviceHost, devicePort, err := splitHostPort(devicePubAddr)
	if err != nil {
		return nil, fmt.Errorf("invalid device address %q: %w", devicePubAddr, err)
	}

	tryTCP := func(udpErr error) (*HandshakeResult, error) {
		if !canFallbackTCP(udpErr, needsAuth, channelResp) {
			return nil, udpErr
		}
		stage("TCP_RELAY")
		opts.trace("UDP paths unavailable; requesting authorized TCP relay")
		tcpRelay, tcpErr := requestTCPRelay(deviceClient, opts, deviceKey, randsalt, rtspPort)
		if tcpErr != nil {
			return nil, fmt.Errorf("TCP relay fallback failed: %w", tcpErr)
		}
		_ = deviceClient.Close()
		deviceClient = nil
		opts.trace("TCP relay channel established")
		return &HandshakeResult{TCPRelay: tcpRelay, RTSPPort: rtspPort, Transport: "tcp", RelayAgentHost: agentHost, RelayAgentPort: agentPort, RelayToken: agentToken}, nil
	}

	if udpSetupErr != nil {
		// Never request a TCP grant without a fresh authenticated channel
		// carrying an explicit TCP policy.
		stage(udpSetupStage)
		return tryTCP(udpSetupErr)
	}

	// A remembered TCP path is a preference only. Fresh device auth and an
	// explicit TCP relay policy/grant remain mandatory.
	if opts.PreferredTransport == "tcp" && needsAuth && channelResp.Code == 200 &&
		permitsTCPRelay(channelResp.Body["body/Policy"]) {
		stage("TCP_RELAY")
		tcpRelay, tcpErr := requestTCPRelay(deviceClient, opts, deviceKey, randsalt, rtspPort)
		if tcpErr == nil {
			_ = deviceClient.Close()
			deviceClient = nil
			return &HandshakeResult{TCPRelay: tcpRelay, RTSPPort: rtspPort, Transport: "tcp", RelayAgentHost: agentHost, RelayAgentPort: agentPort, RelayToken: agentToken}, nil
		}
		if errors.Is(tcpErr, ErrAuthenticationFailed) {
			return nil, tcpErr
		}
		opts.trace("preferred TCP relay unavailable; normal discovery")
	}

	stage("RELAY_CHANNEL")
	// Connect deviceClient to device public address
	opts.trace("step 8: connecting to device public address %s", devicePubAddr)
	if err = deviceClient.Connect(deviceHost, devicePort); err != nil {
		return nil, fmt.Errorf("failed to connect to device: %w", err)
	}

	// Step 8: Request relay channel
	opts.trace("step 9: requesting relay channel")
	if err = deviceClient.Connect(MainServer, MainPort); err != nil {
		return nil, fmt.Errorf("failed to reconnect to main server: %w", err)
	}

	var relayChannelBody string
	if needsAuth {
		// Newer firmware rejects reusing the p2p-channel nonce here.
		relayNonce := GetDeviceNonce()
		relayAuth := GetDeviceAuth(opts.DeviceUsername, deviceKey, relayNonce, randsalt, "")
		relayChannelBody = fmt.Sprintf("<body>%s<agentAddr>%s</agentAddr></body>", relayAuth, agentAddr)
	} else {
		relayChannelBody = fmt.Sprintf("<body><agentAddr>%s</agentAddr></body>", agentAddr)
	}
	if err = deviceClient.Request(fmt.Sprintf("/device/%s/relay-channel", opts.Serial), relayChannelBody); err != nil {
		return nil, fmt.Errorf("failed to request relay channel: %w", err)
	}

	relaySeq := deviceClient.cseq
	controlPeer := deviceClient.raddr
	// Step 9: Connect to agent for PTCP session
	opts.trace("step 10: connecting to agent %s for PTCP", agentAddr)
	if err = deviceClient.Connect(agentHost, agentPort); err != nil {
		return nil, fmt.Errorf("failed to connect to agent for PTCP: %w", err)
	}

	// The first engine's observed relay-channel flow waits for final 200
	// from the agent. 100 is only a dispatch acknowledgement.
	if ackErr := waitRelayChannelAck(deviceClient, relaySeq, controlPeer, agentHost, agentPort,
		fmt.Sprintf("/device/%s/relay-channel", opts.Serial), relayChannelBody, opts); ackErr != nil {
		return tryTCP(fmt.Errorf("relay-channel acknowledgement: %w", ackErr))
	}
	stage("UDP_MEDIA")
	var sign []byte
	{
		if opts.PreferredTransport == "udp" {
			preferredSession, preferredErr := performRelayHandshake(deviceClient, agentHost, agentPort, opts)
			if preferredErr == nil {
				kept := deviceClient
				deviceClient = nil
				return &HandshakeResult{Client: kept, Session: preferredSession, RTSPPort: rtspPort, Transport: "udp"}, nil
			}
			if errors.Is(preferredErr, ErrAuthenticationFailed) {
				return nil, preferredErr
			}
			opts.trace("preferred UDP relay unavailable; normal discovery")
		}
		agentSession := ptcp.NewSession()
		opts.trace("step 10: PTCP sync with agent")
		syncPacket := agentSession.Send(ptcp.NewSyncBody())
		if sendErr := deviceClient.Send(syncPacket.Serialize()); sendErr != nil {
			opts.trace("agent PTCP sync send failed; relay media will be tried: %s", sendErr)
		} else if syncResp, readErr := deviceClient.ReadRaw(opts.Timeout); readErr != nil {
			if errors.Is(readErr, ErrAuthenticationFailed) {
				return nil, readErr
			}
			opts.trace("agent PTCP sync response unavailable; relay media will be tried: %s", readErr)
		} else if syncRespPacket, parseErr := ptcp.ParsePacket(syncResp); parseErr != nil {
			opts.trace("agent PTCP sync response invalid; relay media will be tried: %s", parseErr)
		} else {
			agentSession.Recv(syncRespPacket)
			opts.trace("PTCP session established with agent")
			// Step 11: Request sign from agent (command 0x17).
			signRequestCmd := []byte{0x17, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
			signReqPacket := agentSession.Send(ptcp.NewCommandBody(signRequestCmd))
			if sendErr := deviceClient.Send(signReqPacket.Serialize()); sendErr != nil {
				opts.trace("sign request send failed; relay media will be tried: %s", sendErr)
			} else {
				for i := 0; i < 5; i++ {
					signResp, readErr := deviceClient.ReadRaw(opts.Timeout)
					if readErr != nil {
						if errors.Is(readErr, ErrAuthenticationFailed) {
							return nil, readErr
						}
						opts.trace("sign read timeout attempt=%d: %s", i+1, readErr)
						if i < 4 {
							signReqPacket = agentSession.Send(ptcp.NewCommandBody(signRequestCmd))
							if sendErr := deviceClient.Send(signReqPacket.Serialize()); sendErr != nil {
								opts.trace("sign request resend failed: %s", sendErr)
							}
						}
						continue
					}
					signRespPacket, parseErr := ptcp.ParsePacket(signResp)
					if parseErr != nil {
						opts.trace("ignoring invalid sign response: %s", parseErr)
						continue
					}
					agentSession.Recv(signRespPacket)
					if signRespPacket.Body.Type == ptcp.BodyTypeCommand && len(signRespPacket.Body.Command) > 12 {
						sign = signRespPacket.Body.Command[12:]
						break
					}
				}
			}
		}
	}

	// Relay media does not need the direct-path sign. If the agent does not
	// provide it, skip direct punching and use the already-authorized relay.
	var session *ptcp.Session
	var directRecovery *DirectRecovery
	transport := "direct"
	if sign == nil {
		opts.trace("direct-path sign unavailable; trying authorized relay media path")
		session, err = performRelayHandshake(deviceClient, agentHost, agentPort, opts)
		if err != nil {
			return tryTCP(fmt.Errorf("direct sign unavailable and relay fallback failed: %w", err))
		}
		transport = "udp"
	} else {
		opts.trace("got sign")
		// Try direct first; retain the relay agent as a real media fallback.
		stage("DIRECT_MEDIA")
		const directRetries = 3
		for attempt := 1; attempt <= directRetries; attempt++ {
			opts.trace("step 12: attempting direct connection attempt=%d", attempt)
			directRecovery = &DirectRecovery{}
			opts.DirectRecovery = directRecovery
			session, err = performDirectHandshake(deviceClient, cid, devicePubAddr, deviceLAddr, sign, opts)
			if err == nil {
				break
			}
			if errors.Is(err, ErrAuthenticationFailed) {
				return nil, err
			}
			opts.trace("direct connection attempt %d/%d failed: %s", attempt, directRetries, err)
		}
		if err != nil {
			opts.trace("direct P2P failed after %d attempts; trying authorized relay path: %s", directRetries, err)
			stage("UDP_MEDIA")
			var relayErr error
			session, relayErr = performRelayHandshake(deviceClient, agentHost, agentPort, opts)
			if relayErr != nil {
				return tryTCP(fmt.Errorf("direct P2P failed (%v); relay fallback failed: %w", err, relayErr))
			}
			transport = "udp"
		}
	}
	if transport == "udp" {
		opts.trace("relay PTCP media path established serial=%s agent=%s", opts.Serial, agentAddr)
	}

	// Success: hand ownership of deviceClient to the caller.
	keptDeviceClient := deviceClient
	deviceClient = nil
	opts.trace("%s P2P media connection established serial=%s", transport, opts.Serial)
	var recovery *DirectRecovery
	if transport == "direct" {
		recovery = directRecovery
	}
	return &HandshakeResult{RePunch: recovery, Client: keptDeviceClient, Session: session, RTSPPort: rtspPort, Transport: transport, RelayAgentHost: agentHost, RelayAgentPort: agentPort, RelayToken: agentToken}, nil
}


func waitRelayChannelAck(client *UDPClient, sequence uint32, control *net.UDPAddr,
	agentHost string, agentPort int, path, body string, opts HandshakeOptions) error {
	started := time.Now()
	interval := relayChannelFirstInterval
	var lastErr error
	for attempt := 0; attempt <= relayChannelMaxRetransmits; attempt++ {
		remaining := relayChannelTotalBudget - time.Since(started)
		if remaining <= 0 { break }
		wait := interval
		if wait > remaining { wait = remaining }
		oldTimeout := client.timeout
		client.timeout = wait
		err := client.readRelayAck(sequence, control)
		client.timeout = oldTimeout
		if err == nil { return nil }
		if errors.Is(err, ErrAuthenticationFailed) { return err }
		lastErr = err
		if !errors.Is(err, ErrTimeout) || attempt == relayChannelMaxRetransmits { return err }
		if time.Since(started) >= relayChannelTotalBudget { break }
		opts.trace("relay-channel ack timeout; retransmitting %d/%d", attempt+1, relayChannelMaxRetransmits)
		if err = client.Connect(MainServer, MainPort); err != nil {
			return fmt.Errorf("reconnect for relay-channel retry: %w", err)
		}
		if _, err = client.RequestWithOptions(path, body, RequestOptions{Sequence: sequence, ReuseSequence: true}); err != nil {
			return fmt.Errorf("resend relay-channel request: %w", err)
		}
		if err = client.Connect(agentHost, agentPort); err != nil {
			return fmt.Errorf("reconnect to relay agent for acknowledgement: %w", err)
		}
		interval *= 2
		if interval > relayChannelRetransInterval { interval = relayChannelRetransInterval }
	}
	if lastErr == nil { lastErr = ErrTimeout }
	return fmt.Errorf("relay-channel peer acknowledgement timed out after retries: %w", lastErr)
}

// performRelayHandshake establishes the media PTCP session through Dahua relay.
// /relay-channel has already authorized the device to join the allocated agent.
// Unlike direct mode, the relay path needs no 0x17 sign or device-token exchange.
func performRelayHandshake(client *UDPClient, agentHost string, agentPort int, opts HandshakeOptions) (*ptcp.Session, error) {
	if err := client.Connect(agentHost, agentPort); err != nil {
		return nil, fmt.Errorf("connect relay media path: %w", err)
	}
	session := ptcp.NewSession()
	syncPacket := session.Send(ptcp.NewSyncBody())
	if err := client.Send(syncPacket.Serialize()); err != nil {
		return nil, fmt.Errorf("send relay PTCP sync: %w", err)
	}
	deadline := time.Now().Add(opts.Timeout)
	for {
		remaining := time.Until(deadline)
		if remaining <= 0 {
			return nil, fmt.Errorf("device did not join relay PTCP session: %w", ErrTimeout)
		}
		data, err := client.ReadRaw(remaining)
		if err != nil {
			return nil, fmt.Errorf("read relay PTCP response: %w", err)
		}
		packet, err := ptcp.ParsePacket(data)
		if err != nil {
			opts.trace("ignoring non-PTCP relay datagram: %s", err)
			continue
		}
		session.Recv(packet)
		if packet.Body.Type == ptcp.BodyTypeSync {
			opts.trace("device PTCP SYNC received through relay")
			return session, nil
		}
	}
}

const (
	punchCandidateMinOffset = -25
	punchCandidateMaxOffset = 15
	punchResponseMagic      = "\xfe\xfe\xff\xe7"
	punchProbeMagic         = "\xff\xfe\xff\xe7"
)

// devicePortCandidates returns the bounded port window used by observed
// Dahua hole-punch sessions. Invalid ports are clipped, never wrapped.
func devicePortCandidates(basePort int) []int {
	if basePort < 1 || basePort > 65535 {
		return nil
	}
	ports := make([]int, 0, punchCandidateMaxOffset-punchCandidateMinOffset+1)
	for offset := punchCandidateMinOffset; offset <= punchCandidateMaxOffset; offset++ {
		port := basePort + offset
		if port >= 1 && port <= 65535 {
			ports = append(ports, port)
		}
	}
	return ports
}

// buildPunchProbe encodes the exact destination in every candidate packet;
// reusing PubAddr's encoded port for neighbouring candidates breaks the probe.
func buildPunchProbe(cookie, transID, invertedCID []byte, target string) ([]byte, error) {
	if len(cookie) != 4 || len(transID) != 12 || len(invertedCID) != 8 {
		return nil, ErrInvalidResponse
	}
	encodedAddr, err := ipToBytes(target)
	if err != nil {
		return nil, err
	}
	data := make([]byte, 0, 44)
	data = append(data, punchProbeMagic...)
	data = append(data, cookie...)
	data = append(data, transID...)
	data = append(data, 0x7f, 0xd5, 0xff, 0xf7)
	data = append(data, invertedCID...)
	data = append(data, 0xff, 0xfb, 0xff, 0xf7, 0xff, 0xfe)
	data = append(data, encodedAddr...)
	return data, nil
}

func validPunchResponse(packet []byte) bool {
	return len(packet) >= 20 &&
		(string(packet[:4]) == punchResponseMagic || string(packet[:4]) == punchProbeMagic)
}

func isExpectedPunchPeer(from, public *net.UDPAddr, candidatePorts []int, local *net.UDPAddr) bool {
	if from == nil {
		return false
	}
	if local != nil && sameUDPAddr(from, local) {
		return true
	}
	if public == nil || !from.IP.Equal(public.IP) {
		return false
	}
	for _, port := range candidatePorts {
		if from.Port == port {
			return true
		}
	}
	return false
}

// performDirectHandshake performs the STUN-like handshake and PTCP authentication with the device
func performDirectHandshake(client *UDPClient, cid []byte, devicePubAddr, deviceLAddr string, sign []byte, opts HandshakeOptions) (*ptcp.Session, error) {
	// Invert CID
	invertedCID := make([]byte, len(cid))
	for i, b := range cid {
		invertedCID[i] = ^b
	}

	// Generate cookie and transaction ID
	cookie := RandomBytes(4)
	transID := RandomBytes(12)

	// A NAT may remap the device's public port. Probe the bounded candidate
	// range around PubAddr instead of assuming its advertised port is exact.
	deviceAddr, err := net.ResolveUDPAddr("udp", devicePubAddr)
	if err != nil || deviceAddr.IP.To4() == nil {
		return nil, fmt.Errorf("invalid IPv4 device public address %q: %w", devicePubAddr, ErrInvalidResponse)
	}
	localAddr, localErr := net.ResolveUDPAddr("udp", deviceLAddr)
	if deviceLAddr != "" && localErr != nil {
		opts.trace("ignoring invalid device local address: %s", localErr)
		localAddr = nil
	}

	opts.trace("probing device NAT candidates around %s (local=%s)", devicePubAddr, deviceLAddr)

	const candidateRounds = 3
	const candidateResponseWindow = 3 * time.Second
	candidatePorts := devicePortCandidates(deviceAddr.Port)
	var resp []byte
	var respAddr *net.UDPAddr
	confirmed := false

	for round := 1; round <= candidateRounds && !confirmed; round++ {
		for _, port := range candidatePorts {
			target := &net.UDPAddr{IP: append(net.IP(nil), deviceAddr.IP...), Port: port}
			probe, buildErr := buildPunchProbe(cookie, transID, invertedCID, target.String())
			if buildErr != nil {
				return nil, fmt.Errorf("build NAT probe for %s: %w", target, buildErr)
			}
			if sendErr := client.SendTo(probe, target); sendErr != nil {
				opts.trace("NAT candidate send failed target=%s: %s", target, sendErr)
			}
		}
		// Same-LAN devices may answer on their private address, independently
		// of the public candidate sweep.
		if localAddr != nil && !sameUDPAddr(localAddr, deviceAddr) {
			localProbe, buildErr := buildPunchProbe(cookie, transID, invertedCID, localAddr.String())
			if buildErr == nil {
				if sendErr := client.SendTo(localProbe, localAddr); sendErr != nil {
					opts.trace("local NAT probe send failed: %s", sendErr)
				}
			}
		}

		deadline := time.Now().Add(candidateResponseWindow)
		for time.Now().Before(deadline) {
			remaining := time.Until(deadline)
			packet, from, readErr := client.RecvFrom(remaining)
			if readErr != nil {
				break
			}
			if authorizationDenied(packet) {
				return nil, ErrAuthenticationFailed
			}
			if len(packet) < 20 || !validPunchResponse(packet) {
				continue
			}
			if !isExpectedPunchPeer(from, deviceAddr, candidatePorts, localAddr) {
				opts.trace("ignoring unrelated NAT response from %s", from)
				continue
			}
			resp, respAddr, confirmed = packet, from, true
			break
		}
		if !confirmed {
			opts.trace("NAT candidate round %d/%d received no device response", round, candidateRounds)
		}
	}
	if !confirmed {
		return nil, fmt.Errorf("no device response on %d NAT candidate ports after %d rounds: %w", len(candidatePorts), candidateRounds, ErrTimeout)
	}
	if respAddr != nil {
		if err := client.Connect(respAddr.IP.String(), respAddr.Port); err != nil {
			return nil, fmt.Errorf("select responding device address %s: %w", respAddr, err)
		}
		opts.trace("NAT punch confirmed by device at %s", respAddr)
	}

	// Reconnect to the address that actually responded
	if respAddr != nil {
		client.Connect(respAddr.IP.String(), respAddr.Port)
		opts.trace("STUN response from %s", respAddr)
	}

	// Keep the successful inverted-STUN probe for later in-place NAT recovery.
	if opts.DirectRecovery != nil {
		recoveryPeer := respAddr
		if recoveryPeer == nil {
			recoveryPeer = deviceAddr
		}
		recoveryProbe, buildErr := buildPunchProbe(cookie, transID, invertedCID, recoveryPeer.String())
		if buildErr == nil {
			opts.DirectRecovery.Packet = append([]byte(nil), recoveryProbe...)
			opts.DirectRecovery.LocalAddr = localAddr
			opts.DirectRecovery.PublicAddr = recoveryPeer
		}
	}

	if len(resp) < 20 {
		return nil, ErrInvalidResponse
	}

	// Extract remote transaction ID
	rtransID := resp[8:20]

	// Send STUN confirmation (magic 0xfefefff3, no trailing address)
	data2 := []byte{0xfe, 0xfe, 0xff, 0xf3}
	data2 = append(data2, cookie...)
	data2 = append(data2, rtransID...)
	data2 = append(data2, 0x7f, 0xd6, 0xff, 0xf7)
	data2 = append(data2, invertedCID...)

	if err := client.Send(data2); err != nil {
		return nil, fmt.Errorf("failed to send STUN confirmation: %w", err)
	}

	// Drain remaining STUN handshake packets (arrive within ~250ms)
	for i := 0; i < 5; i++ {
		_, err := client.ReadRaw(500 * time.Millisecond)
		if err != nil {
			if errors.Is(err, ErrAuthenticationFailed) {
				return nil, err
			}
			break
		}
	}

	// Now perform PTCP handshake
	session := ptcp.NewSession()

	// Send SYNC
	syncPacket := session.Send(ptcp.NewSyncBody())
	if err := client.Send(syncPacket.Serialize()); err != nil {
		return nil, fmt.Errorf("failed to send PTCP sync: %w", err)
	}

	// Read SYNC response
	syncResp, err := client.ReadRaw(opts.Timeout)
	if err != nil {
		return nil, fmt.Errorf("failed to read PTCP sync response: %w", err)
	}

	packet, err := ptcp.ParsePacket(syncResp)
	if err != nil {
		return nil, fmt.Errorf("failed to parse PTCP sync response: %w", err)
	}
	session.Recv(packet)

	if packet.Body.Type != ptcp.BodyTypeSync {
		return nil, errors.New("expected SYNC response")
	}

	// Send authentication with sign (command 0x19)
	authCmd := []byte{0x19, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	authCmd = append(authCmd, sign...)
	authPacket := session.Send(ptcp.NewCommandBody(authCmd))
	if err := client.Send(authPacket.Serialize()); err != nil {
		return nil, fmt.Errorf("failed to send auth: %w", err)
	}

	// Read auth response, skipping empty (ACK) packets. The device answers a
	// 0x19 with 0x1A; if it never does, the session is unauthenticated and
	// every later BIND would silently time out, so fail here instead.
	var authOK bool
	for i := 0; i < 5 && !authOK; i++ {
		authResp, readErr := client.ReadRaw(opts.Timeout)
		if readErr != nil {
			if errors.Is(readErr, ErrAuthenticationFailed) {
				return nil, readErr
			}
			continue
		}
		authRespPacket, parseErr := ptcp.ParsePacket(authResp)
		if parseErr != nil {
			continue
		}
		session.Recv(authRespPacket)

		authOK = authRespPacket.Body.Type == ptcp.BodyTypeCommand &&
			len(authRespPacket.Body.Command) > 0 &&
			authRespPacket.Body.Command[0] == 0x1A
	}
	if !authOK {
		return nil, fmt.Errorf("device did not acknowledge auth: %w", ErrAuthenticationFailed)
	}

	// Send final acknowledgment (command 0x1B)
	ackCmd := []byte{0x1b, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	ackPacket := session.Send(ptcp.NewCommandBody(ackCmd))
	if err := client.Send(ackPacket.Serialize()); err != nil {
		return nil, fmt.Errorf("failed to send ack: %w", err)
	}

	// Read final ack response and update session state so recv/rmid
	// counters stay in sync with the device (critical for subsequent packets)
	if ackResp, err := client.ReadRaw(opts.Timeout); errors.Is(err, ErrAuthenticationFailed) {
		return nil, err
	} else if err == nil {
		if ackRespPacket, err := ptcp.ParsePacket(ackResp); err == nil {
			session.Recv(ackRespPacket)
		}
	}

	// Drain any additional pending packets the device sent during the handshake
	for i := 0; i < 3; i++ {
		extra, err := client.ReadRaw(500 * time.Millisecond)
		if err != nil {
			if errors.Is(err, ErrAuthenticationFailed) {
				return nil, err
			}
			break
		}
		if pkt, err := ptcp.ParsePacket(extra); err == nil {
			session.Recv(pkt)
		}
	}

	opts.trace("PTCP session established with device")

	return session, nil
}
