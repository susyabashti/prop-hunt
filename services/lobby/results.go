package main

import (
	"bufio"
	"context"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"
)

// Each match server writes what its players did into a file of its own, in a folder that outlives both programs. So nothing
// is lost when this service stops in the middle of a match. The first line is ours:
//
//	lobby 9C2K7QF2M4XB village 4
//
// Then the match server adds lines, and never changes one: see platforms/server/main.cpp.

type results struct {
	folder string
	store  *store
	paid   func(account int64) // Hears about everybody who was just paid.
	logf   func(format string, args ...any)
}

func (r *results) begin(id string, w wanted) (path string, err error) {
	if err := os.MkdirAll(r.folder, 0o700); err != nil {
		return "", err
	}
	path = filepath.Join(r.folder, id+".txt")
	return path, os.WriteFile(path, fmt.Appendf(nil, "lobby %s %s %d\n", id, w.Map, w.TeamSize), 0o600)
}

// settle pays for what is in the file from there on, and returns how far it got.
func (r *results) settle(ctx context.Context, path string, from int64) (int64, error) {
	f, err := os.Open(path)
	if err != nil {
		return from, err
	}
	defer f.Close()
	lines := bufio.NewReader(f)
	first, err := lines.ReadString('\n')
	if err != nil {
		return from, err
	}
	var id, where string
	var teamSize int
	if _, err := fmt.Sscanf(first, "lobby %s %s %d\n", &id, &where, &teamSize); err != nil {
		return from, fmt.Errorf("%s does not begin like one of ours: %w", path, err)
	}
	from = max(from, int64(len(first)))
	if _, err := f.Seek(from, io.SeekStart); err != nil {
		return from, err
	}
	lines.Reset(f)
	for {
		line, err := lines.ReadString('\n')
		if err != nil { // Also half a line, which will be whole the next time.
			if errors.Is(err, io.EOF) {
				err = nil
			}
			return from, err
		}
		if one, err := readRound(line); err != nil {
			r.logf("%s: %v", filepath.Base(path), err)
		} else {
			one.Match, one.Map, one.TeamSize = id+"-"+one.Match, where, teamSize
			if err := r.store.pay(ctx, one); errors.Is(err, errNotNow) {
				r.logf("%s: %v", filepath.Base(path), err) // It will not be better the next time.
			} else if err != nil {
				return from, err
			} else {
				r.paid(one.Account)
			}
		}
		from += int64(len(line))
	}
}

// readRound reads a line such as "round 1f3a... 1 19 0a1b... round=3 people=6 won=1".
func readRound(line string) (round, error) {
	words := strings.Fields(line)
	if len(words) < 5 || words[0] != "round" {
		return round{}, fmt.Errorf("unknown line %q", line)
	}
	account, err := strconv.ParseInt(words[1], 16, 64)
	if err != nil {
		return round{}, err
	}
	r := round{Account: account, Match: words[2], Deeds: words[3] + " " + words[4]}
	numbers := map[string]int{}
	for _, w := range words[5:] {
		name, value, _ := strings.Cut(w, "=")
		if name == "disguise" {
			r.Disguise = value
			continue
		}
		if numbers[name], err = strconv.Atoi(value); err != nil {
			return round{}, err
		}
	}
	r.Round, r.People, r.Hidden, r.Catches = numbers["round"], numbers["people"], numbers["hidden"], numbers["catches"]
	r.OurWins, r.TheirWins = numbers["our_wins"], numbers["their_wins"]
	r.Won, r.Hid, r.Survived, r.Over, r.MatchWon = numbers["won"] == 1, numbers["hid"] == 1, numbers["survived"] == 1, numbers["over"] == 1, numbers["match_won"] == 1
	if r.Round < 1 {
		return round{}, fmt.Errorf("no round in %q", line)
	}
	return r, nil
}

// follow pays for a match while it goes on: whenever news says so, and once more when it is over. Then the file goes away.
func (r *results) follow(path string, news <-chan struct{}, over <-chan struct{}) {
	var at int64
	try := func() (err error) {
		if at, err = r.settle(context.Background(), path, at); err != nil {
			r.logf("a match could not be paid yet: %v", err)
		}
		return err
	}
	again := time.NewTicker(time.Minute)
	defer again.Stop()
	for going := true; going; {
		select {
		case <-news:
		case <-again.C:
		case <-over:
			going = false
		}
		try()
	}
	for try() != nil {
		<-again.C
	}
	os.Remove(path)
}

// catchUp pays for matches from before this service was started again. Some of them may still go on.
func (r *results) catchUp() error {
	left, err := filepath.Glob(filepath.Join(r.folder, "*.txt"))
	for _, path := range left {
		r.logf("there is a match from before: %s", filepath.Base(path))
		over := make(chan struct{})
		go r.follow(path, nil, over)
		go func() {
			waitForWriter(path)
			close(over)
		}()
	}
	return err
}

// waitForWriter returns once no match server writes to the file any more. Each holds a lock for as long as it runs.
func waitForWriter(path string) {
	f, err := os.Open(path)
	if err != nil {
		return
	}
	defer f.Close()
	for {
		err := syscall.Flock(int(f.Fd()), syscall.LOCK_SH)
		if err != syscall.EINTR {
			return
		}
	}
}
