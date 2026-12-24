package ptcp

import (
	"testing"
	"time"
)

func TestOutboundRetransmissionAndAcknowledgement(t *testing.T) {
	s:=NewSession()
	q:=NewOutboundQueue(s)
	now:=time.Unix(100,0)
	data:=[]byte("abc")
	p,err:=q.Send(NewPayloadBody(42,data),now)
	if err!=nil {t.Fatal(err)}
	data[0]='X'
	if got,err:=q.Due(now.Add(100*time.Millisecond)); err!=nil || len(got)!=0 {t.Fatal("premature retry")}
	got,err:=q.Due(now.Add(retryBase))
	if err!=nil || len(got)!=1 {t.Fatalf("missing retry: %v",err)}
	retry:=got[0]
	if retry.Header.Sent!=p.Header.Sent || retry.Header.PID!=p.Header.PID || retry.Header.LMID==p.Header.LMID ||
		string(retry.Body.Data)!="abc" || s.Stats().Sent!=15 {t.Fatal("retry changed byte sequence")}
	NewOrderedReceiver(s).Receive(NewPacket(&Header{Recv:15,RMID:retry.Header.LMID},NewEmptyBody()))
	if got,err:=q.Due(now.Add(10*time.Second));err!=nil || len(got)!=0 || q.bytes!=0 {t.Fatal("ACK did not drain retry queue")}
}

func TestOutboundWindowAndRetryBudget(t *testing.T) {
	s:=NewSession()
	q:=NewOutboundQueue(s)
	now:=time.Unix(100,0)
	for i:=0;i<maxOutboundPackets;i++ {if _,err:=q.Send(NewHeartbeatBody(),now);err!=nil {t.Fatal(err)}}
	before:=s.Stats().Sent
	if _,err:=q.Send(NewHeartbeatBody(),now);err!=ErrOutboundWindow || s.Stats().Sent!=before {t.Fatal("window overflow advanced sequence")}
	for i:=0;i<maxRetries;i++ {
		now=now.Add(retryBase*time.Duration(1<<i))
		if got,err:=q.Due(now);err!=nil || len(got)!=maxOutboundPackets {t.Fatalf("retry %d: %v",i,err)}
	}
	now=now.Add(retryBase*time.Duration(1<<maxRetries))
	if _,err:=q.Due(now);err!=ErrOutboundRetry {t.Fatal("retry budget not enforced")}
}
