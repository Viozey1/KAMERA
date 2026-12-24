package dh

import (
    "errors"
    "net"
    "testing"
    "time"
)

func TestPreparedDirectProbeReadsOnlyExpectedPendingPeer(t *testing.T) {
    c:=&UDPClient{}
    p,err:=newDirectPunchPlan(make([]byte,8),"127.0.0.1:20000","127.0.0.1:21000")
    if err!=nil {t.Fatal(err)}
    device:=&net.UDPAddr{IP:net.ParseIP("127.0.0.1"),Port:20000}
    unrelated:=&net.UDPAddr{IP:net.ParseIP("127.0.0.1"),Port:22000}
    c.queuePending(unrelated,[]byte("unrelated"))
    c.queuePending(device,[]byte("selected"))
    data,peer,err:=c.readPreparedPunch(time.Second,p)
    if err!=nil || string(data)!="selected" || !sameUDPAddr(peer,device) {t.Fatalf("wrong queued response: %s %v",data,err)}
    if data,ok:=c.takePending(unrelated);!ok || string(data)!="unrelated" {t.Fatal("unrelated traffic was consumed")}
}

func TestPreparedDirectDenialWinsOverQueuedSuccess(t *testing.T) {
    c:=&UDPClient{}
    p,err:=newDirectPunchPlan(make([]byte,8),"127.0.0.1:20000","")
    if err!=nil {t.Fatal(err)}
    peer:=&net.UDPAddr{IP:net.ParseIP("127.0.0.1"),Port:20000}
    c.queuePending(peer,[]byte("success"))
    c.queuePending(peer,[]byte("HTTP/1.1 403 Forbidden\r\n\r\n"))
    if !c.pendingDirectDenial(p) {t.Fatal("queued permission denial was missed")}
    _,_,err=c.readPreparedPunch(time.Second,p)
    if !errors.Is(err,ErrAuthenticationFailed) {t.Fatalf("denial ignored: %v",err)}
}
