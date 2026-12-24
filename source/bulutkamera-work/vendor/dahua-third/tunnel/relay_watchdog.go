package tunnel

import "time"

const (
	relayZombieTimeout = 12*time.Second
	directRTSPSilence = 18*time.Second
	relayWatchInterval = 3*time.Second
)

func (t *Tunnel) relayWatchdog() {
	ticker:=time.NewTicker(relayWatchInterval); defer ticker.Stop()
	for {
		select {
		case <-t.done: return
		case <-ticker.C:
			if t.IsClosed() { return }
			if t.transport=="direct" {
				if t.directRTSPSilent() { t.errorf("direct RTSP data path silent; closing tunnel for recovery"); _=t.Close(); return }
			} else if t.transport=="udp" || t.transport=="tcp" {
				if t.relayPathZombie() { t.errorf("relay data path is zombie; closing tunnel for recovery"); _=t.Close(); return }
			}
		}
	}
}
func (t *Tunnel) directRTSPSilent() bool {
	now:=time.Now()
	t.realmsMu.RLock(); defer t.realmsMu.RUnlock()
	for _,c:=range t.realms {
		if c.remotePort!=t.rtspPort || c.dataUp.Load()==0 || c.dataDown.Load()!=0 { continue }
		if !c.created.IsZero() && now.Sub(c.created)>=directRTSPSilence { return true }
	}
	return false
}
func (t *Tunnel) relayPathZombie() bool {
	now:=time.Now()
	t.realmsMu.RLock(); defer t.realmsMu.RUnlock()
	var totalDown uint64
	for _,c:=range t.realms { totalDown+=c.dataDown.Load() }
	if totalDown!=0 { return false }
	for _,c:=range t.realms {
		if c.dataUp.Load()==0 || c.dataDown.Load()!=0 || c.created.IsZero() { continue }
		if now.Sub(c.created)>relayZombieTimeout { return true }
	}
	return false
}
