package main

import (
	"bytes"
	"context"
	"crypto/rand"
	"database/sql"
	"encoding/binary"
	"errors"
	"fmt"
	"os/exec"
	"strconv"
	"strings"
	"time"
)

// rules knows what a round pays and what comes out of a barrel. They are written down only once, in the game's own code.
type rules interface {
	// obey carries out an order for an account and returns what it holds from then on. See game/progress/ledger.h.
	obey(ctx context.Context, now time.Time, order, progress string) (string, error)
}

// gameRules asks prop-server.
type gameRules struct {
	program string
	content string
}

// obey also gives the order its day and its chance, so that no player ever chooses either.
func (g gameRules) obey(ctx context.Context, now time.Time, order, progress string) (string, error) {
	what, rest, _ := strings.Cut(order, " ")
	var chance [8]byte
	rand.Read(chance[:])
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()
	run := exec.CommandContext(ctx, g.program, "--rewards", "--content", g.content)
	run.Stdin = strings.NewReader(fmt.Sprintf("%s %d %d %s\n%s", what, now.Unix()/86400, binary.LittleEndian.Uint64(chance[:]), rest, progress))
	var out, why bytes.Buffer
	run.Stdout, run.Stderr = &out, &why
	err := run.Run()
	var exit *exec.ExitError
	if errors.As(err, &exit) && exit.ExitCode() == 1 {
		return "", fmt.Errorf("%w: %s", errNotNow, strings.TrimSpace(why.String()))
	}
	if err != nil {
		return "", fmt.Errorf("the rules for rewards do not run: %w: %s", err, why.String())
	}
	return out.String(), nil
}

// What a player may ask for, and how many words come with it.
var wishes = map[string]int{"open": 3, "keep": 1, "wear": 1, "swap": 1, "meet": 0, "stranger": 0, "again": 0, "posters": 0}

// do carries out a wish of the player, such as to open a barrel.
func (s *store) do(ctx context.Context, id int64, wish string) error {
	words := strings.Fields(wish)
	if len(words) == 0 {
		return errBadRequest
	}
	if count, known := wishes[words[0]]; !known || len(words) != count+1 || strings.Join(words, " ") != wish {
		return errBadRequest
	}
	desk := s.desk(id)
	desk.Lock()
	defer desk.Unlock()
	a, err := s.byID(ctx, id)
	if err != nil {
		return err
	}
	progress, err := s.rules.obey(ctx, s.now(), wish, a.Progress)
	if err != nil {
		return err
	}
	_, err = s.db.ExecContext(ctx, "UPDATE accounts SET progress = ? WHERE id = ?", progress, id)
	return err
}

// round is what one player did in one round of an official match, as the match server wrote it down.
type round struct {
	Account  int64
	Match    string
	Map      string
	TeamSize int
	Deeds    string // For the rules. All below is for the player's history.

	Round, People      int
	Won, Hid, Survived bool
	Hidden, Catches    int
	Disguise           string
	OurWins, TheirWins int
	Over, MatchWon     bool
}

// pay adds a round to an account, once, whoever asks and however often. An account that is gone is paid nothing.
func (s *store) pay(ctx context.Context, r round) error {
	desk := s.desk(r.Account)
	desk.Lock()
	defer desk.Unlock()
	var paid bool
	if err := s.db.QueryRowContext(ctx, "SELECT EXISTS (SELECT 1 FROM rounds WHERE account = ? AND match = ? AND round = ?)", r.Account, r.Match, r.Round).Scan(&paid); err != nil || paid {
		return err
	}
	a, err := s.byID(ctx, r.Account)
	if errors.Is(err, errNoAccount) {
		return nil
	}
	if err != nil {
		return err
	}
	progress, err := s.rules.obey(ctx, s.now(), "pay "+r.Match+" "+r.Deeds, a.Progress)
	if err != nil {
		return err
	}
	xp := paidFor(progress, r.Match) - paidFor(a.Progress, r.Match)
	now := s.now().Unix()
	return s.within(ctx, func(tx *sql.Tx) error {
		if _, err := tx.ExecContext(ctx, "INSERT INTO matches (id, map, team_size, began) VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING", r.Match, r.Map, r.TeamSize, now); err != nil {
			return err
		}
		if _, err := tx.ExecContext(ctx, "UPDATE accounts SET progress = ? WHERE id = ?", progress, r.Account); err != nil {
			return err
		}
		_, err := tx.ExecContext(ctx, `INSERT INTO rounds (account, match, round, ended, people, xp, won, hid, survived, hidden, disguise, catches, our_wins, their_wins, over, match_won)
			VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
			r.Account, r.Match, r.Round, now, r.People, xp, r.Won, r.Hid, r.Survived, r.Hidden, r.Disguise, r.Catches, r.OurWins, r.TheirWins, r.Over, r.MatchWon)
		return err
	})
}

// paidFor reads how many XP a match has paid so far. 0 when the account's last match was another one.
func paidFor(progress, match string) int {
	total, of := 0, ""
	for line := range strings.Lines(progress) {
		words := strings.Fields(line)
		if len(words) < 2 {
			continue
		}
		switch words[0] {
		case "match-so-far":
			total, _ = strconv.Atoi(words[1])
		case "match-of":
			of = words[1]
		}
	}
	if of != match {
		return 0
	}
	return total
}
