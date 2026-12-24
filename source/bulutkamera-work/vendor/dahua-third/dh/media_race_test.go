package dh

import (
    "errors"
    "testing"
    "time"
)

func TestParallelMediaDiscardsLosingSession(t *testing.T) {
    started:=make(chan string,2)
    direct:=&HandshakeResult{Transport:"direct"}
    relay:=&HandshakeResult{Transport:"udp"}
    releaseDirect:=make(chan struct{})
    releaseRelay:=make(chan struct{})
    type outcome struct{ result *HandshakeResult; err error }
    done:=make(chan outcome,1)
    discarded:=make(chan *HandshakeResult,2)
    go func(){
        r,e:=raceAuthorizedMedia(func()(*HandshakeResult,error){started<-"direct";<-releaseDirect;return direct,nil},
            func()(*HandshakeResult,error){started<-"relay";<-releaseRelay;return relay,nil},
            func(r *HandshakeResult){discarded<-r})
        done<-outcome{r,e}
    }()
    // Both functions must be entered before either may finish.
    for i:=0;i<2;i++ { select {case <-started: case <-time.After(time.Second): t.Fatal("media candidates were not started concurrently")} }
    close(releaseRelay)
    // The first candidate can finish but the explicit authorization result
    // of the other is still outstanding.
    select {case <-done: t.Fatal("exposed media before both authorization results"); case <-time.After(10*time.Millisecond):}
    close(releaseDirect)
    select {
    case got:=<-done:
        if got.err!=nil || (got.result!=relay && got.result!=direct) {t.Fatalf("unexpected result %v %v",got.result,got.err)}
        if loser:=<-discarded;loser==got.result || (loser!=direct && loser!=relay) {t.Fatal("wrong session discarded")}
    case <-time.After(time.Second):t.Fatal("parallel negotiation hung")
    }
}

func TestParallelMediaDenialOverridesSuccess(t *testing.T) {
    direct:=&HandshakeResult{Transport:"direct"}
    discarded:=0
    got,err:=raceAuthorizedMedia(func()(*HandshakeResult,error){return direct,nil},func()(*HandshakeResult,error){return nil,ErrAuthenticationFailed},func(r *HandshakeResult){if r==direct {discarded++}})
    if got!=nil || !errors.Is(err,ErrAuthenticationFailed) || discarded!=1 {t.Fatalf("authorization ignored: %v",err)}
}
func TestParallelMediaRetainsRelayJoinFailure(t *testing.T) {
    got,err:=raceAuthorizedMedia(func()(*HandshakeResult,error){return nil,ErrTimeout},func()(*HandshakeResult,error){return nil,relayJoinUnconfirmed(ErrTimeout)},func(*HandshakeResult){t.Fatal("unexpected cleanup")})
    if got!=nil || !errors.Is(err,ErrRelayJoinUnconfirmed) {t.Fatalf("busy result lost: %v",err)}
}
