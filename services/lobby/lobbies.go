package main

import (
	"context"
	"errors"
	"net/netip"
	"os"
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
	errNotYours     = errors.New("not_yours") // Only whoever opened a lobby may open it to everyone.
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
	wanted wanted
	opener netip.Addr // Only to count how many one home has open. Never written to a log.
	owner  int64      // The account that opened it.

	// The rest is guarded by lobbies.mu.
	everyone bool                // Quick match may send anybody here.
	coming   map[int64]time.Time // Who was given a pass, and when.
	people   int                 // How many were there when somebody last looked. See room.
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

	store     *store
	results   *results
	strangers bool          // Quick match brings people together who do not know each other.
	quick     chan struct{} // One at a time, or two who look at the same moment would open a lobby each.

	mu      sync.Mutex
	open    map[string]*lobby
	at      map[int64]*lobby // Where each account was sent last. It can only be in one match.
	ports   map[uint16]bool
	homes   map[netip.Addr]int
	closing bool
	wait    sync.WaitGroup
}

func newLobbies(l limits, s starter, accounts *store, results *results, version uint32, maps map[string]bool, logf func(string, ...any)) *lobbies {
	now := time.Now
	ls := &lobbies{
		limits: l, starter: s, now: now, logf: logf, version: version, maps: maps,
		opening: newLimiter(6, 20*time.Second, now),
		missing: newLimiter(20, 3*time.Second, now),
		store:   accounts, results: results, quick: make(chan struct{}, 1),
		open: map[string]*lobby{}, at: map[int64]*lobby{}, ports: map[uint16]bool{}, homes: map[netip.Addr]int{},
	}
	results.paid = ls.refresh
	return ls
}

// create opens a lobby and returns once players can connect to it.
func (ls *lobbies) create(ctx context.Context, who netip.Addr, owner int64, version uint32, w wanted) (*lobby, error) {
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
	news := make(chan struct{}, 1)
	w.told = func() {
		select {
		case news <- struct{}{}:
		default: // It is on its way already.
		}
	}
	path, err := ls.results.begin(newLetters(12), w)
	if err != nil {
		ls.release(port, who)
		ls.logf("no file for the results of a match: %v", err)
		return nil, errBusy
	}
	w.results = path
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
		os.Remove(path)
		if !errors.Is(err, errOtherVersion) {
			ls.logf("no match could be started: %v", err)
			err = errBusy
		}
		return nil, err
	}

	l := &lobby{match: m, wanted: w, opener: who, owner: owner, coming: map[int64]time.Time{}}
	ls.mu.Lock()
	for l.code == "" || ls.open[l.code] != nil {
		l.code = newCode()
	}
	ls.open[l.code] = l
	count := len(ls.open)
	ls.mu.Unlock()
	ls.logf("opened a lobby on port %d, map %s, %d open", port, w.Map, count)
	go ls.results.follow(path, news, m.done())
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
	for who, where := range ls.at {
		if where == l {
			delete(ls.at, who)
		}
	}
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

// pass lets a player into a lobby, and takes them out of any other.
func (ls *lobbies) pass(l *lobby, version uint32, a account) ([]byte, error) {
	if version != l.match.version() {
		return nil, errOtherVersion
	}
	ls.mu.Lock()
	before := ls.at[a.ID]
	ls.at[a.ID] = l
	ls.room(l) // Whoever has arrived is not this one.
	l.coming[a.ID] = ls.now()
	ls.mu.Unlock()
	if before != nil && before != l {
		before.match.tell(wordOut(a.ID, "elsewhere"))
	}
	l.match.tell(wordOnPlayer(a)) // Before they can be there.
	return newPass(l.match.address(), version, l.match.key(), a.ID, ls.now())
}

// refresh tells the match that an account is in how it looks now: after it was paid, or opened a barrel.
func (ls *lobbies) refresh(id int64) {
	ls.mu.Lock()
	l := ls.at[id]
	ls.mu.Unlock()
	if l == nil {
		return
	}
	if a, err := ls.store.byID(context.Background(), id); err == nil {
		l.match.tell(wordOnPlayer(a))
	}
}

// throwOut takes an account out of its match. The reason is for the player: "banned" or "elsewhere".
func (ls *lobbies) throwOut(id int64, why string) {
	ls.mu.Lock()
	l := ls.at[id]
	delete(ls.at, id)
	ls.mu.Unlock()
	if l != nil {
		l.match.tell(wordOut(id, why))
	}
}

func (ls *lobbies) count() int {
	ls.mu.Lock()
	defer ls.mu.Unlock()
	return len(ls.open)
}

// playing counts everyone who is in a match right now.
func (ls *lobbies) playing() int {
	ls.mu.Lock()
	defer ls.mu.Unlock()
	n := 0
	for _, l := range ls.open {
		n += l.match.people()
	}
	return n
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
