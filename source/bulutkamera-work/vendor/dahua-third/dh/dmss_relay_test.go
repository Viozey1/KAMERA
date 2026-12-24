package dh

import (
   "reflect"
   "testing"
)

func TestDMSSAuthorizedTransportOrder(t *testing.T) {
    cases := []struct{ preferred, policy string; auth bool; want []string }{
        {"udp","p2p,udprelay,tcprelay",true,[]string{"udp","direct","tcp"}},
        {"tcp","p2p,udprelay",true,[]string{"direct","udp"}},
        {"udp","p2p,udprelay,tcprelay",false,[]string{"direct"}},
        {"udp","p2p",true,[]string{"direct"}},
        {"direct","tcprelay",true,[]string{"tcp"}},
        {"tcp","notcprelay,p2p",true,[]string{"direct"}},
        {"","",true,[]string{"direct"}},
    }
    for _, tc := range cases {
        if got := dmssTransportOrder(tc.preferred,tc.policy,tc.auth); !reflect.DeepEqual(got,tc.want) { t.Fatalf("got %v want %v",got,tc.want) }
    }
}
