package dh

import (
    "crypto/aes"
    "crypto/cipher"
    "encoding/base64"
    "errors"
    "testing"
    "time"
)

func TestDeviceInfoRawAndNumberedMetadata(t *testing.T) {
    // Synthetic plaintext, not a real camera.
    plain:=[]byte(`{"randsalt":"synthetic","rtspport":"8554","httpport":8080,"privport":"37778","tlsprivport":"invalid"}`)
    block,err:=aes.NewCipher(deviceInfoKey)
    if err!=nil {t.Fatal(err)}
    encrypted:=make([]byte,len(plain))
    cipher.NewOFB(block,deviceInfoIV).XORKeyStream(encrypted,plain)
    info:=base64.StdEncoding.EncodeToString(encrypted)
    for _,raw:=range []string{
        "<body><Info>"+info+"</Info><httpport>8888</httpport></body>",
        "<body><Info>"+info[:len(info)/2]+"<![CDATA["+info[len(info)/2:]+"]]></Info></body>",
        "HTTP/1.1 200 OK\r\nCSeq: 9\r\n\r\n<body><Info>"+info[:len(info)/2]+"<![CDATA[\n"+info[len(info)/2:]+"]]></Info></body>",
        "HTTP/1.1 200 OK\r\n\r\n<body><Info>"+info+"</Info></body>",
        "HTTP/1.1 200 OK\r\nCSeq: 9\r\n\r\n<body><Info>"+info+"</Info></body>",
    } {
        r,ok,err:=parseDeviceInfoReply([]byte(raw),"9")
        if err!=nil || !ok {t.Fatalf("Info not parsed: %v",err)}
        ports:=portsFromInfo(r)
        if ports.salt!="synthetic" || ports.rtsp!=8554 || ports.http!=8080 || ports.priv!=37778 {t.Fatalf("wrong ports: %v",ports)}
    }
}
func TestDeviceInfoDoesNotAcceptStaleOrDeniedResponse(t *testing.T) {
    if _,ok,err:=parseDeviceInfoReply([]byte("HTTP/1.1 200 OK\r\nCSeq: 8\r\n\r\n<body><Info>x</Info></body>"),"9");ok || err!=nil {t.Fatal("stale Info accepted")}
    if _,ok,err:=parseDeviceInfoReply([]byte("HTTP/1.1 200 OK\r\n\r\n<body></body>"),"9");ok || err!=nil {t.Fatal("unnumbered probe ACK accepted as Info")}
    if _,ok,err:=parseDeviceInfoReply([]byte("HTTP/1.1 403 Forbidden\r\nCSeq: 8\r\n\r\n<body><Info>x</Info></body>"),"9");ok || !errors.Is(err,ErrAuthenticationFailed) {t.Fatal("explicit permission denial ignored")}
}

func syntheticInfo(t *testing.T,plain string) string {
    t.Helper()
    block,err:=aes.NewCipher(deviceInfoKey)
    if err!=nil {t.Fatal(err)}
    encrypted:=make([]byte,len(plain))
    cipher.NewOFB(block,deviceInfoIV).XORKeyStream(encrypted,[]byte(plain))
    return base64.StdEncoding.EncodeToString(encrypted)
}

func infoReader(packets ...string) func(time.Duration)([]byte,error) {
    return func(_ time.Duration)([]byte,error) {
        if len(packets)==0 {return nil,ErrTimeout}
        raw:=packets[0]
        packets=packets[1:]
        return []byte(raw),nil
    }
}

func TestType1MetadataWaitsForCompleteChallenge(t *testing.T) {
    valid:=syntheticInfo(t,`{"randsalt":"synthetic","rtspport":8554}`)
    read:=infoReader(
        "HTTP/1.1 200 OK\r\nCSeq: 9\r\n\r\n<body></body>",
        "HTTP/1.1 200 OK\r\nCSeq: 9\r\n\r\n<body><rtspport>554</rtspport></body>",
        "<body><Info>!</Info></body>",
        "HTTP/1.1 200 OK\r\nCSeq: 8\r\n\r\n<body><Info>"+valid+"</Info></body>",
        "HTTP/1.1 200 OK\r\nCSeq: 9\r\n\r\n<body><Info>"+valid+"</Info></body>",
    )
    result,err:=awaitDeviceInfo(read,"9",time.Second,true)
    if err!=nil || result==nil {t.Fatalf("valid metadata not reached: %v",err)}
    if p:=portsFromInfo(result);p.salt!="synthetic" || p.rtsp!=8554 {t.Fatal("incorrect metadata")}
}

func TestType1MetadataRejectsMissingInvalidAndDenied(t *testing.T) {
    blank:=syntheticInfo(t,`{"randsalt":"   ","rtspport":554}`)
    for _,tt:=range []struct{name string; packets []string; want error}{
        {"no response",nil,ErrDeviceInfoUnavailable},
        {"ack only",[]string{"HTTP/1.1 200 OK\r\nCSeq: 9\r\n\r\n"},errDeviceInfoIncomplete},
        {"invalid blob",[]string{"<body><Info>!</Info></body>"},errDeviceInfoMalformed},
        {"blank salt",[]string{"<body><Info>"+blank+"</Info></body>"},errDeviceInfoIncomplete},
        {"auth denied after incomplete",[]string{"<body><Info>!</Info></body>","HTTP/1.1 403 Forbidden\r\n\r\n"},ErrAuthenticationFailed},
    } {
        t.Run(tt.name,func(t *testing.T){
            r,err:=awaitDeviceInfo(infoReader(tt.packets...),"9",time.Second,true)
            if r!=nil || !errors.Is(err,tt.want) {t.Fatalf("unexpected status: %v",err)}
        })
    }
}

func TestLegacyMetadataAcknowledgementStillAccepted(t *testing.T) {
    result,err:=awaitDeviceInfo(infoReader("HTTP/1.1 200 OK\r\nCSeq: 9\r\n\r\n"),"9",time.Second,false)
    if result==nil || err!=nil {t.Fatalf("legacy behavior changed: %v",err)}
}

func TestMetadataXMLRejectsMalformedAndConflictingInfo(t *testing.T) {
    for _,raw:=range []string{
        "<body><Info>abc</body>",
        "<body><Info>abc</Info><INFO>def</INFO></body>",
        "<body><Info>abc</Info></body><body><Info>def</Info></body>",
    } {
        if _,ok,err:=parseDeviceInfoReply([]byte(raw),"9");ok || err!=nil {t.Fatal("invalid metadata accepted")}
    }
}
