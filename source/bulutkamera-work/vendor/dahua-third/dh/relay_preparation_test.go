package dh

import (
    "testing"
    "time"
)

func TestOptionalRelayPreparationStopsOnlyBeforeGrant(t *testing.T) {
    g:=&relayPreparationGate{}
    c,err:=NewUDPClientPortProfile(time.Second,0,ProfileDMSS)
    if err!=nil {t.Fatal(err)}
    defer c.Close()
    if !g.register(c) {t.Fatal("registration refused")}
    g.cancelBeforeGrant()
    if !g.cancelled() || g.beginGrant() {t.Fatal("signed grant allowed after cancellation")}
    g2:=&relayPreparationGate{}
    if !g2.beginGrant() {t.Fatal("grant refused")}
    g2.cancelBeforeGrant()
    if g2.cancelled() {t.Fatal("in-flight signed grant was cancelled")}
}
