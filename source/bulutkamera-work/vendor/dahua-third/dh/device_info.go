package dh

import (
    "encoding/xml"
    "errors"
    "fmt"
    "io"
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
        // Parse the metadata body independently: the general response parser
        // historically overwrote consecutive XML character-data tokens.
        normalized:=strings.ReplaceAll(string(raw),"\r\n","\n")
        _,body,found:=strings.Cut(normalized,"\n\n")
        if found && strings.TrimSpace(body)!="" {
            fields,valid:=parseDeviceInfoXML(body)
            if !valid {r.Body=nil} else {r.Body=fields}
        }
        if !hasInfoFields(r.Body) { // late /probe reply must not terminate Info
            for key,v:=range r.Headers {if strings.EqualFold(key,"CSeq") && v==expected {return r,true,nil}}
            return nil,false,nil
        }
        return r,true,nil
    }
    trimmed:=strings.TrimSpace(string(raw))
    if !strings.HasPrefix(trimmed,"<") {return nil,false,nil}
    fields,valid:=parseDeviceInfoXML(trimmed)
    if !valid {return nil,false,nil}
    if !hasInfoFields(fields) {return nil,false,nil}
    return &Response{Body:fields},true,nil
}

// Device metadata is small and arrives in a single bounded UDP datagram.
// Preserve consecutive CharData (including CDATA) without weakening the
// response status or CSeq checks above. Never accept a partial XML document.
func parseDeviceInfoXML(body string)(map[string]string,bool) {
    decoder:=xml.NewDecoder(strings.NewReader(body))
    fields:=make(map[string]string)
    type element struct {name,text string}
    var stack []element
    roots:=0
    for {
        token,err:=decoder.Token()
        if err==io.EOF {return fields,roots==1 && len(stack)==0}
        if err!=nil {return nil,false}
        switch v:=token.(type) {
        case xml.StartElement:
            if len(stack)==0 {
                roots++
                if roots!=1 || (!strings.EqualFold(v.Name.Local,"body") && !strings.EqualFold(v.Name.Local,"info")) {return nil,false}
            }
            if len(stack)>=32 {return nil,false}
            stack=append(stack,element{name:strings.ToLower(v.Name.Local)})
        case xml.CharData:
            if len(stack)>0 {stack[len(stack)-1].text+=string(v)} else if strings.TrimSpace(string(v))!="" {return nil,false}
        case xml.EndElement:
            if len(stack)==0 {return nil,false}
            names:=make([]string,len(stack))
            for i,e:=range stack {names[i]=e.name}
            key:=strings.Join(names,"/")
            value:=strings.TrimSpace(stack[len(stack)-1].text)
            stack=stack[:len(stack)-1]
            if value!="" {
                if key=="info" || key=="body/info" {
                    value=strings.Join(strings.Fields(value),"")
                    if old,exists:=fields[key];exists && old!=value {return nil,false}
                }
                fields[key]=value
            }
        }
    }
}

func hasInfoFields(fields map[string]string) bool {
    for k,v:=range fields {
        if strings.TrimSpace(v)=="" {continue}
        key:=strings.ToLower(k)
        if key=="info" || key=="body/info" || key=="body/rtspport" || key=="body/httpport" || key=="body/privport" {return true}
    }
    return false
}

var (
    errDeviceInfoIncomplete = fmt.Errorf("%w: metadata received without RandSalt",ErrDeviceInfoUnavailable)
    errDeviceInfoMalformed = fmt.Errorf("%w: invalid encrypted metadata",ErrDeviceInfoUnavailable)
)

func readDeviceInfo(c *UDPClient,expected uint32,timeout time.Duration,requireSalt bool)(*Response,error) {
    return awaitDeviceInfo(c.ReadRaw,c.formatCSeq(expected),timeout,requireSalt)
}

// A successful status or a port list alone is not a Type-1 challenge.
// Continue within the original deadline until trustworthy metadata arrives.
// No additional login attempt, downgrade, or authorization override is made.
func awaitDeviceInfo(read func(time.Duration)([]byte,error),expected string,timeout time.Duration,requireSalt bool)(*Response,error) {
    deadline:=time.Now().Add(timeout)
    lastErr:=ErrDeviceInfoUnavailable
    for time.Now().Before(deadline) {
        raw,err:=read(time.Until(deadline))
        if err!=nil {if transportTimeout(err) {return nil,lastErr};return nil,err}
        response,ok,err:=parseDeviceInfoReply(raw,expected)
        if err!=nil {return nil,err}
        if !ok {continue}
        if !requireSalt {return response,nil}
        _,status:=devicePortsFromInfo(response)
        if status==nil {return response,nil}
        // An invalid blob is more diagnostic than an empty late ACK.
        if !errors.Is(lastErr,errDeviceInfoMalformed) {lastErr=status}
    }
    return nil,lastErr
}

type devicePorts struct { rtsp,http,priv uint32; salt string }
func portsFromInfo(response *Response) devicePorts {
    p,_:=devicePortsFromInfo(response)
    return p
}
func devicePortsFromInfo(response *Response) (devicePorts,error) {
    p:=devicePorts{rtsp:554,http:80,priv:37777}
    if response==nil {return p,errDeviceInfoIncomplete}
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
        } else {return p,errDeviceInfoMalformed}
    }
    if strings.TrimSpace(p.salt)=="" {return p,errDeviceInfoIncomplete}
    return p,nil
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
    r,err:=readDeviceInfo(c,seq,discoveryBudget,opts.RequireDeviceAuth)
    if errors.Is(err,errDeviceInfoMalformed) {opts.trace("handshake stage %s","DEVICE_INFO_INVALID")}
    if errors.Is(err,errDeviceInfoIncomplete) {opts.trace("handshake stage %s","DEVICE_INFO_INCOMPLETE")}
    if errors.Is(err,ErrAuthenticationFailed) {return devicePorts{},ErrProfileAuthorizationRejected}
    if err!=nil && (!opts.ForceLegacyAuth || !errors.Is(err,ErrDeviceInfoUnavailable)) {return devicePorts{},err}
    if err!=nil && opts.RequireDeviceAuth {return devicePorts{},ErrDeviceInfoUnavailable}
    p:=portsFromInfo(r)
    if opts.RequireDeviceAuth && (opts.DeviceUsername=="" || opts.DevicePassword=="" || p.salt=="") {return devicePorts{},ErrDeviceInfoUnavailable}
    return p,nil
}
