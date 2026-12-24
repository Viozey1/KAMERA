package dh

import (
    "context"
    "errors"
    "fmt"
    "net"
    "strconv"
    "strings"
    "time"
)

const discoveryBudget = 12*time.Second
type cloudDiscovery struct { profile, host string; port int; err error }

func cloudEndpoint(profile string)(string,int) {
    if profile==ProfileDMSS { return DMSSMainServer,DMSSMainPort }
    return MainServer,MainPort
}
func connectDiscovery(ctx context.Context,c *UDPClient,host string,port int) error {
    if ctx.Err()!=nil { return ErrTimeout }
    if ip:=net.ParseIP(host);ip!=nil { return c.Connect(host,port) }
    ips,err:=net.DefaultResolver.LookupIPAddr(ctx,host)
    if err!=nil { if ctx.Err()!=nil { return ErrTimeout };return err }
    for _,ip:=range ips { if ip.IP.To4()!=nil { return c.Connect(ip.IP.String(),port) } }
    return ErrInvalidResponse
}
func discoveryRequest(ctx context.Context,c *UDPClient,path string,options RequestOptions,limit time.Duration)(*Response,error) {
    deadline,_:=ctx.Deadline()
    remaining:=time.Until(deadline)
    if remaining<=0 { return nil,ErrTimeout }
    if limit>0 && limit<remaining { remaining=limit }
    c.timeout=remaining
    seq,err:=c.RequestWithOptions(path,"",options)
    if err!=nil { return nil,err }
    return c.ReadFinal(seq)
}

// Like the verified v0.2.1 flow, reserve the majority of the bounded window
// for serial lookup and the selected device server. No device credentials or
// media grant requests are sent during these parallel profile probes.
func discoverOne(ctx context.Context,serial,profile string)(out cloudDiscovery) {
    out.profile=profile
    host,port:=cloudEndpoint(profile)
    newClient:=func()(*UDPClient,error){
        client,err:=NewUDPClientPortProfile(discoveryBudget,0,profile)
        if err!=nil { return nil,err }
        if err=connectDiscovery(ctx,client,host,port);err!=nil { _=client.Close();return nil,err }
        return client,nil
    }
    c,err:=newClient()
    if err!=nil { out.err=err;return }
    defer func(){if c!=nil {_ = c.Close()}}()
    warmup:="/probe/p2psrv"
    if profile==ProfileDMSS {warmup="/online/stun"}
    _,err=discoveryRequest(ctx,c,warmup,RequestOptions{Warmup:profile==ProfileDMSS},discoveryBudget/4)
    if err!=nil {
        if errors.Is(err,ErrAuthenticationFailed) { out.err=ErrProfileAuthorizationRejected;return }
        _=c.Close()
        c,err=newClient()
        if err!=nil {out.err=err;return}
    }
    lookup,err:=discoveryRequest(ctx,c,"/online/p2psrv/"+serial,RequestOptions{},0)
    if err!=nil {
        switch {case errors.Is(err,ErrAuthenticationFailed):out.err=ErrProfileAuthorizationRejected
        case strings.Contains(err.Error(),"cloud HTTP 404"):out.err=ErrDeviceNotFound
        default:out.err=err}
        return
    }
    out.host,out.port,err=splitHostPort(lookup.Body["body/US"])
    if err!=nil {out.err=ErrDeviceNotFound;return}
    // The device probe has an independent socket, never the future data port.
    device,err:=NewUDPClientPortProfile(discoveryBudget,0,profile)
    if err!=nil {out.err=err;return}
    defer device.Close()
    if err=connectDiscovery(ctx,device,out.host,out.port);err!=nil {out.err=err;return}
    _,err=discoveryRequest(ctx,device,"/probe/device/"+serial,RequestOptions{},0)
    if errors.Is(err,ErrAuthenticationFailed) {err=ErrProfileAuthorizationRejected}
    out.err=err
    return
}

func discoverCloudProfiles(serial string,profiles []string, probe func(context.Context,string,string)cloudDiscovery) []cloudDiscovery {
    ctx,cancel:=context.WithTimeout(context.Background(),discoveryBudget)
    defer cancel()
    type indexed struct {index int; result cloudDiscovery}
    done:=make(chan indexed,len(profiles))
    for i,p:=range profiles { go func(i int,p string){done<-indexed{i,probe(ctx,serial,p)}}(i,p) }
    out:=make([]cloudDiscovery,len(profiles))
    for i,p:=range profiles {out[i]=cloudDiscovery{profile:p,err:ErrTimeout}}
    for range profiles {
        select {case r:=<-done:out[r.index]=r.result
        case <-ctx.Done():return out}
    }
    return out
}

func discoveryFor(opts HandshakeOptions,profile string)(cloudDiscovery,error) {
    if opts.discovered!=nil && opts.discovered.profile==profile {return *opts.discovered,nil}
    results:=discoverCloudProfiles(opts.Serial,[]string{profile},discoverOne)
    if len(results)!=1 {return cloudDiscovery{},ErrInvalidResponse}
    return results[0],results[0].err
}

// Selected cloud profiles remain in reference preference order, not in the
// order DNS happened to finish. Only a discovered profile is negotiated.
func handshakeDiscovered(opts HandshakeOptions, results []cloudDiscovery, open func(HandshakeOptions)(*HandshakeResult,error)) (*HandshakeResult,error) {
    var failures []error
    var connectionFailures []error
    for i:=range results {
        candidate:=results[i]
        if candidate.err!=nil { failures=append(failures,fmt.Errorf("%s discovery: %w",candidate.profile,candidate.err));continue }
        attempt:=opts
        attempt.AppProfile=candidate.profile
        attempt.discovered=&candidate
        result,err:=open(attempt)
        if err==nil {return result,nil}
        if errors.Is(err,ErrAuthenticationFailed) || errors.Is(err,ErrRelayJoinUnconfirmed) {return nil,err}
        connectionFailures=append(connectionFailures,fmt.Errorf("%s connection: %w",candidate.profile,err))
        if !errors.Is(err,ErrProfileAuthorizationRejected) && !errors.Is(err,ErrDeviceInfoUnavailable) && !errors.Is(err,ErrDeviceNotFound) && !transportTimeout(err) {return nil,err}
    }
    if len(connectionFailures)>0 {return nil,errors.Join(connectionFailures...)}
    if len(failures)==0 {return nil,ErrDeviceNotFound}
    return nil,errors.Join(failures...)
}

func validatedPort(raw string) uint32 {
    port,err:=strconv.Atoi(strings.TrimSpace(raw))
    if err!=nil || port<1 || port>65535 {return 0}
    return uint32(port)
}
