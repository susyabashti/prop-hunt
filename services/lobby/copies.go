package main

import (
	"bufio"
	"errors"
	"os"
	"strings"
	"sync"
	"time"
)

var errUnknownCopy = errors.New("unknown_copy") // Out of date, or somebody changed its files.

// copies knows the copies of the game that we gave to players. Each has an id that comes from all of its files, so a
// copy in which anything was changed and that was signed again has another one. tools/players_copy.py says what it is.
type copies struct {
	file string // One id in each line. What comes after it says what it is. Empty to let every copy in.
	logf func(string, ...any)

	mutex sync.Mutex
	read  time.Time // When the file that was read last had been written.
	known map[string]bool
}

// allow reads the file again whenever it was changed, so a new version of the game needs no restart.
func (c *copies) allow(id string) error {
	if c == nil || c.file == "" {
		return nil
	}
	c.mutex.Lock()
	defer c.mutex.Unlock()
	if info, err := os.Stat(c.file); err != nil {
		c.logf("the list of copies: %v", err) // What was known still counts.
	} else if c.known == nil || !info.ModTime().Equal(c.read) {
		if known, err := readCopies(c.file); err != nil {
			c.logf("the list of copies: %v", err)
		} else {
			c.known, c.read = known, info.ModTime()
		}
	}
	if !c.known[strings.ToLower(id)] {
		return errUnknownCopy
	}
	return nil
}

func readCopies(file string) (map[string]bool, error) {
	f, err := os.Open(file)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	known := map[string]bool{}
	lines := bufio.NewScanner(f)
	for lines.Scan() {
		if words := strings.Fields(lines.Text()); len(words) > 0 && !strings.HasPrefix(words[0], "#") {
			known[strings.ToLower(words[0])] = true
		}
	}
	return known, lines.Err()
}
