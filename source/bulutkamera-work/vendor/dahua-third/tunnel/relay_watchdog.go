package tunnel

import (
	"time"

	"github.com/blackjid/dahua-p2p/dh"
)

const (
	relayZombieTimeout = 12 * time.Second
	directRTSPSilence  = 18 * time.Second
	relayWatchInterval = 3 * time.Second
	rePunchSilence     = 15 * time.Second
	rePunchEvery       = 4 * time.Second
	silenceGiveUp      = 45 * time.Second
)

func (t *Tunnel) relayWatchdog() {
	ticker := time.NewTicker(relayWatchInterval)
	defer ticker.Stop()
	for {
		select {
		case <-t.done:
			return
		case <-ticker.C:
			if t.IsClosed() {
				return
			}
			if t.transport == "direct" {
				if t.directRTSPSilent() {
					if t.profile != dh.ProfileDMSS {
						t.errorf("direct RTSP data path silent; switching to relay")
					} else {
						t.errorf("direct RTSP data path silent; closing tunnel")
					}
					_ = t.Close()
					return
				}
				silent := t.directPathSilence()
				if silent > silenceGiveUp {
					if t.profile != dh.ProfileDMSS {
						t.errorf("direct P2P path silent; switching to relay")
					} else {
						t.errorf("direct P2P path silent; closing tunnel")
					}
					_ = t.Close()
					return
				}
				if silent > rePunchSilence {
					t.tryRePunch()
				}
				continue
			}
			if t.transport == "udp" || t.transport == "tcp" {
				if t.relayPathZombie() {
					if t.profile != dh.ProfileDMSS {
						t.errorf("relay data path is zombie; switching to relay")
					} else {
						t.errorf("relay data path is zombie; closing tunnel for recovery")
					}
					_ = t.Close()
					return
				}
			}
		}
	}
}

func (t *Tunnel) directPathSilence() time.Duration {
	t.lastAckTimeMu.Lock()
	last := t.lastAckTime
	t.lastAckTimeMu.Unlock()
	if last.IsZero() {
		return 0
	}
	return time.Since(last)
}

func (t *Tunnel) tryRePunch() {
	t.rePunchMu.Lock()
	if len(t.rePunchPacket) == 0 || t.client == nil {
		t.rePunchMu.Unlock()
		return
	}
	now := time.Now()
	if !t.lastRePunch.IsZero() && now.Sub(t.lastRePunch) < rePunchEvery {
		t.rePunchMu.Unlock()
		return
	}
	t.lastRePunch = now
	t.rePunchAttempts++
	attempt := t.rePunchAttempts
	packet := append([]byte(nil), t.rePunchPacket...)
	local, public := t.rePunchLocal, t.rePunchPublic
	t.rePunchMu.Unlock()

	if local != nil {
		if err := t.client.SendTo(packet, local); err != nil {
			t.trace("STUN re-punch local send failed: %s", err)
		}
	}
	if public != nil && (local == nil || public.String() != local.String()) {
		if err := t.client.SendTo(packet, public); err != nil {
			t.trace("STUN re-punch public send failed: %s", err)
		}
	}
	t.trace("data path silent — re-punching STUN (recovery %d)", attempt)
}

func (t *Tunnel) directRTSPSilent() bool {
	now := time.Now()
	t.realmsMu.RLock()
	defer t.realmsMu.RUnlock()
	for _, c := range t.realms {
		if c.remotePort != t.rtspPort || c.dataUp.Load() == 0 || c.dataDown.Load() != 0 {
			continue
		}
		if !c.created.IsZero() && now.Sub(c.created) >= directRTSPSilence {
			return true
		}
	}
	return false
}

func (t *Tunnel) relayPathZombie() bool {
	now := time.Now()
	t.realmsMu.RLock()
	defer t.realmsMu.RUnlock()
	var totalDown uint64
	for _, c := range t.realms {
		totalDown += c.dataDown.Load()
	}
	if totalDown != 0 {
		return false
	}
	for _, c := range t.realms {
		if c.dataUp.Load() == 0 || c.dataDown.Load() != 0 || c.created.IsZero() {
			continue
		}
		if now.Sub(c.created) > relayZombieTimeout {
			return true
		}
	}
	return false
}
