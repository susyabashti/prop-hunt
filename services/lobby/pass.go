package main

import (
	"crypto/rand"
	"encoding/binary"
	"fmt"
	"net/netip"
	"time"

	"golang.org/x/crypto/chacha20poly1305"
)

// A pass lets one player connect to one match server, once and soon. It is what the netcode library calls a connect
// token, version 1.03. The match server opens it with the key it shares with this service. The player's machine cannot,
// so nobody can make a pass of their own, and each player's connection has keys that no other player knows.
const (
	passBytes      = 2048
	privateBytes   = 1024
	passVersion    = "NETCODE 1.03\x00"
	passLife       = 30 * time.Second // To begin connecting.
	silenceSeconds = 8                // After that long without a word, a connection counts as lost.
	addressIPv4    = 1
	userDataBytes  = 256
	keyBytes       = chacha20poly1305.KeySize
	protocolBase   = 0x50524F5048554E54 // The same as kGame in platforms/common/network/socket_link.cpp.
)

type matchKey [keyBytes]byte

func newMatchKey() matchKey {
	var k matchKey
	rand.Read(k[:]) // Never fails: it ends the program instead.
	return k
}

// newPass also names the account that it is for, where only the match server can read it.
func newPass(server netip.AddrPort, version uint32, key matchKey, account int64, now time.Time) ([]byte, error) {
	if !server.Addr().Is4() {
		return nil, fmt.Errorf("%s is not an IPv4 address", server)
	}
	le := binary.LittleEndian
	protocol := uint64(protocolBase) + uint64(version)
	created := uint64(now.Unix())
	expires := created + uint64(passLife/time.Second)

	address := func(b []byte) []byte {
		b = le.AppendUint32(b, 1) // How many addresses follow.
		b = append(b, addressIPv4)
		ip := server.Addr().As4()
		b = append(b, ip[:]...)
		return le.AppendUint16(b, server.Port())
	}
	var random [8 + chacha20poly1305.NonceSizeX + 2*keyBytes]byte
	rand.Read(random[:])
	client, nonce, keys := random[:8], random[8:8+chacha20poly1305.NonceSizeX], random[8+chacha20poly1305.NonceSizeX:]

	private := make([]byte, 0, privateBytes)
	private = append(private, client...)
	private = le.AppendUint32(private, silenceSeconds)
	private = address(private)
	private = append(private, keys...)
	private = le.AppendUint64(private, uint64(account)) // SocketServer::account reads it.
	private = append(private, make([]byte, userDataBytes-8)...)
	private = private[:privateBytes-chacha20poly1305.Overhead]

	bound := append([]byte{}, passVersion...)
	bound = le.AppendUint64(bound, protocol)
	bound = le.AppendUint64(bound, expires)
	aead, err := chacha20poly1305.NewX(key[:])
	if err != nil {
		return nil, err
	}

	pass := make([]byte, 0, passBytes)
	pass = append(pass, passVersion...)
	pass = le.AppendUint64(pass, protocol)
	pass = le.AppendUint64(pass, created)
	pass = le.AppendUint64(pass, expires)
	pass = append(pass, nonce...)
	pass = aead.Seal(pass, nonce, private, bound)
	pass = le.AppendUint32(pass, silenceSeconds)
	pass = address(pass)
	pass = append(pass, keys...)
	return pass[:passBytes], nil
}
