package main

import (
	"errors"
	"net/http/httptest"
	"net/netip"
	"os"
	"os/exec"
	"strings"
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
	return &localStarter{program: build + "/platforms/server/prop-server", content: "../../content", public: netip.MustParseAddr("192.0.2.7"), logf: t.Logf}, build + "/platforms/common/lobby_players"
}

// play runs the service and lets players loose on it. Each test has ports of its own.
func play(t *testing.T, hurry bool, port uint16, scene ...string) *web {
	t.Helper()
	s, players := realParts(t)
	s.hurry = hurry
	version, err := versionOf(s.program)
	if err != nil {
		t.Fatal(err)
	}
	maps, err := mapsIn(s.content)
	if err != nil {
		t.Fatal(err)
	}
	accounts, err := openStore(t.TempDir(), gameRules{s.program, s.content}, t.Logf)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(accounts.close)
	l := usualLimits
	l.Empty, l.PortFrom = 5*time.Second, port
	ls := newLobbies(l, s, accounts, &results{folder: t.TempDir(), store: accounts, logf: t.Logf}, version, maps, t.Logf)
	ls.strangers = !hurry
	w := newWeb(ls, "", false)
	w.copies = &copies{file: t.TempDir() + "/copies", logf: t.Logf}
	if err := os.WriteFile(w.copies.file, []byte("# What we gave out\n\nC0FFEE the one for the test\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	server := httptest.NewServer(w.routes())
	defer server.Close()
	w.origin = server.URL
	out, err := exec.CommandContext(t.Context(), players, append([]string{server.URL, s.content}, scene...)...).CombinedOutput()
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
	return w
}

func TestFriendsPlay(t *testing.T) {
	t.Parallel()
	play(t, false, 40300)
}

func TestPlayersGetPaid(t *testing.T) {
	t.Parallel()
	play(t, true, 40320, "paid")
}

// The real rules, which the other tests do without.
func TestRules(t *testing.T) {
	t.Parallel()
	s, _ := realParts(t)
	rules := gameRules{s.program, s.content}
	now := time.Now()
	progress, err := rules.obey(t.Context(), now, "new", "")
	if err != nil || !strings.HasPrefix(progress, "#") {
		t.Fatalf("%q, %v", progress, err)
	}
	if _, err := rules.obey(t.Context(), now, "open deep ak-47 glock-18 karambit", progress); !errors.Is(err, errNotNow) {
		t.Errorf("a barrel out of nothing: %v", err)
	}
	if _, err := (gameRules{"/nowhere", ""}).obey(t.Context(), now, "new", ""); err == nil || errors.Is(err, errNotNow) {
		t.Errorf("without the program: %v", err)
	}
}

func TestMatchServerProgram(t *testing.T) {
	t.Parallel()
	s, _ := realParts(t)
	here := village
	here.results = t.TempDir() + "/results.txt"
	m, err := s.start(t.Context(), here, 40350)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := s.start(t.Context(), here, 40350); !errors.Is(err, errPortTaken) {
		t.Errorf("a second one on the same port: %v", err)
	}
	if _, err := s.start(t.Context(), wanted{Map: "nowhere", TeamSize: 4, results: here.results}, 40351); err == nil || errors.Is(err, errPortTaken) {
		t.Errorf("a map that does not exist: %v", err)
	}
	m.stop()
	select {
	case <-m.done():
	case <-time.After(4 * time.Second):
		t.Error("it does not stop when told to")
	}
}
