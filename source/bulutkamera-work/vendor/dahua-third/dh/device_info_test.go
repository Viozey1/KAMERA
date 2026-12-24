package dh

import (
    "crypto/aes"
    "crypto/cipher"
    "encoding/base64"
    "errors"
    "testing"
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
