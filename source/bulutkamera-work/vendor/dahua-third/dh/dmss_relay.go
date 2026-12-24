package dh

import (
    "encoding/binary"
    "errors"
    "fmt"
    "net"
    "strings"
    "time"
)

func policyAllows(policy, transport string) bool {
    for _, value := range strings.FieldsFunc(strings.ToLower(policy), func(r rune) bool {
        return r == ' ' || r == ',' || r == ';' || r == '|' || r == '\t' || r == '\n'
    }) {
        if value == transport { return true }
    }
    return false
}

// An empty/legacy policy retains the existing direct behavior. Relays require
// an explicit grant and authenticated device credentials, never just a hint.
func dmssTransportOrder(preferred, policy string, authenticated bool) []string {
    allowed := map[string]bool{
        "direct": strings.TrimSpace(policy) == "" || policyAllows(policy, "p2p"),
        "udp": authenticated && policyAllows(policy, "udprelay"),
        "tcp": authenticated && permitsTCPRelay(policy),
    }
    var order []string
    for _, transport := range []string{preferred, "direct", "udp", "tcp"} {
        if allowed[transport] {
            order = append(order, transport)
            allowed[transport] = false
        }
    }
    return order
}

// Invoked only after a successful device-authenticated P2P channel explicitly
// advertised UDP relay. Each stage must receive a real successful response.
func requestDMSSUDPRelay(c *UDPClient,opts HandshakeOptions,key []byte,salt string,rtspPort uint32)(*HandshakeResult,error) {
    return requestDMSSUDPRelayWithGate(c,opts,key,salt,rtspPort,nil)
}
func requestDMSSUDPRelayWithGate(c *UDPClient, opts HandshakeOptions, key []byte, salt string, rtspPort uint32, gate *relayPreparationGate) (_ *HandshakeResult, err error) {
    if len(key) == 0 || salt == "" || opts.DeviceUsername == "" || opts.DevicePassword == "" { return nil, ErrAuthenticationFailed }
    // A denial from the optional dispatcher is not a device-channel denial.
    // Never use that relay. An already authorized direct channel may survive.
    grantStarted:=false
    defer func(){ if err!=nil && !grantStarted {
        if errors.Is(err,ErrAuthenticationFailed) || (gate!=nil && gate.cancelled()) {err=ErrRelayPreparationUnavailable}
    } }()
    release, err := acquireRelayAllocation(4*time.Second)
    if err != nil { return nil, err }
    defer release()
    if err = c.Connect(DMSSMainServer, DMSSMainPort); err != nil { return nil, err }
    opts.trace("handshake stage %s", "RELAY_LOOKUP")
    seq, err := c.RequestWithOptions("/online/relay", "", RequestOptions{})
    if err != nil { return nil, err }
    response, err := c.ReadFinal(seq)
    if err != nil { return nil, err }
    host, port, err := splitHostPort(response.Body["body/Address"])
    if err != nil { return nil, err }
    if err = c.Connect(host, port); err != nil { return nil, err }
    opts.trace("handshake stage %s", "RELAY_AGENT")
    seq, err = c.RequestWithOptions("/relay/agent", "", RequestOptions{})
    if err != nil { return nil, err }
    response, err = c.ReadFinal(seq)
    if err != nil { return nil, err }
    token, address := response.Body["body/Token"], response.Body["body/Agent"]
    if token == "" { return nil, ErrInvalidResponse }
    agentHost, agentPort, err := splitHostPort(address)
    if err != nil { return nil, err }
    defer func(){ if err != nil { UnbindRelayAgent(agentHost, agentPort, token, ProfileDMSS) } }()
    if err = c.Connect(agentHost, agentPort); err != nil { return nil, err }
    ip, err := c.LocalIPFor(agentHost, agentPort)
    if err != nil { return nil, err }
    opts.trace("handshake stage %s", "RELAY_START")
    seq, err = c.RequestWithOptions("/relay/start/"+token, fmt.Sprintf("<body><Client>%s</Client></body>", net.JoinHostPort(ip, fmt.Sprint(c.LocalPort()))), RequestOptions{})
    if err != nil { return nil, err }
    if response, err = c.ReadFinal(seq); err != nil { return nil, err }
    if response.Code != 200 { return nil, ErrInvalidResponse }
    if err = c.Connect(DMSSMainServer, DMSSMainPort); err != nil { return nil, err }
    control := c.raddr
    // Check queued denials before a new signed grant request.
    for { pending, ok := c.takePending(control); if !ok { break }; if authorizationDenied(pending) { grantStarted=true; return nil, ErrAuthenticationFailed } }
    if gate!=nil && !gate.beginGrant() {return nil,ErrRelayPreparationUnavailable}
    grantStarted=true
    nonce := int(int32(binary.BigEndian.Uint32(RandomBytes(4))))
    body := fmt.Sprintf("<body>%s<agentAddr>%s</agentAddr></body>", GetDeviceAuth(opts.DeviceUsername, key, nonce, salt, ""), address)
    opts.trace("handshake stage %s", "RELAY_CHANNEL")
    seq, err = c.RequestWithOptions("/device/"+opts.Serial+"/relay-channel", body, RequestOptions{})
    if err != nil { return nil, err }
    if err = c.Connect(agentHost, agentPort); err != nil { return nil, err }
    // Do not consider a dispatcher response or provisional status a grant.
    joinDeadline := time.Now().Add(15*time.Second)
    oldTimeout := c.timeout
    defer func(){ c.timeout = oldTimeout }()
    for {
        remaining := time.Until(joinDeadline)
        if remaining <= 0 { err = ErrTimeout; break }
        c.timeout = remaining
        if c.timeout > 3*time.Second { c.timeout = 3*time.Second }
        err = c.readRelayAck(seq, control)
        if err == nil || !transportTimeout(err) { break }
    }
    c.timeout = oldTimeout
    if err != nil { if errors.Is(err, ErrAuthenticationFailed) { return nil, err }; return nil, fmt.Errorf("UDP relay join: %w", relayJoinUnconfirmed(err)) }
    session, err := performRelayHandshake(c, agentHost, agentPort, opts)
    if err != nil { return nil, err }
    return &HandshakeResult{Client:c, Session:session, RTSPPort:rtspPort, Transport:"udp", Profile:ProfileDMSS, RelayAgentHost:agentHost, RelayAgentPort:agentPort, RelayToken:token}, nil
}
