package dh

import (
	"sync"
	"time"
)

const RelayAllocLimit = 6

const (
	relayAgentAllocTimeout = 4 * time.Second
	relayChannelFirstInterval = 1200 * time.Millisecond
	relayChannelRetransInterval = 2400 * time.Millisecond
	relayChannelTotalBudget = 10 * time.Second
	relayChannelMaxRetransmits = 4
	relayStartRetries = 3
	relayStartAuthRetries = 3
	relayStartRetransDelay = 1200 * time.Millisecond
)
var relayAllocationSlots = make(chan struct{}, RelayAllocLimit)

func acquireRelayAllocation(timeout time.Duration) (func(), error) {
	if timeout <= 0 { timeout = 4*time.Second }
	timer:=time.NewTimer(timeout); defer timer.Stop()
	select {
	case relayAllocationSlots <- struct{}{}:
		return func(){ <-relayAllocationSlots },nil
	case <-timer.C:
		return nil,ErrTimeout
	}
}

type relayDispatcherState struct {
	mu sync.Mutex
	known []string
	failures map[string]int
	until map[string]time.Time
}
var relayDispatchers=&relayDispatcherState{failures:map[string]int{},until:map[string]time.Time{}}
const ( relayDispatchBackoffBase=3*time.Second; relayDispatchBackoffMax=15*time.Second )

func rememberRelayDispatcher(address string) {
	if address=="" { return }
	relayDispatchers.mu.Lock(); defer relayDispatchers.mu.Unlock()
	for _,v:=range relayDispatchers.known { if v==address { return } }
	relayDispatchers.known=append(relayDispatchers.known,address)
	if len(relayDispatchers.known)>8 { relayDispatchers.known=relayDispatchers.known[1:] }
}
func penalizeRelayDispatcher(address string) {
	if address=="" { return }
	relayDispatchers.mu.Lock(); defer relayDispatchers.mu.Unlock()
	n:=relayDispatchers.failures[address]+1; relayDispatchers.failures[address]=n
	d:=relayDispatchBackoffBase << (n-1)
	if d<=0 || d>relayDispatchBackoffMax { d=relayDispatchBackoffMax }
	relayDispatchers.until[address]=time.Now().Add(d)
}
func forgiveRelayDispatcher(address string) {
	relayDispatchers.mu.Lock(); delete(relayDispatchers.failures,address); delete(relayDispatchers.until,address); relayDispatchers.mu.Unlock()
}
func relayDispatcherBackoffLeft(address string) time.Duration {
	relayDispatchers.mu.Lock(); defer relayDispatchers.mu.Unlock()
	if until,ok:=relayDispatchers.until[address]; ok { if d:=time.Until(until); d>0 { return d } }
	return 0
}
func relayDispatcherCandidates(current string) []string {
	rememberRelayDispatcher(current)
	relayDispatchers.mu.Lock()
	defer relayDispatchers.mu.Unlock()
	now := time.Now()
	currentCooling := false
	if until, ok := relayDispatchers.until[current]; ok && now.Before(until) {
		currentCooling = true
	}
	alternate := ""
	for i := len(relayDispatchers.known) - 1; i >= 0; i-- {
		candidate := relayDispatchers.known[i]
		if candidate == "" || candidate == current {
			continue
		}
		if until, ok := relayDispatchers.until[candidate]; ok && now.Before(until) {
			continue
		}
		alternate = candidate
		break
	}
	if currentCooling && alternate != "" {
		return []string{alternate}
	}
	out := []string{}
	if current != "" {
		out = append(out, current)
	}
	if alternate != "" {
		out = append(out, alternate)
	}
	return out
}
