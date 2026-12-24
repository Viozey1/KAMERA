package tunnel

import "testing"

func TestSafePayloadSize(t *testing.T) {
    for _, tc := range []struct{ mtu,want int }{{0,1280},{1500,1280},{1280,1216},{1200,1136},{576,512}} {
        if got := safePayloadSize(tc.mtu); got != tc.want { t.Fatalf("MTU %d: got %d, want %d",tc.mtu,got,tc.want) }
    }
}
