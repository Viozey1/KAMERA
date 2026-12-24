package dh

import (
    "errors"
    "sync"
)
var ErrRelayPreparationUnavailable=errors.New("optional UDP relay preparation unavailable")

// Only discovery/agent preparation is cancellable. Once the signed device
// relay grant begins, wait for the result, including any explicit denial.
type relayPreparationGate struct {
    mu sync.Mutex
    client *UDPClient
    stopped,grant bool
}
func (g *relayPreparationGate) register(client *UDPClient) bool {
    g.mu.Lock();defer g.mu.Unlock()
    if g.stopped {return false}
    g.client=client
    return true
}
func (g *relayPreparationGate) beginGrant() bool {
    g.mu.Lock();defer g.mu.Unlock()
    if g.stopped {return false}
    g.grant=true
    return true
}
func (g *relayPreparationGate) cancelBeforeGrant() {
    g.mu.Lock();defer g.mu.Unlock()
    if g.grant {return}
    g.stopped=true
    if g.client!=nil {_=g.client.Close()}
}
func (g *relayPreparationGate) cancelled() bool {
    g.mu.Lock();defer g.mu.Unlock()
    return g.stopped
}
