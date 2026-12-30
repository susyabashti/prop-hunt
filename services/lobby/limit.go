package main

import (
	"net/netip"
	"sync"
	"time"
)

// limiter lets each address do something a number of times at once, and then again at a steady pace.
type limiter struct {
	atOnce float64
	every  time.Duration
	now    func() time.Time

	mu     sync.Mutex
	left   map[netip.Addr]allowance
	tidied time.Time
}

type allowance struct {
	left float64
	at   time.Time
}

func newLimiter(atOnce int, every time.Duration, now func() time.Time) *limiter {
	return &limiter{atOnce: float64(atOnce), every: every, now: now, left: map[netip.Addr]allowance{}, tidied: now()}
}

// home is what one household has: a single IPv4 address, or a whole range of IPv6 ones.
func home(a netip.Addr) netip.Addr {
	a = a.Unmap().WithZone("")
	if a.Is6() {
		p, _ := a.Prefix(64)
		return p.Addr()
	}
	return a
}

// has says whether there is something left. take also uses it up.
func (l *limiter) has(who netip.Addr) bool  { return l.use(who, 0) }
func (l *limiter) take(who netip.Addr) bool { return l.use(who, 1) }

func (l *limiter) use(who netip.Addr, much float64) bool {
	who = home(who)
	l.mu.Lock()
	defer l.mu.Unlock()
	now := l.now()
	full := time.Duration(l.atOnce) * l.every
	if now.Sub(l.tidied) > full {
		for k, a := range l.left {
			if now.Sub(a.at) > full {
				delete(l.left, k)
			}
		}
		l.tidied = now
	}
	a, known := l.left[who]
	if !known {
		a = allowance{l.atOnce, now}
	}
	a.left = min(l.atOnce, a.left+float64(now.Sub(a.at))/float64(l.every))
	a.at = now
	ok := a.left >= 1
	if ok {
		a.left -= much
	}
	l.left[who] = a
	return ok
}
