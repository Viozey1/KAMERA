package tunnel

import (
	"testing"
	"time"
)

func TestDirectRTSPSilenceWatchdogThreshold(t *testing.T) {
	c := &Conn{remotePort: 554, created: time.Now().Add(-20 * time.Second)}
	c.dataUp.Store(128)
	tun := &Tunnel{transport: "direct", rtspPort: 554, realms: map[uint32]*Conn{1: c}}
	if !tun.directRTSPSilent() {
		t.Fatal("silent direct RTSP realm was not detected")
	}
	c.dataDown.Store(1)
	if tun.directRTSPSilent() {
		t.Fatal("realm with received data was incorrectly classified as silent")
	}
}

func TestRelayZombieRequiresZeroReturnTraffic(t *testing.T) {
	c := &Conn{remotePort: 554, created: time.Now().Add(-14 * time.Second)}
	c.dataUp.Store(128)
	tun := &Tunnel{transport: "udp", realms: map[uint32]*Conn{1: c}}
	if !tun.relayPathZombie() {
		t.Fatal("silent relay path was not detected")
	}
	c.dataDown.Store(1)
	if tun.relayPathZombie() {
		t.Fatal("relay path with return traffic was incorrectly classified as zombie")
	}
}

func TestDirectPathSilenceUsesLastPTCPPacket(t *testing.T) {
	tun := &Tunnel{}
	tun.lastAckTime = time.Now().Add(-20 * time.Second)
	if tun.directPathSilence() < 19*time.Second {
		t.Fatal("direct path silence duration was not measured")
	}
	tun.lastAckTime = time.Now()
	if tun.directPathSilence() > time.Second {
		t.Fatal("recent PTCP packet was treated as stale")
	}
}
