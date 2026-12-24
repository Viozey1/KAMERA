package dh

import (
    "encoding/xml"
    "errors"
    "fmt"
    "strings"
    "time"
)

// Metadata and authentication are separate: the device Info response may be
// unnumbered or raw XML on older cloud nodes. It never authorizes media.
// An explicit HTTP denial remains terminal and a mismatched CSeq is ignored.
func parseDeviceInfoReply(raw []byte,expected string)(*Response,bool,error) {
    if authorizationDenied(raw) {return nil,false,ErrAuthenticationFailed}
    r,err:=ParseResponse(string(raw))
    if err==nil {
        if !strings.HasPrefix(r.Version,"HTTP/") && !strings.HasPrefix(r.Version,"DHP2P/") && !strings.HasPrefix(r.Version,"DHHTTP/") {return nil,false,nil}
        for key,v:=range r.Headers {if strings.EqualFold(key,"CSeq") && v!=expected {return nil,false,nil}}
        if r.Code>=100 && r.Code<200 {return nil,false,nil}
        if r.Code==404 {return nil,false,ErrDeviceInfoUnavailable}
        if r.Code<200 || r.Code>=300 {return nil,false,fmt.Errorf("device Info HTTP %d",r.Code)}
        if !hasInfoFields(r.Body) { // late /probe reply must not terminate Info
            for key,v:=range r.Headers {if strings.EqualFold(key,"CSeq") && v==expected {return r,true,nil}}
            return nil,false,nil
        }
        return r,true,nil
    }
    trimmed:=strings.TrimSpace(string(raw))
    if !strings.HasPrefix(trimmed,"<") {return nil,false,nil}
    var check struct {XMLName xml.Name}
    if xml.Unmarshal([]byte(trimmed),&check)!=nil {return nil,false,nil}
    if !strings.EqualFold(check.XMLName.Local,"body") && !strings.EqualFold(check.XMLName.Local,"Info") {return nil,false,nil}
    fields:=parseXMLBody(trimmed)
    if !hasInfoFields(fields) {return nil,false,nil}
    return &Response{Body:fields},true,nil
}

func hasInfoFields(fields map[string]string) bool {
    for k,v:=range fields {
        if strings.TrimSpace(v)=="" {continue}
        key:=strings.ToLower(k)
        if key=="info" || key=="body/info" || key=="body/rtspport" || key=="body/httpport" || key=="body/privport" {return true}
    }
    return false
}

func readDeviceInfo(c *UDPClient,expected uint32,timeout time.Duration)(*Response,error) {
    deadline:=time.Now().Add(timeout)
    for time.Now().Before(deadline) {
        raw,err:=c.ReadRaw(time.Until(deadline))
        if err!=nil {if transportTimeout(err) {return nil,ErrDeviceInfoUnavailable};return nil,err}
        response,ok,err:=parseDeviceInfoReply(raw,c.formatCSeq(expected))
        if err!=nil {return nil,err}
        if ok {return response,nil}
    }
    return nil,ErrDeviceInfoUnavailable
}

type devicePorts struct { rtsp,http,priv uint32; salt string }
func portsFromInfo(response *Response) devicePorts {
    p:=devicePorts{rtsp:554,http:80,priv:37777}
    if response==nil {return p}
    var encoded string
    for key,value:=range response.Body {
        switch strings.ToLower(key) {
        case "info","body/info":encoded=value
        case "body/rtspport":if n:=validatedPort(value);n!=0 {p.rtsp=n}
        case "body/httpport":if n:=validatedPort(value);n!=0 {p.http=n}
        case "body/privport":if n:=validatedPort(value);n!=0 {p.priv=n}
        }
    }
    if encoded!="" {
        if info,err:=DecryptDeviceInfo(encoded);err==nil {
            p.salt=info.RandSalt
            if info.RTSPPort>0 && info.RTSPPort<=65535 {p.rtsp=uint32(info.RTSPPort)}
            if info.HTTPPort>0 && info.HTTPPort<=65535 {p.http=uint32(info.HTTPPort)}
            if info.PrivPort>0 && info.PrivPort<=65535 {p.priv=uint32(info.PrivPort)}
        }
    }
    return p
}

func probeDeviceMetadata(opts HandshakeOptions,discovered cloudDiscovery)(devicePorts,error) {
    c,err:=NewUDPClientPortProfile(opts.Timeout,0,discovered.profile)
    if err!=nil {return devicePorts{},err}
    defer c.Close()
    if err=c.Connect(discovered.host,discovered.port);err!=nil {return devicePorts{},err}
    opts.trace("handshake stage %s","DEVICE_PROBE")
    seq,err:=c.RequestWithOptions("/probe/device/"+opts.Serial,"",RequestOptions{})
    if err!=nil {return devicePorts{},err}
    if _,err=c.ReadFinal(seq);err!=nil && !transportTimeout(err) {
        if errors.Is(err,ErrAuthenticationFailed) {return devicePorts{},ErrProfileAuthorizationRejected}
        return devicePorts{},err
    }
    opts.trace("handshake stage %s","DEVICE_INFO")
    seq,err=c.RequestWithOptions("/info/device/"+opts.Serial,"",RequestOptions{})
    if err!=nil {return devicePorts{},err}
    r,err:=readDeviceInfo(c,seq,discoveryBudget)
    if errors.Is(err,ErrAuthenticationFailed) {return devicePorts{},ErrProfileAuthorizationRejected}
    if err!=nil && (!opts.ForceLegacyAuth || !errors.Is(err,ErrDeviceInfoUnavailable)) {return devicePorts{},err}
    if err!=nil && opts.RequireDeviceAuth {return devicePorts{},ErrDeviceInfoUnavailable}
    p:=portsFromInfo(r)
    if opts.RequireDeviceAuth && (opts.DeviceUsername=="" || opts.DevicePassword=="" || p.salt=="") {return devicePorts{},ErrDeviceInfoUnavailable}
    return p,nil
}
