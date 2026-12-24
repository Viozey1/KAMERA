package dh

import (
    "errors"
    "sync"
)

type mediaAttempt func() (*HandshakeResult,error)
type mediaOutcome struct { result *HandshakeResult; err error }

func hasTransport(order []string, transport string) bool {
    for _,v := range order { if v==transport { return true } }
    return false
}
func removeUDPPaths(order []string) []string {
    var remaining []string
    for _,v := range order { if v!="direct" && v!="udp" { remaining=append(remaining,v) } }
    return remaining
}

func serializeMediaTrace(opts HandshakeOptions) HandshakeOptions {
    if opts.Trace == nil { return opts }
    trace := opts.Trace
    var mu sync.Mutex
    opts.Trace = func(f string,args ...any) { mu.Lock(); defer mu.Unlock(); trace(f,args...) }
    return opts
}

// The two already authorized candidates use separate sockets and cannot
// consume each other's datagrams. Both attempts have bounded network reads.
// The first completed media session wins, but no media is exposed until the
// other candidate has settled: an explicit authorization rejection from
// either path always overrides success. This is parallel preparation rather
// than opening two application sessions or bypassing a relay grant.
func raceAuthorizedMedia(direct,relay mediaAttempt, discard func(*HandshakeResult)) (*HandshakeResult,error) {
    results := make(chan mediaOutcome,2)
    start := func(open mediaAttempt) { go func(){ result,err := open(); results<-mediaOutcome{result,err} }() }
    start(direct); start(relay)
    first,second := <-results,<-results
    if isAuthorizationFailure(first.err) || isAuthorizationFailure(second.err) {
        if first.result!=nil { discard(first.result) }
        if second.result!=nil { discard(second.result) }
        if isAuthorizationFailure(first.err) { return nil,first.err }
        return nil,second.err
    }
    for _,v := range []mediaOutcome{first,second} {
        if v.err==nil && v.result!=nil {
            other := second
            if v.result==second.result { other=first }
            if other.result!=nil && other.result!=v.result { discard(other.result) }
            return v.result,nil
        }
    }
    if first.result!=nil { discard(first.result) }
    if second.result!=nil { discard(second.result) }
    err := errors.Join(first.err,second.err)
    if err==nil { err=ErrInvalidResponse }
    return nil,err
}

func discardPreparedMedia(result *HandshakeResult) {
    if result.Client!=nil { _ = result.Client.Close() }
    if result.TCPRelay!=nil { _ = result.TCPRelay.Close() }
    if result.RelayToken!="" { UnbindRelayAgent(result.RelayAgentHost,result.RelayAgentPort,result.RelayToken,result.Profile) }
}
