package dh

import (
    "bytes"
    "testing"
)

func TestReferencePunchPreservesTransactionOwnership(t *testing.T) {
    cookie:=[]byte{1,2,3,4}
    transaction:=bytes.Repeat([]byte{5},12)
    peer:=bytes.Repeat([]byte{9},12)
    id:=bytes.Repeat([]byte{0x70},8)
    packet:=append([]byte(punchProbeMagic),cookie...)
    packet=append(packet,peer...)
    reply:=crossPunchReply(packet,id)
    if !bytes.Equal(reply[8:20],peer) {t.Fatal("cross response lost the peer transaction")}
    confirm:=punchConfirmation(cookie,transaction,id)
    if !bytes.Equal(confirm[8:20],transaction) {t.Fatal("confirmation lost our transaction")}
}
