package main

import (
	"context"
	"database/sql"
)

const matchesShown = 50

// played is one official match, as its player sees it later.
type played struct {
	Map       string   `json:"map"`
	Ended     int64    `json:"ended"`
	Seconds   int64    `json:"seconds"` // From the end of its first round to that of its last one.
	Over      bool     `json:"over"`    // Rather than left before the end.
	Won       bool     `json:"won"`
	OurWins   int      `json:"our_wins"`
	TheirWins int      `json:"their_wins"`
	Catches   int      `json:"catches"`
	Hidden    int      `json:"hidden"`
	XP        int      `json:"xp"`
	With      []string `json:"with"` // Others with an account who were paid for it too.
	id        string
}

// numbers are of all time.
type numbers struct {
	Matches       int    `json:"matches"` // Played to the end.
	Won           int    `json:"won"`
	Rounds        int    `json:"rounds"`
	Hidings       int    `json:"hidings"`
	Survived      int    `json:"survived"`
	Catches       int    `json:"catches"`
	Hidden        int    `json:"hidden"`
	LongestHidden int    `json:"longest_hidden"`
	Map           string `json:"map"`      // The one they played the most.
	Disguise      string `json:"disguise"` // What they hid as for the longest time.
}

type history struct {
	Numbers numbers  `json:"numbers"`
	Matches []played `json:"matches"`
}

func (s *store) history(ctx context.Context, id int64) (history, error) {
	h := history{Matches: []played{}}
	n := &h.Numbers
	err := s.within(ctx, func(tx *sql.Tx) error {
		if err := tx.QueryRowContext(ctx, `SELECT ifnull(sum(over), 0), ifnull(sum(match_won), 0), count(*), ifnull(sum(hid), 0), ifnull(sum(survived), 0),
				ifnull(sum(catches), 0), ifnull(sum(hidden), 0), ifnull(max(hidden), 0) FROM rounds WHERE account = ?`, id).
			Scan(&n.Matches, &n.Won, &n.Rounds, &n.Hidings, &n.Survived, &n.Catches, &n.Hidden, &n.LongestHidden); err != nil {
			return err
		}
		first := func(to *string, query string) error {
			if err := tx.QueryRowContext(ctx, query, id).Scan(to); err != nil && err != sql.ErrNoRows {
				return err
			}
			return nil
		}
		if err := first(&n.Map, "SELECT m.map FROM rounds r JOIN matches m ON m.id = r.match WHERE r.account = ? GROUP BY m.map ORDER BY count(*) DESC, m.map LIMIT 1"); err != nil {
			return err
		}
		if err := first(&n.Disguise, "SELECT disguise FROM rounds WHERE account = ? AND disguise <> '' GROUP BY disguise ORDER BY sum(hidden) DESC, disguise LIMIT 1"); err != nil {
			return err
		}
		// SQLite takes the bare columns from the same row as max(round), which is the newest one.
		rows, err := tx.QueryContext(ctx, `SELECT r.match, m.map, max(r.round), r.our_wins, r.their_wins, r.over, r.match_won, max(r.ended) AS last, max(r.ended) - min(r.ended), sum(r.catches), sum(r.hidden), sum(r.xp)
			FROM rounds r JOIN matches m ON m.id = r.match WHERE r.account = ? GROUP BY r.match ORDER BY last DESC, r.match LIMIT ?`, id, matchesShown)
		if err != nil {
			return err
		}
		defer rows.Close()
		for rows.Next() {
			p := played{With: []string{}}
			var round int
			if err := rows.Scan(&p.id, &p.Map, &round, &p.OurWins, &p.TheirWins, &p.Over, &p.Won, &p.Ended, &p.Seconds, &p.Catches, &p.Hidden, &p.XP); err != nil {
				return err
			}
			h.Matches = append(h.Matches, p)
		}
		return rows.Err()
	})
	if err != nil {
		return h, err
	}
	for i := range h.Matches {
		if err := s.playedWith(ctx, id, &h.Matches[i]); err != nil {
			return h, err
		}
	}
	return h, nil
}

func (s *store) playedWith(ctx context.Context, id int64, p *played) error {
	rows, err := s.db.QueryContext(ctx, "SELECT DISTINCT a.id, a.name, a.number FROM rounds r JOIN accounts a ON a.id = r.account WHERE r.match = ? AND a.id <> ? ORDER BY a.plain, a.number", p.id, id)
	if err != nil {
		return err
	}
	defer rows.Close()
	for rows.Next() {
		var a account
		if err := rows.Scan(&a.ID, &a.Name, &a.Number); err != nil {
			return err
		}
		p.With = append(p.With, a.fullName())
	}
	return rows.Err()
}
