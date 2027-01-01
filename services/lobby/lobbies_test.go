package main

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"net/netip"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"testing/synctest"
	"time"
)

// pretend is a match server that only exists here.
type pretend struct {
	at    netip.AddrPort
	proto uint32
	count atomic.Int32
	once  sync.Once
	over  chan struct{}
}

func (p *pretend) address() netip.AddrPort { return p.at }
func (p *pretend) version() uint32         { return p.proto }
func (p *pretend) key() matchKey           { return matchKey{1} }
func (p *pretend) people() int             { return int(p.count.Load()) }
func (p *pretend) stop()                   { p.once.Do(func() { close(p.over) }) }
func (p *pretend) done() <-chan struct{}   { return p.over }

type pretender struct {
	mu      sync.Mutex
	started []*pretend
	taken   map[uint16]bool // By somebody else.
	fails   error
	proto   uint32
}

func (s *pretender) start(_ context.Context, _ wanted, port uint16) (match, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.fails != nil {
		return nil, s.fails
	}
	if s.taken[port] {
		return nil, errPortTaken
	}
	p := &pretend{at: netip.AddrPortFrom(netip.MustParseAddr("192.0.2.7"), port), proto: s.proto, over: make(chan struct{})}
	s.started = append(s.started, p)
	return p, nil
}

func (s *pretender) last() *pretend {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.started[len(s.started)-1]
}

func setUp(t *testing.T) (*lobbies, *pretender) {
	s := &pretender{proto: 15}
	ls := newLobbies(usualLimits, s, 15, map[string]bool{"village": true}, t.Logf)
	t.Cleanup(func() { // Lobbies that are still open would write to the log of a test that is over.
		now, cancel := context.WithCancel(context.Background())
		cancel()
		ls.finish(now)
	})
	return ls, s
}

var (
	village = wanted{"village", 4}
	ada     = netip.MustParseAddr("198.51.100.1")
	grace   = netip.MustParseAddr("198.51.100.2")
)

func mustOpen(t *testing.T, ls *lobbies, who netip.Addr) *lobby {
	t.Helper()
	l, err := ls.create(t.Context(), who, 15, village)
	if err != nil {
		t.Fatalf("no lobby: %v", err)
	}
	return l
}

func TestLobbyEndsWithoutPeople(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		ls, s := setUp(t)
		l := mustOpen(t, ls, ada)
		if found, err := ls.find(grace, " "+strings.ToLower(l.code[:3])+"-"+l.code[3:]); found != l {
			t.Fatalf("the code does not lead to it: %v", err)
		}
		m := s.last()
		m.count.Store(2)
		time.Sleep(3 * time.Hour)
		if _, err := ls.find(grace, l.code); err != nil {
			t.Fatal("it closed with people in it")
		}
		// Everyone drops for a minute, as when a home loses its connection.
		m.count.Store(0)
		time.Sleep(time.Minute)
		if _, err := ls.find(grace, l.code); err != nil {
			t.Fatal("nobody can come back")
		}
		m.count.Store(1)
		time.Sleep(2 * time.Second)
		m.count.Store(0)
		time.Sleep(ls.limits.Empty + 5*time.Second)
		if _, err := ls.find(grace, l.code); !errors.Is(err, errNoLobby) {
			t.Fatalf("an empty lobby stays: %v", err)
		}
		<-m.done()
		synctest.Wait()
		if len(ls.ports) != 0 || len(ls.homes) != 0 {
			t.Fatalf("something is left: %v %v", ls.ports, ls.homes)
		}
	})
}

func TestCrashedMatchIsForgotten(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		ls, s := setUp(t)
		l := mustOpen(t, ls, ada)
		s.last().count.Store(4)
		s.last().stop()
		synctest.Wait()
		if _, err := ls.find(ada, l.code); !errors.Is(err, errNoLobby) {
			t.Fatalf("got %v", err)
		}
	})
}

func TestMachineIsNeverOverfull(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		ls, s := setUp(t)
		s.taken = map[uint16]bool{40100: true, 40102: true} // Matches from before a restart.
		var all []*lobby
		for i := range ls.limits.Matches {
			all = append(all, mustOpen(t, ls, netip.AddrFrom4([4]byte{198, 51, 100, byte(i)})))
		}
		if at := all[0].match.address().Port(); at != 40101 {
			t.Errorf("the first is on port %d", at)
		}
		seen := map[uint16]bool{}
		for _, l := range all {
			if p := l.match.address().Port(); seen[p] || s.taken[p] {
				t.Errorf("port %d is taken twice", p)
			} else {
				seen[p] = true
			}
		}
		if _, err := ls.create(t.Context(), grace, 15, village); !errors.Is(err, errBusy) {
			t.Errorf("one too many: %v", err)
		}
		all[2].match.stop()
		synctest.Wait()
		all[2] = mustOpen(t, ls, grace)
		for _, l := range all {
			l.match.stop()
		}
	})
}

func TestOneHomeCannotTakeEverything(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		ls, s := setUp(t)
		for range ls.limits.PerHome {
			mustOpen(t, ls, ada)
		}
		if _, err := ls.create(t.Context(), ada, 15, village); !errors.Is(err, errSlowDown) {
			t.Errorf("got %v", err)
		}
		mustOpen(t, ls, grace)
		for _, m := range s.started {
			m.stop()
		}
	})
}

func TestCodesCannotBeTried(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		ls, s := setUp(t)
		l := mustOpen(t, ls, ada)
		tries := 0
		for ; tries < 1000; tries++ {
			if _, err := ls.find(grace, "ZZZZZZ"); errors.Is(err, errSlowDown) {
				break
			}
		}
		if tries != 20 {
			t.Errorf("%d wrong codes in a row", tries)
		}
		if _, err := ls.find(grace, l.code); !errors.Is(err, errSlowDown) {
			t.Errorf("a right one still gets through: %v", err)
		}
		if _, err := ls.find(ada, l.code); err != nil {
			t.Errorf("others suffer too: %v", err)
		}
		time.Sleep(3 * time.Second)
		for range 100 { // Right ones cost nothing, so that a bad connection can come back again and again.
			if _, err := ls.find(grace, l.code); err != nil {
				t.Fatal(err)
			}
		}
		// Every address of an IPv6 home counts as one.
		six := func(last byte) netip.Addr { return netip.AddrFrom16([16]byte{0x20, 1, 0xd, 0xb8, 15: last}) }
		for i := range 20 {
			ls.find(six(byte(i)), "ZZZZZZ")
		}
		if _, err := ls.find(six(99), l.code); !errors.Is(err, errSlowDown) {
			t.Errorf("another address of the same home: %v", err)
		}
		s.last().stop()
	})
}

func TestVersionsCannotMeet(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		ls, s := setUp(t)
		if _, err := ls.create(t.Context(), ada, 14, village); !errors.Is(err, errOtherVersion) || len(s.started) != 0 {
			t.Errorf("got %v and %d servers", err, len(s.started))
		}
		l := mustOpen(t, ls, ada)
		if _, err := ls.pass(l, 16); !errors.Is(err, errOtherVersion) {
			t.Errorf("got %v", err)
		}
		s.last().stop()
		synctest.Wait()
		s.proto = 16 // The program was replaced while this one runs.
		if _, err := ls.create(t.Context(), ada, 15, village); !errors.Is(err, errOtherVersion) {
			t.Errorf("got %v", err)
		}
		synctest.Wait()
		if len(ls.ports) != 0 {
			t.Error("its port is still taken")
		}
	})
}

func TestFailedStartLeavesNothing(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		ls, s := setUp(t)
		s.fails = errors.New("no memory")
		if _, err := ls.create(t.Context(), ada, 15, village); !errors.Is(err, errBusy) {
			t.Errorf("got %v", err)
		}
		for _, w := range []wanted{{"../village", 4}, {"", 4}, {"village", 3}, {"village", 7}} {
			if _, err := ls.create(t.Context(), ada, 15, w); !errors.Is(err, errBadRequest) {
				t.Errorf("%v: %v", w, err)
			}
		}
		if len(ls.ports) != 0 || len(ls.homes) != 0 {
			t.Errorf("something is left: %v %v", ls.ports, ls.homes)
		}
	})
}

func TestFinishWaitsForMatches(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		ls, s := setUp(t)
		l := mustOpen(t, ls, ada)
		s.last().count.Store(3)
		began := time.Now()
		go func() {
			time.Sleep(20 * time.Minute)
			if _, err := ls.find(ada, l.code); err != nil {
				t.Error("nobody can come back to it")
			}
			if _, err := ls.create(t.Context(), grace, 15, village); !errors.Is(err, errBusy) {
				t.Errorf("a new one opened: %v", err)
			}
			s.last().stop()
		}()
		ls.finish(t.Context())
		if took := time.Since(began); took != 20*time.Minute {
			t.Errorf("it took %s", took)
		}
	})
	synctest.Test(t, func(t *testing.T) {
		ls, s := setUp(t)
		mustOpen(t, ls, ada)
		s.last().count.Store(3)
		ctx, cancel := context.WithTimeout(t.Context(), time.Minute)
		defer cancel()
		ls.finish(ctx)
		<-s.last().done()
	})
}

func TestReadCode(t *testing.T) {
	for typed, want := range map[string]string{"K7QF2M": "K7QF2M", " k7q-f2m\n": "", "k7q f2m": "K7QF2M", "oil000": "011000", "K7QF2": "", "K7QF2MX": "", "K7QFUM": "", "": "", "K7QF2é": ""} {
		if got := readCode(typed); got != want {
			t.Errorf("%q gives %q, not %q", typed, got, want)
		}
	}
	for range 1000 {
		if c := newCode(); readCode(c) != c {
			t.Fatalf("%q does not come back", c)
		}
	}
}

func TestWeb(t *testing.T) {
	ls, s := setUp(t)
	h := (&web{lobbies: ls, origin: "https://play.example.com"}).routes()
	ask := func(method, path, body string) *httptest.ResponseRecorder {
		r := httptest.NewRequest(method, path, strings.NewReader(body))
		r.RemoteAddr = "198.51.100.1:5000"
		r.Header.Set("X-Forwarded-For", "203.0.113.9")
		rw := httptest.NewRecorder()
		h.ServeHTTP(rw, r)
		return rw
	}
	opened := ask("POST", "/v1/lobbies", `{"version":15,"map":"village","team_size":5}`)
	if opened.Code != http.StatusCreated {
		t.Fatalf("%d %s", opened.Code, opened.Body)
	}
	defer s.last().stop()
	var code string
	for c := range ls.open {
		code = c
	}
	if !strings.Contains(opened.Body.String(), `"link":"https://play.example.com/j/`+code+`"`) {
		t.Errorf("no link: %s", opened.Body)
	}
	for _, c := range []struct {
		method, path, body string
		status             int
		says               string
	}{
		{"POST", "/v1/lobbies/" + code + "/passes", `{"version":15}`, 201, `"pass":"TkVUQ09ERSAxLjAz`},
		{"POST", "/v1/lobbies/" + code + "/passes", `{"version":14}`, 409, "other_version"},
		{"POST", "/v1/lobbies/ZZZZZZ/passes", `{"version":15}`, 404, "no_lobby"},
		{"POST", "/v1/lobbies/" + code + "/passes", `nonsense`, 400, "bad_request"},
		{"POST", "/v1/lobbies", `{"version":15,"map":"` + strings.Repeat("x", 5000) + `"}`, 400, "bad_request"},
		{"GET", "/j/" + code, "", 200, `href="fistful://join/` + code + `"`},
		{"GET", "/j/%3Cscript%3E", "", 404, "This lobby is closed"},
		{"GET", "/healthz", "", 200, "ok"},
		{"GET", "/v1/lobbies", "", 405, ""},
	} {
		if got := ask(c.method, c.path, c.body); got.Code != c.status || !strings.Contains(got.Body.String(), c.says) {
			t.Errorf("%s %s gives %d %s", c.method, c.path, got.Code, got.Body)
		}
	}
	if len(ls.missing.left) != 1 {
		t.Error("a header was believed")
	}
}

func TestBehindAnotherProgram(t *testing.T) {
	w := &web{behind: true}
	for _, c := range []struct{ from, says, want string }{
		{"127.0.0.1:5000", "100.101.102.103", "100.101.102.103"},
		{"127.0.0.1:5000", "203.0.113.9, 100.101.102.103", "100.101.102.103"}, // The first is the player's own claim.
		{"[::1]:5000", "fd7a:115c:a1e0::1", "fd7a:115c:a1e0::1"},
		{"127.0.0.1:5000", "", "127.0.0.1"},
		{"198.51.100.1:5000", "203.0.113.9", "198.51.100.1"}, // Somebody who came past it.
	} {
		r := httptest.NewRequest("GET", "/healthz", nil)
		r.RemoteAddr = c.from
		r.Header.Set("X-Forwarded-For", c.says)
		if got := w.caller(r); got.String() != c.want {
			t.Errorf("%s saying %q is %s", c.from, c.says, got)
		}
	}
}
