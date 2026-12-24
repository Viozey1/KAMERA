package dh

import (
	"testing"
	"time"
)

func TestRelayDispatcherBackoffAndFailover(t *testing.T) {
	current := "relay-current.invalid:8800"
	alternate := "relay-alternate.invalid:8800"
	forgiveRelayDispatcher(current)
	forgiveRelayDispatcher(alternate)
	rememberRelayDispatcher(alternate)
	if got := relayDispatcherCandidates(current); len(got) < 1 || got[0] != current {
		t.Fatalf("healthy current dispatcher not preferred: %#v", got)
	}
	penalizeRelayDispatcher(current)
	if left := relayDispatcherBackoffLeft(current); left <= 0 || left > relayDispatchBackoffBase {
		t.Fatalf("unexpected backoff: %s", left)
	}
	if got := relayDispatcherCandidates(current); len(got) != 1 || got[0] != alternate {
		t.Fatalf("healthy alternate not preferred: %#v", got)
	}
	forgiveRelayDispatcher(current)
	if left := relayDispatcherBackoffLeft(current); left != 0 {
		t.Fatalf("penalty not cleared: %s", left)
	}
}

func TestRelayAllocationLimitIsSix(t *testing.T) {
	if cap(relayAllocationSlots) != RelayAllocLimit || RelayAllocLimit != 6 {
		t.Fatalf("capacity=%d limit=%d", cap(relayAllocationSlots), RelayAllocLimit)
	}
	releases := make([]func(), 0, RelayAllocLimit)
	for i := 0; i < RelayAllocLimit; i++ {
		release, err := acquireRelayAllocation(time.Second)
		if err != nil {
			t.Fatalf("slot %d unavailable: %v", i, err)
		}
		releases = append(releases, release)
	}
	if _, err := acquireRelayAllocation(time.Millisecond); err == nil {
		t.Fatal("seventh concurrent allocation unexpectedly succeeded")
	}
	for _, release := range releases {
		release()
	}
}

func TestRelayChannelRetryBudget(t *testing.T) {
	if relayChannelMaxRetransmits != 4 {
		t.Fatalf("relay-channel retries=%d, want 4", relayChannelMaxRetransmits)
	}
	if relayChannelFirstInterval != 1200*time.Millisecond || relayChannelRetransInterval != 2400*time.Millisecond || relayChannelTotalBudget != 10*time.Second {
		t.Fatal("relay-channel retry timing no longer matches the legacy budget")
	}
}
