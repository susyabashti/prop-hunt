package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// simpleRules pay 100 XP for every round, and a barrel for every match.
type simpleRules struct{}

func (simpleRules) obey(_ context.Context, _ time.Time, order, progress string) (string, error) {
	words := strings.Fields(order)
	barrels, total, of := 0, 0, ""
	fmt.Sscanf(progress, "# barrels %d\nmatch-so-far %d\nmatch-of %s\n", &barrels, &total, &of)
	switch words[0] {
	case "new":
	case "pay":
		if words[1] != of {
			total, of = 0, words[1]
			barrels++
		}
		total += 100
	case "open":
		if barrels == 0 {
			return "", errNotNow
		}
		barrels--
	}
	return fmt.Sprintf("# barrels %d\nmatch-so-far %d\nmatch-of %s\n", barrels, total, of), nil
}

func newStore(t *testing.T) *store {
	t.Helper()
	s, err := openStore(t.TempDir(), simpleRules{}, t.Logf)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.close)
	return s
}

func mustJoin(t *testing.T, s *store, name string) (account, string) {
	t.Helper()
	key, err := s.join(t.Context(), name)
	if err != nil {
		t.Fatalf("no account for %s: %v", name, err)
	}
	a, err := s.byKey(t.Context(), key)
	if err != nil || a.Name != name || a.Number < 1 || a.Number > 9999 || a.ID == 0 {
		t.Fatalf("%+v: %v", a, err)
	}
	return a, key
}

func again(t *testing.T, s *store, a account) account {
	t.Helper()
	a, err := s.byID(t.Context(), a.ID)
	if err != nil {
		t.Fatal(err)
	}
	return a
}

func TestCleanName(t *testing.T) {
	for typed, want := range map[string]string{
		"Ada": "Ada", "  Ada   L. ": "Ada L.", "Zoë": "Zoë", "עדה": "עדה", "李小龙": "李小龙", "A": "", "": "", "..": "", "Ada #12": "", "Ada\u202e": "", "<b>": "",
		"Fourteen Wide X": "", "Fourteen Wide ": "Fourteen Wide", "a\u0301\u0301\u0301\u0301b": "", "\xff\xfe\xfd": "",
	} {
		if got := cleanName(typed); got != want {
			t.Errorf("%q gives %q, not %q", typed, got, want)
		}
	}
}

func TestEveryRoundIsPaidOnce(t *testing.T) {
	s := newStore(t)
	a, _ := mustJoin(t, s, "Ada")
	b, _ := mustJoin(t, s, "Grace")
	one := round{Account: a.ID, Match: "M-1", Map: "village", TeamSize: 4, Deeds: "19 00", Round: 1, People: 2, Won: true, Hid: true, Survived: true, Hidden: 120, Disguise: "barrel", OurWins: 1}
	for range 3 {
		if err := s.pay(t.Context(), one); err != nil {
			t.Fatal(err)
		}
	}
	two := one
	two.Round, two.Hid, two.Survived, two.Hidden, two.Catches, two.Disguise, two.OurWins, two.Over, two.MatchWon = 2, false, false, 0, 3, "", 2, true, true
	lost := round{Account: a.ID, Match: "M-2", Map: "harbor", TeamSize: 4, Deeds: "19 00", Round: 1, Hid: true, Hidden: 40, Disguise: "crate", TheirWins: 1}
	other := one
	other.Account = b.ID
	gone := one
	gone.Account = 12345
	for _, r := range []round{two, lost, other, gone, two} {
		if err := s.pay(t.Context(), r); err != nil {
			t.Fatal(err)
		}
	}
	h, err := s.history(t.Context(), a.ID)
	if err != nil {
		t.Fatal(err)
	}
	if want := (numbers{Matches: 1, Won: 1, Rounds: 3, Hidings: 2, Survived: 1, Catches: 3, Hidden: 160, LongestHidden: 120, Map: "village", Disguise: "barrel"}); h.Numbers != want {
		t.Errorf("%+v, not %+v", h.Numbers, want)
	}
	if len(h.Matches) != 2 {
		t.Fatalf("%+v", h.Matches)
	}
	for _, m := range h.Matches {
		if m.Map == "village" && (m.XP != 200 || !m.Won || !m.Over || m.OurWins != 2 || m.Catches != 3 || m.Hidden != 120 || len(m.With) != 1 || m.With[0] != b.FullName()) {
			t.Errorf("the match in the village: %+v", m)
		}
		if m.Map == "harbor" && (m.XP != 100 || m.Won || m.Over || m.TheirWins != 1 || len(m.With) != 0) {
			t.Errorf("the match in the harbor: %+v", m)
		}
	}
}

func TestBarrels(t *testing.T) {
	s := newStore(t)
	a, _ := mustJoin(t, s, "Ada")
	if err := s.do(t.Context(), a.ID, "open deep a b c"); !errors.Is(err, errNotNow) {
		t.Errorf("a barrel out of nothing: %v", err)
	}
	s.pay(t.Context(), round{Account: a.ID, Match: "M-1", Deeds: "19 00", Round: 1})
	if err := s.do(t.Context(), a.ID, "open deep a b c"); err != nil {
		t.Error(err)
	}
	for _, wish := range []string{"", "pay M-9 19 00", "new", "open a b c", "open deep a b  c", "open deep a\nb c", "keep 1 2", "fly"} {
		if err := s.do(t.Context(), a.ID, wish); !errors.Is(err, errBadRequest) {
			t.Errorf("%q: %v", wish, err)
		}
	}
}

func TestResultsSurviveARestart(t *testing.T) {
	s := newStore(t)
	a, _ := mustJoin(t, s, "Ada")
	b, _ := mustJoin(t, s, "Grace")
	paid := 0
	r := &results{folder: filepath.Join(t.TempDir(), "results"), store: s, paid: func(int64) { paid++ }, logf: t.Logf}
	path, err := r.begin("LOBBY", wanted{Map: "village", TeamSize: 4, Official: true})
	if err != nil {
		t.Fatal(err)
	}
	write := func(text string) {
		f, err := os.OpenFile(path, os.O_APPEND|os.O_WRONLY, 0)
		if err != nil {
			t.Fatal(err)
		}
		defer f.Close()
		f.WriteString(text)
	}
	write(fmt.Sprintf("round %x 1 19 00 round=1 people=2 won=1 catches=2 disguise=\nnonsense\nround %x 1 19 00 rou", a.ID, b.ID))
	at, err := r.settle(t.Context(), path, 0)
	if err != nil || paid != 1 {
		t.Fatalf("%d paid, %v", paid, err)
	}
	write(fmt.Sprintf("nd=1 people=2 won=0\nsaid %x %x 1 cheating round=1 hits=9\nsaid %x %x 1 avoid round=1\n", a.ID, b.ID, b.ID, a.ID))
	if _, err = r.settle(t.Context(), path, at); err != nil || paid != 2 {
		t.Fatalf("%d paid, %v", paid, err)
	}
	// As if the service had stopped in between, and knew nothing about how far it got.
	if err := r.catchUp(); err != nil {
		t.Fatal(err)
	}
	for range 100 {
		if _, err := os.Stat(path); err != nil {
			break
		}
		time.Sleep(20 * time.Millisecond)
	}
	if _, err := os.Stat(path); err == nil {
		t.Error("the file is still there")
	}
	h, _ := s.history(t.Context(), a.ID)
	if h.Numbers.Rounds != 1 || h.Matches[0].XP != 100 {
		t.Errorf("%+v", h)
	}
	all, err := s.suspects(t.Context())
	if err != nil || len(all) != 1 || all[0].ID != b.ID || len(all[0].Reports) != 1 || all[0].Reports[0].Facts != "round=1 hits=9" || all[0].Reports[0].Map != "village" {
		t.Errorf("%+v, %v", all, err)
	}
	if apart, err := s.apart(t.Context(), a.ID); err != nil || !apart[b.ID] {
		t.Errorf("whoever is avoided does not keep away: %v, %v", apart, err)
	}

	// What happens in a match for fun pays nothing, but reports from it count.
	path, _ = r.begin("FUN", wanted{Map: "harbor", TeamSize: 4})
	write(fmt.Sprintf("round %x 1 19 00 round=1 people=2\nsaid %x %x 1 insults round=1\n", a.ID, b.ID, a.ID))
	if _, err := r.settle(t.Context(), path, 0); err != nil {
		t.Fatal(err)
	}
	if h, _ := s.history(t.Context(), a.ID); h.Numbers.Rounds != 1 {
		t.Error("a match for fun was paid")
	}
	if all, _ := s.suspects(t.Context()); len(all) != 2 {
		t.Errorf("%d have reports", len(all))
	}
}

func TestBackups(t *testing.T) {
	s := newStore(t)
	mustJoin(t, s, "Ada")
	folder := t.TempDir()
	day := time.Date(2027, 1, 1, 12, 0, 0, 0, time.UTC)
	s.now = func() time.Time { return day }
	for range backupsKept + 3 {
		for range 2 {
			if err := s.backUp(t.Context(), folder); err != nil {
				t.Fatal(err)
			}
		}
		day = day.Add(24 * time.Hour)
	}
	all, _ := filepath.Glob(filepath.Join(folder, "*"))
	if len(all) != backupsKept || filepath.Base(all[0]) != "accounts-2027-01-04.db" {
		t.Fatalf("%v", all)
	}
	// It opens like the real one.
	home := t.TempDir()
	b, _ := os.ReadFile(all[len(all)-1])
	os.WriteFile(filepath.Join(home, "accounts.db"), b, 0o600)
	copied, err := openStore(home, simpleRules{}, t.Logf)
	if err != nil {
		t.Fatal(err)
	}
	defer copied.close()
	var n int
	if copied.db.QueryRow("SELECT count(*) FROM accounts WHERE name = 'Ada'").Scan(&n); n != 1 {
		t.Error("nobody is in the copy")
	}
}

// --- As a game sees it ---

type site struct {
	t     *testing.T
	w     *web
	h     http.Handler
	s     *pretender
	store *store
}

func newSite(t *testing.T) *site {
	store := newStore(t)
	s := &pretender{proto: 15}
	ls := newLobbies(usualLimits, s, store, &results{folder: t.TempDir(), store: store, logf: t.Logf}, 15, map[string]bool{"village": true, "harbor": true}, t.Logf)
	t.Cleanup(func() {
		now, cancel := context.WithCancel(context.Background())
		cancel()
		ls.finish(now)
	})
	w := newWeb(ls, "https://play.example.com", false)
	return &site{t, w, w.routes(), s, store}
}

func (s *site) send(method, path, body string) *httptest.ResponseRecorder {
	r := httptest.NewRequest(method, path, strings.NewReader(body))
	r.RemoteAddr = "198.51.100.1:5000"
	r.Header.Set("X-Forwarded-For", "203.0.113.9")
	rw := httptest.NewRecorder()
	s.h.ServeHTTP(rw, r)
	return rw
}

type object = map[string]any

func (s *site) ask(path string, status int, q object) object {
	s.t.Helper()
	body, _ := json.Marshal(q)
	got := s.send("POST", path, string(body))
	var a object
	if json.Unmarshal(got.Body.Bytes(), &a) != nil || got.Code != status {
		s.t.Fatalf("%s %s gives %d %s", path, body, got.Code, got.Body)
	}
	return a
}

func (s *site) join(name string) (key string, id int64) {
	s.t.Helper()
	key = s.ask("/v1/accounts", 201, object{"name": name})["key"].(string)
	a, err := s.store.byKey(s.t.Context(), key)
	if err != nil {
		s.t.Fatal(err)
	}
	return key, a.ID
}

func TestAccountsOverTheWeb(t *testing.T) {
	s := newSite(t)
	first := s.ask("/v1/accounts", 201, object{"name": " Ada "})
	key := first["key"].(string)
	if first["name"] != "Ada" || first["macs"] != 1. || first["rescue"] != false || first["online"] != 1. || first["progress"] == "" {
		t.Errorf("%v", first)
	}
	if me := s.ask("/v1/me", 200, object{"key": key}); me["number"] != first["number"] || me["key"] != nil {
		t.Errorf("%v", me)
	}
	s.ask("/v1/accounts", 422, object{"name": "#"})
	if e := s.ask("/v1/me", 401, object{"key": "nonsense"}); e["error"] != "no_account" {
		t.Errorf("%v", e)
	}

	// A second Mac.
	code := s.ask("/v1/me/mac", 200, object{"key": key})["code"].(string)
	second := s.ask("/v1/accounts", 201, object{"code": strings.ToLower(code[:5]) + " " + code[5:]})
	if second["number"] != first["number"] || second["macs"] != 2. || second["key"] == key {
		t.Errorf("%v", second)
	}
	s.ask("/v1/accounts", 401, object{"code": code}) // Only once.

	// The Mac is gone.
	old := s.ask("/v1/me/rescue", 200, object{"key": key})["code"].(string)
	rescue := s.ask("/v1/me/rescue", 200, object{"key": key})["code"].(string)
	s.ask("/v1/accounts", 401, object{"code": old})
	third := s.ask("/v1/accounts", 201, object{"code": rescue})["key"].(string)
	if me := s.ask("/v1/me/other-macs", 200, object{"key": third}); me["macs"] != 1. || me["rescue"] != true {
		t.Errorf("%v", me)
	}
	s.ask("/v1/me", 401, object{"key": key})

	s.ask("/v1/me/name", 422, object{"key": third, "name": ""})
	if me := s.ask("/v1/me/name", 200, object{"key": third, "name": "ADA"}); me["name"] != "ADA" || me["number"] != first["number"] {
		t.Errorf("%v", me)
	}
	s.ask("/v1/me/name", 422, object{"key": third, "name": "Grace"}) // Not twice a day.
	s.ask("/v1/me/do", 422, object{"key": third, "do": "open deep a b c"})
	s.ask("/v1/me/do", 400, object{"key": third, "do": "pay M 19 00"})
	s.ask("/v1/me/matches", 200, object{"key": third})

	s.ask("/v1/me/delete", 200, object{"key": third})
	s.ask("/v1/me", 401, object{"key": third})
	s.ask("/v1/accounts", 401, object{"code": rescue})
	var left int
	if s.store.db.QueryRow("SELECT (SELECT count(*) FROM accounts) + (SELECT count(*) FROM ways_in)").Scan(&left); left != 0 {
		t.Errorf("%d rows are left", left)
	}
}

func TestTooManyMacs(t *testing.T) {
	s := newStore(t)
	a, first := mustJoin(t, s, "Ada")
	now := time.Now()
	s.now = func() time.Time { now = now.Add(time.Second); return now }
	var last string
	for range mostMacs {
		last, _ = s.addMac(t.Context(), a.ID)
	}
	if _, err := s.byKey(t.Context(), first); !errors.Is(err, errNoAccount) {
		t.Errorf("the first Mac: %v", err)
	}
	if _, err := s.byKey(t.Context(), last); err != nil {
		t.Errorf("the newest Mac: %v", err)
	}
	if _, err := s.addMac(t.Context(), 99); !errors.Is(err, errNoAccount) {
		t.Errorf("a key for nobody: %v", err)
	}
}

func TestLobbiesOverTheWeb(t *testing.T) {
	s := newSite(t)
	key, id := s.join("Ada")
	opened := s.ask("/v1/lobbies", 201, object{"key": key, "version": 15, "map": "village", "team_size": 5, "official": true})
	code := opened["code"].(string)
	if opened["link"] != "https://play.example.com/j/"+code || opened["official"] != true || opened["beside"] != true {
		t.Errorf("%v", opened)
	}
	m := s.s.last()
	if len(m.words) != 1 || !strings.HasPrefix(m.words[0], fmt.Sprintf("player %x 0 %x ", id, again(t, s.store, account{ID: id}).FullName())) {
		t.Errorf("the match server was told %q", m.words)
	}
	passes := "/v1/lobbies/" + code + "/passes"
	if way := s.ask(passes, 201, object{"key": key, "version": 15}); !strings.HasPrefix(way["pass"].(string), "TkVUQ09ERSAxLjAz") {
		t.Errorf("%v", way)
	}
	s.ask(passes, 409, object{"key": key, "version": 14})
	s.ask(passes, 401, object{"version": 15})
	s.ask("/v1/lobbies/ZZZZZZ/passes", 404, object{"key": key, "version": 15})
	for _, c := range []struct {
		method, path, body string
		status             int
		says               string
	}{
		{"POST", passes, `nonsense`, 400, "bad_request"},
		{"POST", "/v1/lobbies", `{"version":15,"map":"` + strings.Repeat("x", 5000) + `"}`, 400, "bad_request"},
		{"GET", "/j/" + code, "", 200, `href="fistful://join/` + code + `"`},
		{"GET", "/j/%3Cscript%3E", "", 404, "This lobby is closed"},
		{"GET", "/healthz", "", 200, "ok"},
		{"GET", "/v1/lobbies", "", 405, ""},
	} {
		if got := s.send(c.method, c.path, c.body); got.Code != c.status || !strings.Contains(got.Body.String(), c.says) {
			t.Errorf("%s %s gives %d %s", c.method, c.path, got.Code, got.Body)
		}
	}
	if len(s.w.lobbies.missing.left) != 1 {
		t.Error("a header was believed")
	}

	// In one match at a time.
	s.ask("/v1/lobbies", 201, object{"key": key, "version": 15, "map": "harbor", "team_size": 4})
	if last := m.words[len(m.words)-1]; last != fmt.Sprintf("out %x elsewhere", id) {
		t.Errorf("the first match was told %q", last)
	}
}

func TestQuickMatch(t *testing.T) {
	s := newSite(t)
	keys, ids := make([]string, 6), make([]int64, 6)
	for i := range keys {
		keys[i], ids[i] = s.join("Ada")
	}
	quick := func(who int, maps ...string) string {
		t.Helper()
		way := s.ask("/v1/quick", 201, object{"key": keys[who], "version": 15, "maps": maps, "team_size": 4})
		if way["official"] != true {
			t.Errorf("%v", way)
		}
		return way["code"].(string)
	}
	s.w.lobbies.limits.Matches, s.w.lobbies.limits.PerHome = 20, 20
	s.w.lobbies.opening = newLimiter(20, time.Second, time.Now)
	// Strangers are not welcome yet, so everybody plays by themselves.
	if quick(0, "village") == quick(1, "village") {
		t.Error("they met")
	}
	s.w.lobbies.strangers = true
	a := quick(0, "village")
	if b := quick(1, "harbor", "village"); b != a {
		t.Error("the second one did not find the first")
	}
	if c := quick(2, "harbor"); c == a {
		t.Error("on a map they do not want")
	}
	s.store.hear(t.Context(), said{By: ids[3], About: ids[1], What: "avoid"})
	if d := quick(3, "village"); d == a {
		t.Error("with somebody they avoid")
	}
	me := s.ask("/v1/me", 200, object{"key": keys[3]})
	avoided := me["avoided"].([]any)
	if len(avoided) != 1 || me["strangers"] != true || me["online"] != 6. {
		t.Fatalf("%v", me)
	}
	s.ask("/v1/me/meet-again", 200, object{"key": keys[3], "name": avoided[0]})
	if apart, _ := s.store.apart(t.Context(), ids[1]); len(apart) != 0 {
		t.Error("they are still kept apart")
	}
	// It is full now.
	s.w.lobbies.mu.Lock()
	l := s.w.lobbies.open[a]
	s.w.lobbies.mu.Unlock()
	l.match.(*pretend).count.Store(8)
	if e := quick(4, "village"); e == a {
		t.Error("there was no room")
	}
}

func TestFriendsLetEverybodyIn(t *testing.T) {
	s := newSite(t)
	ada, _ := s.join("Ada")
	grace, _ := s.join("Grace")
	code := s.ask("/v1/lobbies", 201, object{"key": ada, "version": 15, "map": "village", "team_size": 4, "official": true})["code"].(string)
	s.ask("/v1/lobbies/"+code+"/everyone", 422, object{"key": ada, "everyone": true}) // Strangers are not welcome at all.
	s.w.lobbies.strangers = true
	s.ask("/v1/lobbies/"+code+"/everyone", 403, object{"key": grace, "everyone": true})
	s.ask("/v1/lobbies/"+code+"/everyone", 200, object{"key": ada, "everyone": true})
	if way := s.ask("/v1/quick", 201, object{"key": grace, "version": 15, "maps": []string{"village"}, "team_size": 4}); way["code"] != code {
		t.Errorf("%v", way)
	}
}

func TestPresence(t *testing.T) {
	now := time.Now()
	p := &presence{now: func() time.Time { return now }, last: map[int64]time.Time{}}
	p.here(1)
	p.here(2)
	p.here(2)
	now = now.Add(time.Minute)
	p.here(3)
	if p.count() != 3 {
		t.Errorf("%d are here", p.count())
	}
	now = now.Add(presentFor - 30*time.Second)
	if p.gone(4); p.count() != 1 {
		t.Errorf("%d are left", p.count())
	}
}

func TestDecisions(t *testing.T) {
	s := newSite(t)
	page := (&admin{s.w, "THEKEY"}).routes()
	visit := func(method, path, key, site string, form url.Values) *httptest.ResponseRecorder {
		r := httptest.NewRequest(method, path, strings.NewReader(form.Encode()))
		r.Header.Set("Content-Type", "application/x-www-form-urlencoded")
		r.Header.Set("Sec-Fetch-Site", site)
		if key != "" {
			r.SetBasicAuth("me", key)
		}
		rw := httptest.NewRecorder()
		page.ServeHTTP(rw, r)
		return rw
	}
	otto, id := s.join("Otto")
	ada, by := s.join("Ada")
	s.ask("/v1/lobbies", 201, object{"key": otto, "version": 15, "map": "village", "team_size": 4})
	m := s.s.last()
	hear := func(what string) {
		t.Helper()
		if err := s.store.hear(t.Context(), said{By: by, About: id, What: what, Lobby: "L", Match: "L-1", Map: "village", Facts: "round=2 hits=31 shots=32"}); err != nil {
			t.Fatal(err)
		}
	}
	hear("cheating")
	hear("cheating") // Once is enough.
	hear("name")

	for _, key := range []string{"", "WRONG"} {
		if got := visit("GET", "/", key, "none", nil); got.Code != 401 || strings.Contains(got.Body.String(), "Otto") {
			t.Errorf("with the key %q: %d", key, got.Code)
		}
	}
	got := visit("GET", "/", "THEKEY", "none", nil).Body.String()
	for _, want := range []string{"Otto #", "2 reports", "from 1 person", "Cheating", "A bad name", "hits 31", "2 online"} {
		if !strings.Contains(got, want) {
			t.Errorf("the page does not say %q", want)
		}
	}
	decide := func(verdict, reason string) {
		t.Helper()
		if got := visit("POST", "/decide", "THEKEY", "same-origin", url.Values{"account": {fmt.Sprint(id)}, "verdict": {verdict}, "reason": {reason}}); got.Code != http.StatusSeeOther {
			t.Fatalf("%s: %d %s", verdict, got.Code, got.Body)
		}
	}
	if got := visit("POST", "/decide", "THEKEY", "cross-site", url.Values{"account": {fmt.Sprint(id)}, "verdict": {"ban"}}); got.Code != 403 {
		t.Errorf("another site could ban: %d", got.Code)
	}
	decide("rename", "")
	if a := again(t, s.store, account{ID: id}); a.Name != "Player" {
		t.Errorf("still called %s", a.Name)
	}
	s.ask("/v1/me/name", 200, object{"key": otto, "name": "Otto"}) // At once, although names change only once a day.
	if all, _ := s.store.suspects(t.Context()); len(all) != 0 {
		t.Error("it still waits")
	}
	decide("no-voice", "")
	if until := s.ask("/v1/me", 200, object{"key": otto})["no_voice_until"].(float64); int64(until) < time.Now().Add(6*24*time.Hour).Unix() {
		t.Errorf("silent until %f", until)
	}
	decide("ban-week", "Aimed by a program")
	if last := m.words[len(m.words)-1]; last != fmt.Sprintf("out %x banned", id) {
		t.Errorf("the match was told %q", last)
	}
	for _, path := range []string{"/v1/lobbies", "/v1/quick", "/v1/lobbies/ZZZZZZ/passes"} {
		if e := s.ask(path, 403, object{"key": otto, "version": 15, "map": "village", "maps": []string{"village"}, "team_size": 4}); e["error"] != "banned" || e["reason"] != "Aimed by a program" || e["until"] == nil {
			t.Errorf("%s: %v", path, e)
		}
	}
	a := again(t, s.store, account{ID: id})
	if got := visit("GET", "/?name="+url.QueryEscape(a.FullName()), "THEKEY", "none", nil).Body.String(); !strings.Contains(got, "Make a rescue code") || !strings.Contains(got, "Aimed by a program") {
		t.Error("they are not found")
	}
	decide("ban", "")
	if got := visit("GET", "/", "THEKEY", "none", nil).Body.String(); !strings.Contains(got, "Banned for good") {
		t.Error("the page does not say for how long")
	}
	decide("pardon", "")
	s.ask("/v1/lobbies", 201, object{"key": otto, "version": 15, "map": "village", "team_size": 4})
	if got := visit("POST", "/rescue", "THEKEY", "same-origin", url.Values{"account": {fmt.Sprint(by)}}); !strings.Contains(got.Body.String(), "Rescue code for Ada #") {
		t.Errorf("no rescue code: %s", got.Body)
	}
	s.ask("/v1/me", 200, object{"key": ada})
}

func TestAdminKeyStays(t *testing.T) {
	folder := t.TempDir()
	first, path, err := adminKey(folder)
	if err != nil {
		t.Fatal(err)
	}
	second, _, _ := adminKey(folder)
	info, _ := os.Stat(path)
	if first != second || len(first) != 24 || info.Mode().Perm() != 0o600 {
		t.Errorf("%q, then %q, %v", first, second, info.Mode())
	}
}
