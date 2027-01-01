package main

import (
	"crypto/subtle"
	_ "embed"
	"html/template"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

// admin is the page for whoever runs the servers: reports, bans, and help for somebody who lost their account. It answers
// at an address of its own, which should never be open to the internet, and asks for a key.
type admin struct {
	web *web
	key string
}

// adminKey reads the key for the page, or makes one the first time.
func adminKey(folder string) (key, path string, err error) {
	path = filepath.Join(folder, "admin-key")
	kept, err := os.ReadFile(path)
	if err == nil && len(strings.TrimSpace(string(kept))) >= 20 {
		return strings.TrimSpace(string(kept)), path, nil
	}
	if err != nil && !os.IsNotExist(err) {
		return "", path, err
	}
	key = newLetters(24)
	return key, path, os.WriteFile(path, []byte(key+"\n"), 0o600)
}

func (p *admin) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /{$}", p.show)
	mux.HandleFunc("POST /decide", p.decide)
	mux.HandleFunc("POST /rescue", p.rescue)
	inside := http.NewCrossOriginProtection().Handler(mux) // Another site must not press these buttons.
	return http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) {
		rw.Header().Set("Cache-Control", "no-store")
		rw.Header().Set("X-Content-Type-Options", "nosniff")
		rw.Header().Set("Referrer-Policy", "no-referrer")
		rw.Header().Set("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
		who := p.web.caller(r)
		if !p.web.knocking.has(who) {
			http.Error(rw, "Too many tries. Wait a minute.", http.StatusTooManyRequests)
			return
		}
		_, key, given := r.BasicAuth()
		if subtle.ConstantTimeCompare([]byte(key), []byte(p.key)) != 1 {
			if given {
				p.web.knocking.take(who)
			}
			rw.Header().Set("WWW-Authenticate", `Basic realm="A Fistful of Props", charset="UTF-8"`)
			http.Error(rw, "This page needs the key from the file admin-key.", http.StatusUnauthorized)
			return
		}
		r.Body = http.MaxBytesReader(rw, r.Body, 4096)
		inside.ServeHTTP(rw, r)
	})
}

//go:embed admin.html
var adminPage string

var adminTemplate = template.Must(template.New("admin").Funcs(template.FuncMap{
	"day": func(t time.Time) string {
		if !t.Before(forGood) {
			return "for good"
		}
		return t.UTC().Format("2 January 2006, 15:04 UTC")
	},
	"ahead": func(t time.Time) bool { return time.Now().Before(t) },
	"facts": func(facts string) []string {
		var all []string
		for _, f := range strings.Fields(facts) {
			name, value, _ := strings.Cut(f, "=")
			all = append(all, name+" "+value)
		}
		return all
	},
}).Parse(adminPage))

func (p *admin) show(rw http.ResponseWriter, r *http.Request) { p.page(rw, r, "", "") }

func (p *admin) page(rw http.ResponseWriter, r *http.Request, note, code string) {
	var page struct {
		Online, Playing, Matches int
		Suspects                 []suspect
		Punished                 []account
		Asked                    string
		Found                    *account
		Note, Code               string
	}
	s := p.web.store
	page.Online, page.Playing, page.Note, page.Code = p.web.online.count(), p.web.lobbies.playing(), note, code
	page.Matches = p.web.lobbies.count()
	var err error
	if page.Suspects, err = s.suspects(r.Context()); err == nil {
		page.Punished, err = s.punished(r.Context())
	}
	if err != nil {
		p.web.lobbies.logf("the page for reports: %v", err)
		http.Error(rw, "Something went wrong. The log says what.", http.StatusInternalServerError)
		return
	}
	if page.Asked = strings.TrimSpace(r.FormValue("name")); page.Asked != "" {
		if a, err := s.byFullName(r.Context(), page.Asked); err == nil {
			page.Found = &a
		}
	}
	rw.Header().Set("Content-Type", "text/html; charset=utf-8")
	if err := adminTemplate.Execute(rw, page); err != nil {
		p.web.lobbies.logf("the page for reports: %v", err)
	}
}

func (p *admin) decide(rw http.ResponseWriter, r *http.Request) {
	id, err := strconv.ParseInt(r.FormValue("account"), 10, 64)
	verdict := r.FormValue("verdict")
	if err == nil {
		err = p.web.store.decide(r.Context(), id, verdict, strings.TrimSpace(r.FormValue("reason")))
	}
	if err != nil {
		http.Error(rw, "That did not work: "+err.Error(), http.StatusBadRequest)
		return
	}
	p.web.lobbies.logf("decided on an account: %s", verdict)
	if verdict == "ban" || verdict == "ban-week" {
		p.web.lobbies.throwOut(id, "banned")
	} else {
		p.web.lobbies.refresh(id)
	}
	http.Redirect(rw, r, "/", http.StatusSeeOther)
}

func (p *admin) rescue(rw http.ResponseWriter, r *http.Request) {
	id, err := strconv.ParseInt(r.FormValue("account"), 10, 64)
	var a account
	var code string
	if err == nil {
		a, err = p.web.store.byID(r.Context(), id)
	}
	if err == nil {
		code, err = p.web.store.newRescue(r.Context(), id)
	}
	if err != nil {
		http.Error(rw, "That did not work: "+err.Error(), http.StatusBadRequest)
		return
	}
	p.page(rw, r, "Rescue code for "+a.FullName()+". It is shown only now. An older one no longer works.", code)
}
