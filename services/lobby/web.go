package main

import (
	_ "embed"
	"encoding/json"
	"errors"
	"html/template"
	"net/http"
	"net/netip"
	"strings"
	"time"
)

type web struct {
	lobbies *lobbies
	store   *store
	online  *presence
	codes   *macCodes
	origin  string // Such as https://play.example.com, for the links that players send each other.
	copies  *copies
	behind  bool // Something on this machine takes the requests and passes them on, such as tailscale serve.

	arriving *limiter // New accounts.
	knocking *limiter // Keys and codes that open no account, so that nobody can try them all.
}

func newWeb(ls *lobbies, origin string, behind bool) *web {
	return &web{
		lobbies: ls, store: ls.store, origin: origin, behind: behind,
		online:   &presence{now: ls.now, last: map[int64]time.Time{}},
		codes:    &macCodes{now: ls.now, all: map[string]macCode{}},
		arriving: newLimiter(6, 10*time.Minute, ls.now),
		knocking: newLimiter(20, 3*time.Second, ls.now),
	}
}

func (w *web) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("POST /v1/accounts", w.arrive)
	mux.HandleFunc("POST /v1/me", w.signedIn(w.me))
	mux.HandleFunc("POST /v1/me/do", w.signedIn(w.do))
	mux.HandleFunc("POST /v1/me/name", w.signedIn(w.rename))
	mux.HandleFunc("POST /v1/me/mac", w.signedIn(w.addMac))
	mux.HandleFunc("POST /v1/me/other-macs", w.signedIn(w.signOutOthers))
	mux.HandleFunc("POST /v1/me/rescue", w.signedIn(w.rescue))
	mux.HandleFunc("POST /v1/me/matches", w.signedIn(w.history))
	mux.HandleFunc("POST /v1/me/meet-again", w.signedIn(w.meetAgain))
	mux.HandleFunc("POST /v1/me/delete", w.signedIn(w.forget))
	mux.HandleFunc("POST /v1/lobbies", w.signedIn(w.open))
	mux.HandleFunc("POST /v1/lobbies/{code}/passes", w.signedIn(w.join))
	mux.HandleFunc("POST /v1/lobbies/{code}/everyone", w.signedIn(w.everyone))
	mux.HandleFunc("POST /v1/quick", w.signedIn(w.quick))
	mux.HandleFunc("GET /j/{code}", w.invitation)
	mux.HandleFunc("GET /healthz", func(rw http.ResponseWriter, _ *http.Request) { rw.Write([]byte("ok\n")) })
	return http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(rw, r.Body, 4096)
		rw.Header().Set("Cache-Control", "no-store")
		rw.Header().Set("X-Content-Type-Options", "nosniff")
		mux.ServeHTTP(rw, r)
	})
}

// ask is everything that a game may say. Each request uses a few of these.
type ask struct {
	Key      string   `json:"key"`  // Of the player's Mac.
	Copy     string   `json:"copy"` // Which copy of the game asks.
	Version  uint32   `json:"version"`
	Map      string   `json:"map"`
	Maps     []string `json:"maps"`
	TeamSize int      `json:"team_size"`
	Official bool     `json:"official"`
	Everyone bool     `json:"everyone"`
	Name     string   `json:"name"`
	Code     string   `json:"code"`
	Do       string   `json:"do"`
}

// signedIn finds out whose game asks. The key is in the body and not in a header, so that it is never in a log.
func (w *web) signedIn(then func(rw http.ResponseWriter, r *http.Request, a account, q ask)) http.HandlerFunc {
	return func(rw http.ResponseWriter, r *http.Request) {
		var q ask
		if json.NewDecoder(r.Body).Decode(&q) != nil {
			w.refuse(rw, errBadRequest)
			return
		}
		who := w.caller(r)
		if !w.knocking.has(who) {
			w.refuse(rw, errSlowDown)
			return
		}
		if err := w.copies.allow(q.Copy); err != nil {
			w.refuse(rw, err)
			return
		}
		a, err := w.store.byKey(r.Context(), q.Key)
		if errors.Is(err, errNoAccount) {
			w.knocking.take(who)
		}
		if err != nil {
			w.refuse(rw, err)
			return
		}
		w.online.here(a.ID)
		then(rw, r, a, q)
	}
}

type wayIn struct {
	Code string `json:"code"`
	Link string `json:"link"`
	Pass []byte `json:"pass"` // Base64.
	// The match runs on the machine that answers here. So players reach it at the address where they found this service,
	// even if the pass names another one. In a private network such as Tailscale, a friend may know this machine by an
	// address of their own.
	Beside bool `json:"beside"`
	// It pays. Otherwise it is only for fun.
	Official bool `json:"official"`
}

func (w *web) open(rw http.ResponseWriter, r *http.Request, a account, q ask) {
	err := w.store.allowed(a)
	var l *lobby
	if err == nil {
		l, err = w.lobbies.create(r.Context(), w.caller(r), a.ID, q.Version, wanted{Map: q.Map, TeamSize: q.TeamSize, Official: q.Official})
	}
	w.let(rw, l, err, q.Version, a)
}

func (w *web) join(rw http.ResponseWriter, r *http.Request, a account, q ask) {
	err := w.store.allowed(a)
	var l *lobby
	if err == nil {
		l, err = w.lobbies.find(w.caller(r), r.PathValue("code"))
	}
	w.let(rw, l, err, q.Version, a)
}

func (w *web) quick(rw http.ResponseWriter, r *http.Request, a account, q ask) {
	err := w.store.allowed(a)
	var l *lobby
	if err == nil {
		l, err = w.lobbies.quickMatch(r.Context(), w.caller(r), a, q.Version, q.Maps, q.TeamSize)
	}
	w.let(rw, l, err, q.Version, a)
}

func (w *web) everyone(rw http.ResponseWriter, r *http.Request, a account, q ask) {
	l, err := w.lobbies.find(w.caller(r), r.PathValue("code"))
	if err == nil {
		err = w.lobbies.openToEveryone(l, a.ID, q.Everyone)
	}
	if err != nil {
		w.refuse(rw, err)
		return
	}
	answer(rw, http.StatusOK, map[string]bool{"everyone": q.Everyone})
}

func (w *web) let(rw http.ResponseWriter, l *lobby, err error, version uint32, a account) {
	var pass []byte
	if err == nil {
		pass, err = w.lobbies.pass(l, version, a)
	}
	if err != nil {
		w.refuse(rw, err)
		return
	}
	answer(rw, http.StatusCreated, wayIn{Code: l.code, Link: w.origin + "/j/" + l.code, Pass: pass, Beside: true, Official: l.wanted.Official})
}

func (w *web) refuse(rw http.ResponseWriter, err error) {
	status := http.StatusInternalServerError
	said := map[string]any{}
	var ban banned
	switch {
	case errors.As(err, &ban):
		status = http.StatusForbidden
		said["until"], said["reason"] = ban.until.Unix(), ban.reason
		err = errBanned
	case errors.Is(err, errNoLobby):
		status, err = http.StatusNotFound, errNoLobby
	case errors.Is(err, errOtherVersion):
		status, err = http.StatusConflict, errOtherVersion
	case errors.Is(err, errBusy):
		status, err = http.StatusServiceUnavailable, errBusy
	case errors.Is(err, errSlowDown):
		status, err = http.StatusTooManyRequests, errSlowDown
	case errors.Is(err, errBadRequest):
		status, err = http.StatusBadRequest, errBadRequest
	case errors.Is(err, errNoAccount):
		status, err = http.StatusUnauthorized, errNoAccount
	case errors.Is(err, errBadName):
		status, err = http.StatusUnprocessableEntity, errBadName
	case errors.Is(err, errNotNow):
		status, err = http.StatusUnprocessableEntity, errNotNow
	case errors.Is(err, errUnknownCopy):
		status, err = http.StatusForbidden, errUnknownCopy
	case errors.Is(err, errNotYours):
		status, err = http.StatusForbidden, errNotYours
	default:
		w.lobbies.logf("a request failed: %v", err)
		err = errors.New("failed")
	}
	said["error"] = err.Error()
	answer(rw, status, said)
}

func answer(rw http.ResponseWriter, status int, what any) {
	rw.Header().Set("Content-Type", "application/json")
	rw.WriteHeader(status)
	json.NewEncoder(rw).Encode(what)
}

// caller is who asks. What a header claims is believed only when it comes from this machine, and only with -origin.
func (w *web) caller(r *http.Request) netip.Addr {
	at, _ := netip.ParseAddrPort(r.RemoteAddr)
	who := at.Addr()
	if w.behind && who.IsLoopback() {
		all := strings.Split(r.Header.Get("X-Forwarded-For"), ",")
		if said, err := netip.ParseAddr(strings.TrimSpace(all[len(all)-1])); err == nil { // The last one is from the program in front.
			return said
		}
	}
	return who
}

//go:embed invitation.html
var invitationPage string

var invitation = template.Must(template.New("invitation").Parse(invitationPage))

// invitation is what a friend sees who opens a link: a button that opens the game, and the code.
func (w *web) invitation(rw http.ResponseWriter, r *http.Request) {
	l, err := w.lobbies.find(w.caller(r), r.PathValue("code"))
	rw.Header().Set("Content-Type", "text/html; charset=utf-8")
	rw.Header().Set("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; img-src data:")
	rw.Header().Set("Referrer-Policy", "no-referrer")
	var page struct {
		Code string
		Game template.URL
	}
	switch {
	case errors.Is(err, errSlowDown):
		rw.WriteHeader(http.StatusTooManyRequests)
	case err != nil:
		rw.WriteHeader(http.StatusNotFound)
	default:
		page.Code = l.code
		page.Game = template.URL("fistful://join/" + l.code)
	}
	invitation.Execute(rw, page)
}
