package dh

import "testing"

func TestRelayDispatcherBackoffAndForgive(t *testing.T) {
	address:="relay-test.invalid:8800"
	forgiveRelayDispatcher(address)
	penalizeRelayDispatcher(address)
	if left:=relayDispatcherBackoffLeft(address); left<=0 || left>relayDispatchBackoffBase { t.Fatalf("unexpected backoff: %s",left) }
	candidates:=relayDispatcherCandidates("relay-current.invalid:8800")
	if len(candidates)==0 || candidates[0]!="relay-current.invalid:8800" { t.Fatalf("current dispatcher not preferred: %#v",candidates) }
	forgiveRelayDispatcher(address)
	if left:=relayDispatcherBackoffLeft(address); left!=0 { t.Fatalf("penalty not cleared: %s",left) }
}
func TestRelayAllocationLimitIsSix(t *testing.T) {
	if cap(relayAllocationSlots)!=RelayAllocLimit || RelayAllocLimit!=6 { t.Fatalf("capacity=%d limit=%d",cap(relayAllocationSlots),RelayAllocLimit) }
}
