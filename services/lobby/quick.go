package main

import (
	"context"
	"net/netip"
	"slices"
	"sync"
	"time"
)

// Somebody with a pass takes up a place before the match server knows them.
const comingFor = 10 * time.Second

// room says how many more people fit. The caller holds the lock.
func (ls *lobbies) room(l *lobby) int {
	for who, since := range l.coming {
		if ls.now().Sub(since) > comingFor {
			delete(l.coming, who)
		}
	}
	// Whoever came since the last look is no longer on their way. The match server only says how many there are.
	people := l.match.people()
	for range people - l.people {
		first := int64(0)
		for who, since := range l.coming {
			if first == 0 || since.Before(l.coming[first]) {
				first = who
			}
		}
		delete(l.coming, first)
	}
	l.people = people
	return 2*l.wanted.TeamSize - people - len(l.coming)
}

// fullest finds the lobby for strangers with the most people in it that still has room, so that matches fill up.
func (ls *lobbies) fullest(who int64, version uint32, maps []string, apart map[int64]bool) *lobby {
	ls.mu.Lock()
	defer ls.mu.Unlock()
	var best *lobby
	least := 0
	for _, l := range ls.open {
		room := ls.room(l)
		if !l.everyone || room < 1 || l.match.version() != version || !slices.Contains(maps, l.wanted.Map) || ls.at[who] == l {
			continue
		}
		if ls.anyAt(l, apart) {
			continue
		}
		if best == nil || room < least || room == least && l.code < best.code {
			best, least = l, room
		}
	}
	return best
}

func (ls *lobbies) anyAt(l *lobby, who map[int64]bool) bool {
	for id := range who {
		if ls.at[id] == l {
			return true
		}
	}
	return false
}

// quickMatch brings a player to others who want to play, or opens a lobby that the next ones come to. Until strangers are
// welcome here, everybody gets a lobby of their own.
func (ls *lobbies) quickMatch(ctx context.Context, from netip.Addr, a account, version uint32, maps []string, teamSize int) (*lobby, error) {
	if len(maps) == 0 || len(maps) > 64 {
		return nil, errBadRequest
	}
	if version != ls.version {
		return nil, errOtherVersion
	}
	if ls.strangers {
		select {
		case ls.quick <- struct{}{}:
			defer func() { <-ls.quick }()
		case <-ctx.Done():
			return nil, errBusy
		}
		apart, err := ls.store.apart(ctx, a.ID)
		if err != nil {
			return nil, err
		}
		if l := ls.fullest(a.ID, version, maps, apart); l != nil {
			return l, nil
		}
	}
	l, err := ls.create(ctx, from, a.ID, version, wanted{Map: maps[0], TeamSize: teamSize, Official: true})
	if err == nil && ls.strangers {
		ls.mu.Lock()
		l.everyone = true
		ls.mu.Unlock()
	}
	return l, err
}

// openToEveryone lets quick match fill up a lobby of friends, or stops it.
func (ls *lobbies) openToEveryone(l *lobby, who int64, everyone bool) error {
	if !ls.strangers {
		return errNotNow
	}
	if l.owner != who || !l.wanted.Official {
		return errNotYours
	}
	ls.mu.Lock()
	l.everyone = everyone
	ls.mu.Unlock()
	return nil
}

// presence counts who has the game open. Each game says so once a minute.
type presence struct {
	now func() time.Time

	mu   sync.Mutex
	last map[int64]time.Time
}

const presentFor = 150 * time.Second

func (p *presence) here(id int64) {
	p.mu.Lock()
	p.last[id] = p.now()
	p.mu.Unlock()
}

func (p *presence) gone(id int64) {
	p.mu.Lock()
	delete(p.last, id)
	p.mu.Unlock()
}

func (p *presence) count() int {
	p.mu.Lock()
	defer p.mu.Unlock()
	for id, at := range p.last {
		if p.now().Sub(at) > presentFor {
			delete(p.last, id)
		}
	}
	return len(p.last)
}
