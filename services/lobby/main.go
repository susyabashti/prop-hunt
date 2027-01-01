// The lobby service brings friends into the same match. It opens lobbies, gives out their codes, and hands each player a
// pass for the match server. The match itself never goes through here. See docs/architecture/online-lobbies.md.
package main

import (
	"context"
	"flag"
	"log"
	"net/http"
	"net/netip"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"

	"golang.org/x/crypto/acme/autocert"
)

func main() {
	log.SetFlags(log.LstdFlags | log.LUTC)
	l := usualLimits
	program := flag.String("prop-server", "build/platforms/server/prop-server", "the match server")
	content := flag.String("content", "content", "the folder with the maps")
	public := flag.String("address", "127.0.0.1", "this machine's IPv4 address, for matches")
	domain := flag.String("domain", "", "answer at this name over HTTPS, with a certificate from Let's Encrypt. Needs port 443")
	certificates := flag.String("certificates", "certificates", "the folder that keeps the certificate")
	listen := flag.String("listen", "127.0.0.1:8080", "without -domain, answer here over plain HTTP. Only for testing")
	origin := flag.String("origin", "", "another program on this machine answers at this address, such as https://name.example.ts.net, and passes requests on to -listen")
	port := flag.Uint("port", uint(l.PortFrom), "the first UDP port for matches")
	flag.IntVar(&l.Matches, "matches", l.Matches, "the most matches at once. About three for each processor core")
	data := flag.String("data", "data", "the folder with the accounts. Keep it private, and copy it to move to another machine")
	backups := flag.String("backups", "", "the folder for a copy of the accounts each day. Without it, a folder inside -data")
	inside := flag.String("admin", "127.0.0.1:8081", "answer here with the page for reports and bans. Never open it to the internet")
	strangers := flag.Bool("strangers", false, "quick match brings people together who do not know each other")
	known := flag.String("copies", "", "a file with the ids of the copies of the game that may play, one in each line. Without it, every copy may")
	patience := flag.Duration("patience", 45*time.Minute, "when told to stop, how long to wait for matches to end")
	flag.Parse()

	address, err := netip.ParseAddr(*public)
	if err != nil || !address.Is4() {
		log.Fatalf("-address must be an IPv4 address, not %q", *public)
	}
	if *origin != "" && *domain != "" {
		log.Fatal("-origin and -domain exclude each other")
	}
	if *port == 0 || *port+uint(l.Matches)+20 > 65535 {
		log.Fatalf("-port %d is out of range", *port)
	}
	l.PortFrom = uint16(*port)
	version, err := versionOf(*program)
	if err != nil {
		log.Fatalf("%s does not run: %v", *program, err)
	}
	maps, err := mapsIn(*content)
	if err != nil {
		log.Fatal(err)
	}
	accounts, err := openStore(*data, gameRules{*program, *content}, log.Printf)
	if err != nil {
		log.Fatal(err)
	}
	defer accounts.close()
	if *backups == "" {
		*backups = filepath.Join(*data, "backups")
	}
	go accounts.backUpEveryDay(context.Background(), *backups)
	paid := &results{folder: filepath.Join(*data, "results"), store: accounts, logf: log.Printf}
	ls := newLobbies(l, &localStarter{program: *program, content: *content, public: address, logf: log.Printf}, accounts, paid, version, maps, log.Printf)
	ls.strangers = *strangers
	if err := paid.catchUp(); err != nil {
		log.Fatal(err)
	}
	key, where, err := adminKey(*data)
	if err != nil {
		log.Fatal(err)
	}

	server := &http.Server{
		Addr:              *listen,
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       10 * time.Second,
		WriteTimeout:      l.Start + 10*time.Second,
		IdleTimeout:       time.Minute,
		MaxHeaderBytes:    16 << 10,
	}
	w := newWeb(ls, "http://"+*listen, false)
	if *origin != "" {
		w.origin, w.behind = strings.TrimRight(*origin, "/"), true
	}
	w.copies = &copies{file: *known, logf: log.Printf}
	if *known != "" {
		if _, err := readCopies(*known); err != nil {
			log.Fatal(err)
		}
	}
	serve := server.ListenAndServe
	if *domain != "" {
		m := &autocert.Manager{Prompt: autocert.AcceptTOS, HostPolicy: autocert.HostWhitelist(*domain), Cache: autocert.DirCache(*certificates)}
		server.Addr, server.TLSConfig, w.origin = ":443", m.TLSConfig(), "https://"+*domain
		serve = func() error { return server.ListenAndServeTLS("", "") }
	}
	server.Handler = w.routes()
	go func() {
		if err := serve(); err != http.ErrServerClosed {
			log.Fatal(err)
		}
	}()
	private := &http.Server{Addr: *inside, Handler: (&admin{w, key}).routes(), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second, WriteTimeout: 10 * time.Second, IdleTimeout: time.Minute}
	go func() {
		if err := private.ListenAndServe(); err != http.ErrServerClosed {
			log.Fatal(err)
		}
	}()
	log.Printf("the page for reports is at http://%s, and its key in %s", *inside, where)
	log.Printf("answering at %s for version %d, up to %d matches", w.origin, version, l.Matches)

	stop := make(chan os.Signal, 2)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	<-stop
	log.Printf("stopping once the matches are over, or in %s. Ask again to stop now", *patience)
	ctx, cancel := context.WithTimeout(context.Background(), *patience)
	go func() { <-stop; cancel() }()
	ls.finish(ctx) // Players whose connection drops can still come back meanwhile.
	server.Close()
}

func versionOf(program string) (uint32, error) {
	out, err := exec.Command(program, "--version").Output()
	if err != nil {
		return 0, err
	}
	n, err := strconv.ParseUint(strings.TrimSpace(string(out)), 10, 31)
	return uint32(n), err
}

// mapsIn lists the maps by the names of their folders.
func mapsIn(content string) (map[string]bool, error) {
	folders, err := os.ReadDir(filepath.Join(content, "maps"))
	maps := map[string]bool{}
	for _, f := range folders {
		if f.IsDir() {
			maps[f.Name()] = true
		}
	}
	return maps, err
}
