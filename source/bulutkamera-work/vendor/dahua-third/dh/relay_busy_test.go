package dh

import (
    "errors"
    "testing"
    "time"
)

func TestRelayJoinRetriesFreshAttemptsOnlyAfterWait(t *testing.T) {
    current:=time.Unix(0,0)
    calls:=0
    var waits []time.Duration
    result,err:=retryRelayJoin(HandshakeOptions{},func(HandshakeOptions)(*HandshakeResult,error){
        calls++
        if calls<3 { return nil,relayJoinUnconfirmed(ErrTimeout) }
        return &HandshakeResult{Transport:"udp"},nil
    },func()time.Time{return current},func(d time.Duration){waits=append(waits,d);current=current.Add(d)})
    if err!=nil || result.Transport!="udp" || calls!=3 || len(waits)!=2 || waits[0]!=4*time.Second || waits[1]!=4*time.Second { t.Fatalf("unexpected retry: calls=%d waits=%v err=%v",calls,waits,err) }
}

func TestRelayJoinRetryBudgetAndDenial(t *testing.T) {
    current:=time.Unix(0,0)
    calls:=0
    _,err:=retryRelayJoin(HandshakeOptions{},func(HandshakeOptions)(*HandshakeResult,error){calls++;return nil,relayJoinUnconfirmed(ErrTimeout)},func()time.Time{return current},func(d time.Duration){current=current.Add(d)})
    if !errors.Is(err,ErrRelayJoinUnconfirmed) || calls!=9 || current.Sub(time.Unix(0,0))!=32*time.Second { t.Fatalf("budget calls=%d err=%v",calls,err) }
    for _,failure:=range []error{ErrAuthenticationFailed,ErrProfileAuthorizationRejected,ErrTimeout,errors.Join(ErrRelayJoinUnconfirmed,ErrAuthenticationFailed)} {
        calls=0
        _,err=retryRelayJoin(HandshakeOptions{},func(HandshakeOptions)(*HandshakeResult,error){calls++;return nil,failure},func()time.Time{return current},func(time.Duration){t.Fatal("unexpected retry")})
        if calls!=1 || !errors.Is(err,failure) { t.Fatalf("retried terminal error: %v",err) }
    }
}
