package main

import (
	"encoding/json"
	"errors"
	"net/http"
	"sync"
	"time"
)

// mine is all that a game shows of its player's account.
type mine struct {
	Name     string   `json:"name"`
	Number   int      `json:"number"`
	Progress string   `json:"progress"` // For read_ledger in the game.
	Made     int64    `json:"made"`
	NoVoice  int64    `json:"no_voice_until,omitempty"`
	Banned   int64    `json:"banned_until,omitempty"`
	Why      string   `json:"ban_reason,omitempty"`
	Macs     int      `json:"macs"`
	Rescue   bool     `json:"rescue"` // There is a code to bring it back with.
	Avoided  []string `json:"avoided"`

	Online    int  `json:"online"`
	Playing   int  `json:"playing"`
	Strangers bool `json:"strangers"` // Quick match finds other people.
}

func (w *web) tell(rw http.ResponseWriter, r *http.Request, id int64, status int, key string) {
	a, err := w.store.byID(r.Context(), id)
	if err != nil {
		w.refuse(rw, err)
		return
	}
	m := mine{
		Name: a.Name, Number: a.Number, Progress: a.Progress, Made: a.Made.Unix(),
		Online: w.online.count(), Playing: w.lobbies.playing(), Strangers: w.lobbies.strangers,
	}
	if w.store.now().Before(a.NoVoice) {
		m.NoVoice = a.NoVoice.Unix()
	}
	if w.store.allowed(a) != nil {
		m.Banned, m.Why = a.Banned.Unix(), a.BanReason
	}
	if m.Macs, m.Rescue, err = w.store.macs(r.Context(), id); err == nil {
		m.Avoided, err = w.store.avoided(r.Context(), id)
	}
	if err == nil {
		err = w.store.seen(r.Context(), id)
	}
	if err != nil {
		w.refuse(rw, err)
		return
	}
	answer(rw, status, struct {
		Key string `json:"key,omitempty"` // Only once, for a Mac that is new to us.
		mine
	}{key, m})
}

// arrive makes an account for a name, or lets one more Mac into an account that has given out a code.
func (w *web) arrive(rw http.ResponseWriter, r *http.Request) {
	var q ask
	if json.NewDecoder(r.Body).Decode(&q) != nil {
		w.refuse(rw, errBadRequest)
		return
	}
	if err := w.copies.allow(q.Copy); err != nil {
		w.refuse(rw, err)
		return
	}
	who := w.caller(r)
	var key string
	var id int64
	var err error
	if q.Code != "" {
		if !w.knocking.has(who) {
			w.refuse(rw, errSlowDown)
			return
		}
		if id = w.codes.use(q.Code); id == 0 {
			id, err = w.store.byRescue(r.Context(), q.Code)
		}
		if errors.Is(err, errNoAccount) {
			w.knocking.take(who)
		}
		if err == nil {
			key, err = w.store.addMac(r.Context(), id)
		}
	} else {
		if cleanName(q.Name) == "" {
			w.refuse(rw, errBadName)
			return
		}
		if !w.arriving.take(who) {
			w.refuse(rw, errSlowDown)
			return
		}
		if key, err = w.store.join(r.Context(), q.Name); err == nil {
			var a account
			a, err = w.store.byKey(r.Context(), key)
			id = a.ID
		}
	}
	if err != nil {
		w.refuse(rw, err)
		return
	}
	w.online.here(id)
	w.tell(rw, r, id, http.StatusCreated, key)
}

func (w *web) me(rw http.ResponseWriter, r *http.Request, a account, _ ask) {
	w.tell(rw, r, a.ID, http.StatusOK, "")
}

// then answers with the account as it is after a change.
func (w *web) then(rw http.ResponseWriter, r *http.Request, a account, err error) {
	if err != nil {
		w.refuse(rw, err)
		return
	}
	w.lobbies.refresh(a.ID)
	w.tell(rw, r, a.ID, http.StatusOK, "")
}

func (w *web) do(rw http.ResponseWriter, r *http.Request, a account, q ask) {
	w.then(rw, r, a, w.store.do(r.Context(), a.ID, q.Do))
}

func (w *web) rename(rw http.ResponseWriter, r *http.Request, a account, q ask) {
	w.then(rw, r, a, w.store.rename(r.Context(), a, q.Name))
}

func (w *web) signOutOthers(rw http.ResponseWriter, r *http.Request, a account, q ask) {
	w.then(rw, r, a, w.store.signOutOthers(r.Context(), a.ID, q.Key))
}

func (w *web) meetAgain(rw http.ResponseWriter, r *http.Request, a account, q ask) {
	w.then(rw, r, a, w.store.meetAgain(r.Context(), a.ID, q.Name))
}

func (w *web) addMac(rw http.ResponseWriter, _ *http.Request, a account, _ ask) {
	answer(rw, http.StatusOK, map[string]any{"code": w.codes.give(a.ID), "seconds": int(macCodeLife / time.Second)})
}

func (w *web) rescue(rw http.ResponseWriter, r *http.Request, a account, _ ask) {
	code, err := w.store.newRescue(r.Context(), a.ID)
	if err != nil {
		w.refuse(rw, err)
		return
	}
	answer(rw, http.StatusOK, map[string]any{"code": code})
}

func (w *web) history(rw http.ResponseWriter, r *http.Request, a account, _ ask) {
	h, err := w.store.history(r.Context(), a.ID)
	if err != nil {
		w.refuse(rw, err)
		return
	}
	answer(rw, http.StatusOK, h)
}

func (w *web) forget(rw http.ResponseWriter, r *http.Request, a account, _ ask) {
	w.lobbies.throwOut(a.ID, "elsewhere")
	if err := w.store.forget(r.Context(), a.ID); err != nil {
		w.refuse(rw, err)
		return
	}
	w.online.gone(a.ID)
	answer(rw, http.StatusOK, map[string]bool{"deleted": true})
}

// macCodes are for connecting one more Mac. They are short, because somebody types them, so they work once and not for long.
type macCodes struct {
	now func() time.Time

	mu  sync.Mutex
	all map[string]macCode
}

type macCode struct {
	account int64
	until   time.Time
}

const (
	macCodeLetters = 10
	macCodeLife    = 10 * time.Minute
)

func (m *macCodes) give(id int64) string {
	m.mu.Lock()
	defer m.mu.Unlock()
	for code, c := range m.all {
		if c.account == id || m.now().After(c.until) {
			delete(m.all, code)
		}
	}
	code := newLetters(macCodeLetters)
	m.all[code] = macCode{id, m.now().Add(macCodeLife)}
	return code
}

// use returns 0 when the code opens nothing.
func (m *macCodes) use(typed string) int64 {
	code := readLetters(typed, macCodeLetters)
	m.mu.Lock()
	defer m.mu.Unlock()
	c, known := m.all[code]
	delete(m.all, code)
	if !known || m.now().After(c.until) {
		return 0
	}
	return c.account
}
