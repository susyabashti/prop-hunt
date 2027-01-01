package main

import (
	"bufio"
	"context"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net/netip"
	"os"
	"os/exec"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"
)

type wanted struct {
	Map      string
	TeamSize int
	Official bool // It pays.

	results string // The file that says what everyone did.
	told    func() // There is something new in it.
}

// match is one running match server.
type match interface {
	address() netip.AddrPort
	version() uint32 // Of the messages it understands. Games of another version cannot join.
	key() matchKey
	people() int // Connected right now.
	tell(word string)
	stop()
	done() <-chan struct{} // Closed once it has ended.
}

// Words for the match server. prop-server reads them line by line: see platforms/server/main.cpp.

// wordOnPlayer says who an account is and what they own. So nobody can show others a name, a level or a skin that is not theirs.
func wordOnPlayer(a account) string {
	return fmt.Sprintf("player %x %d %x %x", a.ID, a.NoVoice.Unix(), a.FullName(), a.Progress)
}
func wordOut(id int64, why string) string { return fmt.Sprintf("out %x %s", id, why) }

var errPortTaken = errors.New("port taken")

// starter starts match servers. Today they run on this machine. A later one can ask other machines.
type starter interface {
	start(ctx context.Context, w wanted, port uint16) (match, error)
}

// localStarter runs prop-server as a program beside this one.
type localStarter struct {
	program string
	content string
	public  netip.Addr // Where players find this machine.
	logf    func(format string, args ...any)
	hurry   bool // Rounds of a few seconds, for tests.
}

type localMatch struct {
	at     netip.AddrPort
	secret matchKey
	proto  uint32
	count  atomic.Int32
	cmd    *exec.Cmd
	ended  chan struct{}
	told   func()

	mu sync.Mutex
	in io.Writer
}

func (m *localMatch) address() netip.AddrPort { return m.at }
func (m *localMatch) version() uint32         { return m.proto }
func (m *localMatch) key() matchKey           { return m.secret }
func (m *localMatch) people() int             { return int(m.count.Load()) }
func (m *localMatch) done() <-chan struct{}   { return m.ended }

func (m *localMatch) tell(word string) {
	m.mu.Lock()
	defer m.mu.Unlock()
	fmt.Fprintln(m.in, word) // Fails only if the match is over.
}

func (m *localMatch) stop() {
	m.cmd.Process.Signal(syscall.SIGTERM)
	go func() {
		select {
		case <-m.ended:
		case <-time.After(5 * time.Second):
			m.cmd.Process.Kill()
		}
	}()
}

// Exit code of prop-server when somebody else has the port.
const exitPortTaken = 3

// start returns once players can connect, which takes a few seconds: the server works out the bots' paths first.
func (s *localStarter) start(ctx context.Context, w wanted, port uint16) (match, error) {
	m := &localMatch{at: netip.AddrPortFrom(s.public, port), secret: newMatchKey(), ended: make(chan struct{}), told: w.told}
	args := []string{"--watched", "--content", s.content, "--map", w.Map,
		"--team", strconv.Itoa(w.TeamSize), "--address", s.public.String(), "--port", strconv.Itoa(int(port)), "--results", w.results}
	if s.hurry {
		args = append(args, "--hurry")
	}
	m.cmd = exec.Command(s.program, args...)
	m.cmd.Stderr = os.Stderr
	m.cmd.SysProcAttr = &syscall.SysProcAttr{Setpgid: true} // So that Ctrl-C here does not end the matches at once.
	in, err := m.cmd.StdinPipe()
	if err != nil {
		return nil, err
	}
	out, err := m.cmd.StdoutPipe()
	if err != nil {
		return nil, err
	}
	if err := m.cmd.Start(); err != nil {
		return nil, err
	}
	// The key goes through the pipe, because everyone on the machine can read a program's arguments. The pipe then stays
	// open: when it closes, the match server knows that nobody watches it any more.
	m.in = in
	fmt.Fprintln(in, hex.EncodeToString(m.secret[:]))

	ready := make(chan struct{})
	var why error // Read only after ended is closed.
	go func() {
		defer close(m.ended)
		m.listen(out, ready)
		if err := m.cmd.Wait(); err != nil {
			var exit *exec.ExitError
			if errors.As(err, &exit) && exit.ExitCode() == exitPortTaken {
				why = errPortTaken
			} else {
				why = err
				s.logf("match server on port %d: %v", port, err)
			}
		}
	}()
	select {
	case <-ready:
		return m, nil
	case <-m.ended:
		if why == nil {
			why = errors.New("match server ended before it was ready")
		}
		return nil, why
	case <-ctx.Done():
		m.stop()
		return nil, ctx.Err()
	}
}

// listen reads what the match server says about itself: "ready 15", then "people 3" whenever that
// changes, and "results 1" when it has written down what everyone did in a round.
func (m *localMatch) listen(out io.Reader, ready chan struct{}) {
	open := true
	lines := bufio.NewScanner(out)
	for lines.Scan() {
		word, rest, _ := strings.Cut(lines.Text(), " ")
		n, err := strconv.ParseUint(rest, 10, 31)
		if err != nil {
			continue
		}
		switch word {
		case "ready":
			if open {
				m.proto = uint32(n)
				open = false
				close(ready)
			}
		case "people":
			m.count.Store(int32(n))
		case "results":
			if m.told != nil {
				m.told()
			}
		}
	}
}
