package main

import (
	_ "embed"
	"encoding/json"
	"errors"
	"html/template"
	"net/http"
	"net/netip"
)

type web struct {
	lobbies *lobbies
	origin  string // Such as https://play.example.com, for the links that players send each other.
}

func (w *web) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("POST /v1/lobbies", w.open)
	mux.HandleFunc("POST /v1/lobbies/{code}/passes", w.join)
	mux.HandleFunc("GET /j/{code}", w.invitation)
	mux.HandleFunc("GET /healthz", func(rw http.ResponseWriter, _ *http.Request) { rw.Write([]byte("ok\n")) })
	return http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(rw, r.Body, 4096)
		rw.Header().Set("Cache-Control", "no-store")
		rw.Header().Set("X-Content-Type-Options", "nosniff")
		mux.ServeHTTP(rw, r)
	})
}

type openRequest struct {
	Version  uint32 `json:"version"`
	Map      string `json:"map"`
	TeamSize int    `json:"team_size"`
}

type joinRequest struct {
	Version uint32 `json:"version"`
}

type wayIn struct {
	Code string `json:"code"`
	Link string `json:"link"`
	Pass []byte `json:"pass"` // Base64.
}

func (w *web) open(rw http.ResponseWriter, r *http.Request) {
	var ask openRequest
	if json.NewDecoder(r.Body).Decode(&ask) != nil {
		refuse(rw, errBadRequest)
		return
	}
	l, err := w.lobbies.create(r.Context(), caller(r), ask.Version, wanted{ask.Map, ask.TeamSize})
	if err != nil {
		refuse(rw, err)
		return
	}
	w.let(rw, l, ask.Version)
}

func (w *web) join(rw http.ResponseWriter, r *http.Request) {
	var ask joinRequest
	if json.NewDecoder(r.Body).Decode(&ask) != nil {
		refuse(rw, errBadRequest)
		return
	}
	l, err := w.lobbies.find(caller(r), r.PathValue("code"))
	if err != nil {
		refuse(rw, err)
		return
	}
	w.let(rw, l, ask.Version)
}

func (w *web) let(rw http.ResponseWriter, l *lobby, version uint32) {
	pass, err := w.lobbies.pass(l, version)
	if err != nil {
		refuse(rw, err)
		return
	}
	answer(rw, http.StatusCreated, wayIn{Code: l.code, Link: w.origin + "/j/" + l.code, Pass: pass})
}

func refuse(rw http.ResponseWriter, err error) {
	status := http.StatusInternalServerError
	switch {
	case errors.Is(err, errNoLobby):
		status = http.StatusNotFound
	case errors.Is(err, errOtherVersion):
		status = http.StatusConflict
	case errors.Is(err, errBusy):
		status = http.StatusServiceUnavailable
	case errors.Is(err, errSlowDown):
		status = http.StatusTooManyRequests
	case errors.Is(err, errBadRequest):
		status = http.StatusBadRequest
	default:
		err = errors.New("failed")
	}
	answer(rw, status, map[string]string{"error": err.Error()})
}

func answer(rw http.ResponseWriter, status int, what any) {
	rw.Header().Set("Content-Type", "application/json")
	rw.WriteHeader(status)
	json.NewEncoder(rw).Encode(what)
}

// caller is who asks. Players reach this service directly, so headers that claim something else are not believed.
func caller(r *http.Request) netip.Addr {
	at, _ := netip.ParseAddrPort(r.RemoteAddr)
	return at.Addr()
}

//go:embed invitation.html
var invitationPage string

var invitation = template.Must(template.New("invitation").Parse(invitationPage))

// invitation is what a friend sees who opens a link: a button that opens the game, and the code.
func (w *web) invitation(rw http.ResponseWriter, r *http.Request) {
	l, err := w.lobbies.find(caller(r), r.PathValue("code"))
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
