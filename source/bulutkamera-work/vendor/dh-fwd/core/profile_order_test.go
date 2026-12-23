package core

import "testing"

func TestPreferProfileOrderKeepsFallbackCandidates(t *testing.T) {
	profiles := []*appProfile{smartpssProfile, dmssProfile}
	got := preferProfileOrder(profiles, "dmss")
	if len(got) != 2 || got[0] != dmssProfile || got[1] != smartpssProfile {
		t.Fatalf("unexpected preferred order: %#v", got)
	}
}

func TestPreferProfileOrderLeavesUnknownPreferenceUnchanged(t *testing.T) {
	profiles := []*appProfile{smartpssProfile, dmssProfile}
	got := preferProfileOrder(profiles, "not-a-profile")
	if len(got) != 2 || got[0] != smartpssProfile || got[1] != dmssProfile {
		t.Fatalf("unknown preference changed profile list: %#v", got)
	}
}
