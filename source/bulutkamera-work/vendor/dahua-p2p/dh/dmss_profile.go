package dh

import (
	"crypto/sha1"
	"errors"
	"encoding/base64"
	"encoding/binary"
	"fmt"
	"net"
	"strconv"
	"strings"
	"time"

	"github.com/blackjid/dahua-p2p/ptcp"
)

const (
	ProfileSmartPSS = "smartpss"
	ProfileDMSS = "dmss"
	DMSSMainServer = "p2p.dolynkcloud.com"
	DMSSMainPort = 8800
	DMSSWSSEUsername = "793k5zdi4dd5f037sooag8yo_dolynkc"
	DMSSWSSEUserKey = "ef8hatgmcuk4qamgg4fxx19x33s9q1xy"
)

func generateDMSSAuth() string {
	nonce := int32(binary.BigEndian.Uint32(RandomBytes(4)))
	ns := strconv.FormatInt(int64(nonce), 10)
	created := nowAdjusted().Format("2006-01-02T15:04:05-07:00")
	sum := sha1.Sum([]byte(ns + created + "DHP2P:" + DMSSWSSEUsername + ":" + DMSSWSSEUserKey))
	digest := base64.StdEncoding.EncodeToString(sum[:])
	return fmt.Sprintf("Authorization: WSSE profile=\"UsernameToken\"\r\nX-WSSE: UsernameToken Username=\"%s\", PasswordDigest=\"%s\", Nonce=\"%s\", Created=\"%s\"\r\n", DMSSWSSEUsername, digest, ns, created)
}

func dmssHex(n int) string { return fmt.Sprintf("%x", RandomBytes(n)) }

func dmssLocalAddr(bindIP string, port int) string {
	var prefixes []string
	ifaces, _ := net.Interfaces()
	for _, iface := range ifaces {
		addrs, _ := iface.Addrs()
		for _, addr := range addrs {
			ipn, ok := addr.(*net.IPNet); if !ok { continue }
			ip := ipn.IP.To4()
			if ip == nil || ip.IsLoopback() || ip.IsLinkLocalUnicast() || ip.IsUnspecified() || ip.String() == bindIP { continue }
			prefixes = append(prefixes, ip.String())
		}
	}
	last := net.JoinHostPort(bindIP, strconv.Itoa(port))
	if len(prefixes) == 0 { return bindIP + "," + last }
	return strings.Join(prefixes, ",") + "," + last
}

func dmssEgressIP(host string, port int) string {
	addr, err := net.ResolveUDPAddr("udp4", net.JoinHostPort(host, strconv.Itoa(port)))
	if err != nil { return "127.0.0.1" }
	conn, err := net.DialUDP("udp4", nil, addr); if err != nil { return "127.0.0.1" }
	defer conn.Close()
	local, ok := conn.LocalAddr().(*net.UDPAddr)
	if !ok || local.IP == nil || local.IP.To4() == nil { return "127.0.0.1" }
	return local.IP.String()
}

func dmssLocalEndpoint(value string) *net.UDPAddr {
	last := value
	if i := strings.LastIndex(value, ","); i >= 0 { last = value[i+1:] }
	addr, err := net.ResolveUDPAddr("udp4", last)
	if err != nil || addr.IP == nil || addr.IP.To4() == nil || addr.Port == 0 { return nil }
	return addr
}

func Handshake(opts HandshakeOptions) (*HandshakeResult, error) {
	switch strings.ToLower(strings.TrimSpace(opts.AppProfile)) {
	case ProfileSmartPSS:
		result, err := handshakeSmartPSS(opts)
		if result != nil { result.Profile = ProfileSmartPSS }
		return result, err
	case ProfileDMSS:
		result, err := HandshakeDMSS(opts)
		if result != nil { result.Profile = ProfileDMSS }
		return result, err
	case "":
		result, err := handshakeSmartPSS(opts)
		if err == nil {
			if result != nil { result.Profile = ProfileSmartPSS }
			return result, nil
		}
		// A SmartPSS 401/403 or missing RandSalt before the device-authenticated
		// P2P channel is not proof that the DVR password is wrong. Retry the
		// distinct DMSS cloud identity; never retry after P2P_CHANNEL.
		if !errors.Is(err, ErrDeviceNotFound) && !errors.Is(err, ErrTimeout) && !errors.Is(err, ErrProfileAuthorizationRejected) && !errors.Is(err, ErrDeviceInfoUnavailable) { return nil, err }
		opts.trace("SmartPSS profile did not authorize this recorder; trying DMSS profile")
		result, dmssErr := HandshakeDMSS(opts)
		if result != nil { result.Profile = ProfileDMSS }
		return result, dmssErr
	default:
		return nil, fmt.Errorf("unsupported Dahua app profile %q", opts.AppProfile)
	}
}

// HandshakeDMSS implements the DMSS/Dolynk request dialect and direct STUN→PTCP path.
func HandshakeDMSS(opts HandshakeOptions) (result *HandshakeResult, err error) {
	if opts.Timeout <= 0 { opts.Timeout = DefaultTimeout }
	stage := func(s string) { opts.trace("handshake stage %s", s) }
	stage("CLOUD_PROBE")
	client, err := NewUDPClientPortProfile(opts.Timeout, opts.P2PPort, ProfileDMSS)
	if err != nil { return nil, err }
	defer func(){ if err != nil { _ = client.Close() } }()
	if err = client.Connect(DMSSMainServer, DMSSMainPort); err != nil { return nil, err }
	seq, warmErr := client.RequestWithOptions("/online/stun", "", RequestOptions{Warmup:true})
	if warmErr == nil { _, _ = client.ReadFinal(seq) }
	stage("DEVICE_LOOKUP")
	seq, err = client.RequestWithOptions("/online/p2psrv/"+opts.Serial, "", RequestOptions{})
	if err != nil { return nil, fmt.Errorf("DMSS device lookup: %w", err) }
	lookup, err := client.ReadFinal(seq)
	if err != nil { return nil, fmt.Errorf("DMSS lookup response: %w", err) }
	p2pHost, p2pPort, err := splitHostPort(lookup.Body["body/US"])
	if err != nil { return nil, fmt.Errorf("DMSS device not found: %w", ErrDeviceNotFound) }
	if err = client.Connect(p2pHost, p2pPort); err != nil { return nil, err }
	stage("DEVICE_PROBE")
	seq, err = client.RequestWithOptions("/probe/device/"+opts.Serial, "", RequestOptions{})
	if err != nil { return nil, err }
	if _, err = client.ReadFinal(seq); err != nil { if errors.Is(err, ErrAuthenticationFailed) { return nil, fmt.Errorf("DMSS device probe rejected: %w", ErrProfileAuthorizationRejected) }; return nil, fmt.Errorf("DMSS device probe: %w", err) }
	stage("DEVICE_INFO")
	seq, err = client.RequestWithOptions("/info/device/"+opts.Serial, "", RequestOptions{})
	if err != nil { return nil, err }
	infoResp, err := client.ReadFinal(seq)
	if err != nil { if errors.Is(err, ErrAuthenticationFailed) { return nil, fmt.Errorf("DMSS device info rejected: %w", ErrProfileAuthorizationRejected) }; return nil, fmt.Errorf("DMSS device info: %w", err) }
	rtspPort := uint32(554)
	randsalt := ""
	if field := infoResp.Body["body/Info"]; field != "" {
		if info, e := DecryptDeviceInfo(field); e == nil {
			randsalt = info.RandSalt
			if info.RTSPPort > 0 && info.RTSPPort <= 65535 { rtspPort = uint32(info.RTSPPort) }
		} else { opts.trace("DMSS Info decrypt unavailable: %s", e) }
	}
	if opts.RequireDeviceAuth && (opts.DeviceUsername == "" || opts.DevicePassword == "" || randsalt == "") {
		return nil, ErrDeviceInfoUnavailable
	}
	if err = client.Connect(DMSSMainServer, DMSSMainPort); err != nil { return nil, err }
	stage("P2P_CHANNEL")
	aid := RandomBytes(8)
	localAddr := dmssLocalAddr(dmssEgressIP(p2pHost,p2pPort), client.LocalPort())
	key := GetDeviceKey(opts.DeviceUsername,opts.DevicePassword,randsalt)
	identify, pcsID, clientID := formatIdentify(aid), dmssHex(16), dmssHex(16)+":554"
	created := nowAdjusted().Unix()
	var channelSeq uint32
	var channel *Response
	for attempt:=0; attempt<3; attempt++ {
		nonce := int32(binary.BigEndian.Uint32(RandomBytes(4)))
		encryptedAddr, e := EncryptAddr(key,int(nonce),localAddr); if e != nil { return nil,e }
		auth := GetDeviceAuthAt(opts.DeviceUsername,key,int(nonce),randsalt,encryptedAddr,created)
		body := fmt.Sprintf("<body>%s<Identify>%s</Identify><IpEncrptV2>true</IpEncrptV2><NatValueT>0</NatValueT><version>6.7.15</version><sVersion>1.1.0</sVersion><LocalAddr>%s</LocalAddr><Pid>0</Pid><ClientId>%s</ClientId></body>",auth,identify,encryptedAddr,clientID)
		reqOpts := RequestOptions{PCSRequestID:pcsID}
		if attempt>0 { reqOpts.Sequence=channelSeq; reqOpts.ReuseSequence=true }
		seq, sendErr := client.RequestWithOptions("/device/"+opts.Serial+"/p2p-channel",body,reqOpts)
		if sendErr != nil { return nil,fmt.Errorf("DMSS p2p-channel: %w",sendErr) }
		if attempt==0 { channelSeq=seq }
		oldTimeout:=client.timeout
		client.timeout=600*time.Millisecond
		channel,err=client.ReadFinal(channelSeq)
		client.timeout=oldTimeout
		if err==nil { break }
		if err==ErrAuthenticationFailed { return nil,err }
		if attempt==2 { return nil,fmt.Errorf("DMSS channel acknowledgement after retransmits: %w",err) }
		opts.trace("DMSS p2p-channel retransmit %d/2",attempt+1)
	}
	stage("P2P_CHANNEL")
	if channel.Code != 200 { return nil,fmt.Errorf("DMSS channel HTTP %d: %w",channel.Code,ErrInvalidResponse) }
	deviceLocal, devicePublic := channel.Body["body/LocalAddr"],channel.Body["body/PubAddr"]
	if deviceLocal == "" || devicePublic == "" { return nil,fmt.Errorf("DMSS channel omitted address: %w",ErrInvalidResponse) }
	if rawNonce:=channel.Body["body/Nonce"]; rawNonce!="" {
		if n,e:=strconv.Atoi(rawNonce); e==nil { deviceLocal,err=DecryptAddr(key,n,deviceLocal); if err!=nil { return nil,fmt.Errorf("DMSS LocalAddr decrypt: %w",ErrAuthenticationFailed) } }
	}
	natValue,_:=strconv.Atoi(channel.Body["body/NatValueT"])
	stage("DIRECT_MEDIA")
	if strings.Contains(strings.ToLower(channel.Body["body/Policy"]), "tcprelay") {
		stage("TCP_RELAY")
		relay, relayErr := requestTCPRelay(client, opts, key, randsalt, rtspPort)
		if relayErr == nil {
			return &HandshakeResult{TCPRelay:relay, RTSPPort:rtspPort, Transport:"tcp", Profile:ProfileDMSS}, nil
		}
		if relayErr == ErrAuthenticationFailed { return nil, relayErr }
		opts.trace("DMSS TCP relay unavailable; continuing with direct STUN: %s", relayErr)
	}
	session,peer,err:=performDMSSDirectHandshake(client,aid,devicePublic,deviceLocal,natValue,opts)
	if err!=nil { return nil,fmt.Errorf("DMSS direct media: %w",err) }
	go sendDMSSLocalChannel(opts,randsalt,key)
	opts.trace("DMSS direct path established via %s",peer)
	return &HandshakeResult{Client:client,Session:session,RTSPPort:rtspPort,Transport:"direct"},nil
}

func sendDMSSLocalChannel(opts HandshakeOptions,salt string,key []byte) {
	c,err:=NewUDPClientPortProfile(2*time.Second,0,ProfileDMSS); if err!=nil{return}; defer c.Close()
	if c.Connect(DMSSMainServer,DMSSMainPort)!=nil{return}
	nonce:=int32(binary.BigEndian.Uint32(RandomBytes(4)))
	auth:=GetDeviceAuth(opts.DeviceUsername,key,int(nonce),salt,"")
	seq,err:=c.RequestWithOptions("/device/"+opts.Serial+"/local-channel","<body>"+auth+"</body>",RequestOptions{Method:"NFGET"})
	if err==nil { _,_=c.ReadFinal(seq) }
}

func performDMSSDirectHandshake(client *UDPClient,aid []byte,publicAddress,localAddress string,natValue int,opts HandshakeOptions)(*ptcp.Session,*net.UDPAddr,error) {
	device,err:=net.ResolveUDPAddr("udp4",publicAddress)
	if err!=nil || device.IP.To4()==nil || device.Port==0{return nil,nil,ErrInvalidResponse}
	local:=dmssLocalEndpoint(localAddress)
	inverted:=make([]byte,len(aid)); for i,b:=range aid { inverted[i]=^b }
	cookie,transID:=RandomBytes(4),RandomBytes(12)
	step:=natValue; if step<1 || step>8 { step=1 }
	var response []byte; var peer *net.UDPAddr
	sendBurst:=func(){
		base,e:=buildPunchProbe(cookie,transID,inverted,device.String()); if e==nil { _=client.Send(base) }
		for off:=0;off<=64;off+=step {
			port:=device.Port+off; if port<1 || port>65535 {continue}
			target:=&net.UDPAddr{IP:append(net.IP(nil),device.IP...),Port:port}
			packet,e:=buildPunchProbe(cookie,transID,inverted,target.String()); if e==nil {_=client.SendTo(packet,target)}
		}
		if local!=nil && !sameUDPAddr(local,device) {
			packet,e:=buildPunchProbe(cookie,transID,inverted,local.String()); if e==nil {_=client.SendTo(packet,local)}
		}
	}
	for attempt:=0;attempt<8 && response==nil;attempt++ {
		sendBurst(); deadline:=time.Now().Add(350*time.Millisecond)
		for time.Now().Before(deadline) {
			packet,from,e:=client.RecvFrom(time.Until(deadline)); if e!=nil {break}
			if len(packet)<20 || from==nil {continue}
			if packet[0]==0xFE && packet[1]==0xFE {response,peer=packet,from;break}
			if packet[0]==0xFF && packet[1]==0xFE {
				reply:=[]byte{0xFE,0xFE,0xFF,0xE7}
				if len(packet)>=8 {reply=append(reply,packet[4:8]...)} else {reply=append(reply,cookie...)}
				if len(packet)>=20 {reply=append(reply,packet[8:20]...)} else {reply=append(reply,transID...)}
				reply=append(reply,0x7F,0xD6,0xFF,0xF7); reply=append(reply,inverted...)
				if len(packet)>=40 {reply=append(reply,0xFF,0xFB,0xFF,0xF7,0xFF,0xFE);reply=append(reply,packet[34:40]...)}
				for n:=0;n<3;n++ {_=client.SendTo(reply,from)}
				response,peer=packet,from;break
			}
		}
	}
	if response==nil || peer==nil {return nil,nil,ErrTimeout}
	if len(response)<20 {return nil,nil,ErrInvalidResponse}
	if err=client.Connect(peer.IP.String(),peer.Port);err!=nil{return nil,nil,err}
	confirm:=[]byte{0xFE,0xFE,0xFF,0xF3};confirm=append(confirm,cookie...);confirm=append(confirm,response[8:20]...)
	confirm=append(confirm,0x7F,0xD6,0xFF,0xF7);confirm=append(confirm,inverted...)
	for n:=0;n<5;n++ {if err=client.Send(confirm);err!=nil{return nil,nil,err}}
	drainUntil:=time.Now().Add(200*time.Millisecond)
	for time.Now().Before(drainUntil) {
		_,_,drainErr:=client.RecvFrom(time.Until(drainUntil))
		if drainErr!=nil { break }
	}
	session:=ptcp.NewSession();syncPacket:=session.Send(ptcp.NewSyncBody())
	if err=client.Send(syncPacket.Serialize());err!=nil{return nil,nil,err}
	deadline:=time.Now().Add(2*time.Second)
	for time.Now().Before(deadline) {
		raw,e:=client.ReadRaw(time.Until(deadline));if e!=nil{break}
		packet,e:=ptcp.ParsePacket(raw);if e!=nil{continue}
		session.Recv(packet)
		if packet.Body.Type==ptcp.BodyTypeSync{return session,peer,nil}
	}
	opts.trace("DMSS PTCP SYNC acknowledgement not received in early window; keeping punched path")
	return session,peer,nil
}
