package main

import (
	"errors"
	"net/http/httptest"
	"net/netip"
	"os"
	"os/exec"
	"testing"
	"time"
)

// These run the real match server, and players with the game's own code. Say where the build is:
// PROP_BUILD=../../build go test ./...
func realParts(t *testing.T) (*localStarter, string) {
	build := os.Getenv("PROP_BUILD")
	if build == "" {
		t.Skip("PROP_BUILD is not set")
	}
	// Nobody can reach this address. Players have to use the one where they found the service, as in a private network in
	// which this machine has another address for each of them.
	return &localStarter{build + "/platforms/server/prop-server", "../../content", netip.MustParseAddr("192.0.2.7"), t.Logf}, build + "/platforms/common/lobby_players"
}

func TestFriendsPlay(t *testing.T) {
	t.Parallel()
	s, players := realParts(t)
	version, err := versionOf(s.program)
	if err != nil {
		t.Fatal(err)
	}
	maps, err := mapsIn(s.content)
	if err != nil {
		t.Fatal(err)
	}
	l := usualLimits
	l.Empty, l.PortFrom = 5*time.Second, 40300
	ls := newLobbies(l, s, version, maps, t.Logf)
	w := &web{lobbies: ls}
	server := httptest.NewServer(w.routes())
	defer server.Close()
	w.origin = server.URL
	out, err := exec.CommandContext(t.Context(), players, server.URL, s.content).CombinedOutput()
	t.Logf("%s", out)
	if err != nil {
		t.Fatal(err)
	}
	over := make(chan struct{})
	go func() { ls.wait.Wait(); close(over) }()
	select {
	case <-over:
	case <-time.After(l.Empty + 10*time.Second):
		t.Fatal("the lobby did not close after everyone left")
	}
}

func TestMatchServerProgram(t *testing.T) {
	t.Parallel()
	s, _ := realParts(t)
	m, err := s.start(t.Context(), village, 40350)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := s.start(t.Context(), village, 40350); !errors.Is(err, errPortTaken) {
		t.Errorf("a second one on the same port: %v", err)
	}
	if _, err := s.start(t.Context(), wanted{"nowhere", 4}, 40351); err == nil || errors.Is(err, errPortTaken) {
		t.Errorf("a map that does not exist: %v", err)
	}
	m.stop()
	select {
	case <-m.done():
	case <-time.After(4 * time.Second):
		t.Error("it does not stop when told to")
	}
}
