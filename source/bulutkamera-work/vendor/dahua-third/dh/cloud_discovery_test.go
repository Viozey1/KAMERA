package dh

import (
    "context"
    "errors"
    "testing"
    "time"
)

func TestReferenceDiscoveryRunsProfilesConcurrentlyInPreferenceOrder(t *testing.T) {
    started:=make(chan string,2)
    finish:=make(chan struct{})
    done:=make(chan []cloudDiscovery,1)
    go func(){done<-discoverCloudProfiles("synthetic",[]string{ProfileSmartPSS,ProfileDMSS},func(ctx context.Context,serial,profile string)cloudDiscovery {
        started<-profile
        <-finish
        return cloudDiscovery{profile:profile,host:"127.0.0.1",port:8800}
    })}()
    for i:=0;i<2;i++ {select {case <-started:case <-time.After(time.Second):t.Fatal("profile discovery serialized")}}
    close(finish)
    results:=<-done
    if len(results)!=2 || results[0].profile!=ProfileSmartPSS || results[1].profile!=ProfileDMSS || results[0].err!=nil || results[1].err!=nil {t.Fatalf("wrong discovery order: %v",results)}
}
func TestDiscoveredProfilesNeverRetryDeviceDenial(t *testing.T) {
    candidates:=[]cloudDiscovery{{profile:ProfileSmartPSS},{profile:ProfileDMSS}}
    count:=0
    _,err:=handshakeDiscovered(HandshakeOptions{},candidates,func(opts HandshakeOptions)(*HandshakeResult,error){count++;return nil,ErrAuthenticationFailed})
    if count!=1 || !errors.Is(err,ErrAuthenticationFailed) {t.Fatalf("device denial was retried: %d %v",count,err)}
    count=0
    result,err:=handshakeDiscovered(HandshakeOptions{},[]cloudDiscovery{{profile:ProfileSmartPSS,err:ErrDeviceNotFound},{profile:ProfileDMSS}},func(opts HandshakeOptions)(*HandshakeResult,error){count++;return &HandshakeResult{Profile:opts.AppProfile},nil})
    if err!=nil || count!=1 || result.Profile!=ProfileDMSS {t.Fatalf("undiscovered profile attempted: %d %v",count,err)}
}
