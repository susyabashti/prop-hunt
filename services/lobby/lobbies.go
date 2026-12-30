package main

import (
	"context"
	"errors"
	"net/netip"
	"sync"
	"time"
)

// What can go wrong for a player. The game turns each into words of its own.
var (
	errNoLobby      = errors.New("no_lobby")      // There is none with this code, or not any more.
	errOtherVersion = errors.New("other_version") // The game is older or newer than the match servers.
	errBusy         = errors.New("busy")          // Every place for a match is taken, or this service is about to stop.
	errSlowDown     = errors.New("slow_down")     // Too many tries from one home.
	errBadRequest   = errors.New("bad_request")
)

type limits struct {
	Matches  int           // At once on this machine. This is what keeps the bill where it is.
	PerHome  int           // Of those, opened from one home.
	Empty    time.Duration // How long a match without people goes on. Longer than the 60 seconds a place is kept.
	Start    time.Duration // How long a match server may take until it is ready.
	PortFrom uint16
}

var usualLimits = limits{Matches: 5, PerHome: 3, Empty: 90 * time.Second, Start: 30 * time.Second, PortFrom: 40100}

type lobby struct {
	code   string
	match  match
	opener netip.Addr // Only to count how many one home has open. Never written to a log.
}

// lobbies knows every match and who may join it. The lobby that players see, with its teams and who is ready, is inside
// the match server. Here it is only a code and the way in.
type lobbies struct {
	limits  limits
	starter starter
	now     func() time.Time
	logf    func(format string, args ...any)
	version uint32
	maps    map[string]bool

	opening *limiter // Opening lobbies.
	missing *limiter // Codes that lead nowhere, so that nobody can try them all.

	mu      sync.Mutex
	open    map[string]*lobby
	ports   map[uint16]bool
	homes   map[netip.Addr]int
	closing bool
	wait    sync.WaitGroup
}

func newLobbies(l limits, s starter, version uint32, maps map[string]bool, logf func(string, ...any)) *lobbies {
	now := time.Now
	return &lobbies{
		limits: l, starter: s, now: now, logf: logf, version: version, maps: maps,
		opening: newLimiter(6, 20*time.Second, now),
		missing: newLimiter(20, 3*time.Second, now),
		open:    map[string]*lobby{}, ports: map[uint16]bool{}, homes: map[netip.Addr]int{},
	}
}

// create opens a lobby and returns once players can connect to it.
func (ls *lobbies) create(ctx context.Context, who netip.Addr, version uint32, w wanted) (*lobby, error) {
	who = home(who)
	if version != ls.version {
		return nil, errOtherVersion
	}
	if !ls.maps[w.Map] || w.TeamSize < 4 || w.TeamSize > 6 {
		return nil, errBadRequest
	}
	if !ls.opening.take(who) {
		return nil, errSlowDown
	}
	ls.mu.Lock()
	switch {
	case ls.closing || len(ls.ports) >= ls.limits.Matches:
		ls.mu.Unlock()
		return nil, errBusy
	case ls.homes[who] >= ls.limits.PerHome:
		ls.mu.Unlock()
		return nil, errSlowDown
	}
	ls.homes[who]++
	port := ls.freePort(ls.limits.PortFrom)
	ls.wait.Add(1)
	ls.mu.Unlock()

	ctx, cancel := context.WithTimeout(ctx, ls.limits.Start)
	defer cancel()
	m, err := ls.starter.start(ctx, w, port)
	// A match from before this service was started again may still go on there.
	for tries := 0; errors.Is(err, errPortTaken) && tries < 20; tries++ {
		ls.mu.Lock()
		next := ls.freePort(port + 1)
		delete(ls.ports, port)
		port = next
		ls.mu.Unlock()
		m, err = ls.starter.start(ctx, w, port)
	}
	if err == nil && m.version() != version {
		m.stop()
		<-m.done()
		err = errOtherVersion
	}
	if err != nil {
		ls.release(port, who)
		if !errors.Is(err, errOtherVersion) {
			ls.logf("no match could be started: %v", err)
			err = errBusy
		}
		return nil, err
	}

	l := &lobby{match: m, opener: who}
	ls.mu.Lock()
	for l.code == "" || ls.open[l.code] != nil {
		l.code = newCode()
	}
	ls.open[l.code] = l
	count := len(ls.open)
	ls.mu.Unlock()
	ls.logf("opened a lobby on port %d, map %s, %d open", port, w.Map, count)
	go ls.watch(l, port)
	return l, nil
}

// freePort takes the first one from there on. The caller holds the lock.
func (ls *lobbies) freePort(from uint16) uint16 {
	for ls.ports[from] {
		from++
	}
	ls.ports[from] = true
	return from
}

func (ls *lobbies) release(port uint16, who netip.Addr) {
	ls.mu.Lock()
	delete(ls.ports, port)
	if ls.homes[who]--; ls.homes[who] <= 0 {
		delete(ls.homes, who)
	}
	ls.mu.Unlock()
	ls.wait.Done()
}

// watch closes a lobby once its match has ended or nobody has been in it for a while.
func (ls *lobbies) watch(l *lobby, port uint16) {
	seen := ls.now()
	tick := time.NewTicker(min(time.Second, ls.limits.Empty/4+1))
	defer tick.Stop()
	for alive := true; alive; {
		select {
		case <-l.match.done():
			alive = false
		case <-tick.C:
			if l.match.people() > 0 {
				seen = ls.now()
			} else if ls.now().Sub(seen) > ls.limits.Empty {
				alive = false
			}
		}
	}
	ls.mu.Lock()
	delete(ls.open, l.code) // First, so that nobody is sent there any more.
	count := len(ls.open)
	ls.mu.Unlock()
	l.match.stop()
	<-l.match.done()
	ls.logf("closed the lobby on port %d, %d open", port, count)
	ls.release(port, l.opener) // Last, because finish waits for it.
}

// find looks up a code as somebody typed it.
func (ls *lobbies) find(who netip.Addr, typed string) (*lobby, error) {
	if !ls.missing.has(who) {
		return nil, errSlowDown // Also for a right code, or it would tell which ones are right.
	}
	ls.mu.Lock()
	l := ls.open[readCode(typed)]
	ls.mu.Unlock()
	if l == nil {
		ls.missing.take(who)
		return nil, errNoLobby
	}
	return l, nil
}

func (ls *lobbies) pass(l *lobby, version uint32) ([]byte, error) {
	if version != l.match.version() {
		return nil, errOtherVersion
	}
	return newPass(l.match.address(), version, l.match.key(), ls.now())
}

// finish opens no more lobbies, and waits until the last match is over or ctx is.
func (ls *lobbies) finish(ctx context.Context) {
	ls.mu.Lock()
	ls.closing = true
	ls.mu.Unlock()
	over := make(chan struct{})
	go func() { ls.wait.Wait(); close(over) }()
	select {
	case <-over:
		return
	case <-ctx.Done():
	}
	ls.mu.Lock()
	for _, l := range ls.open {
		l.match.stop()
	}
	ls.mu.Unlock()
	<-over
}
