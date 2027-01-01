package main

import (
	"context"
	"database/sql"
	"strconv"
	"strings"
	"time"
)

// said is what one player told the match server about another.
type said struct {
	By, About  int64
	What       string
	Lobby      string
	Match      string
	Map, Facts string
}

var reasons = map[string]string{"cheating": "Cheating", "insults": "Insults", "name": "A bad name", "spoiling": "Spoiling the match"}

// hear keeps a report, or keeps two players apart from then on. Saying it again changes nothing.
func (s *store) hear(ctx context.Context, r said) error {
	if r.What == "avoid" {
		_, err := s.db.ExecContext(ctx, "INSERT INTO avoids (account, other, since) SELECT a.id, b.id, ? FROM accounts a, accounts b WHERE a.id = ? AND b.id = ? ON CONFLICT DO NOTHING", s.now().Unix(), r.By, r.About)
		return err
	}
	if reasons[r.What] == "" {
		return errBadRequest
	}
	_, err := s.db.ExecContext(ctx, `INSERT INTO reports (about, sender, reason, lobby, match, map, at, facts, name)
		SELECT b.id, a.id, ?, ?, ?, ?, ?, ?, b.name FROM accounts a, accounts b WHERE a.id = ? AND b.id = ? ON CONFLICT DO NOTHING`,
		r.What, r.Lobby, r.Match, r.Map, s.now().Unix(), r.Facts, r.By, r.About)
	return err
}

// --- Keeping apart ---

// apart lists everybody whom this account avoids, and everybody who avoids it.
func (s *store) apart(ctx context.Context, id int64) (map[int64]bool, error) {
	rows, err := s.db.QueryContext(ctx, "SELECT other FROM avoids WHERE account = ?1 UNION SELECT account FROM avoids WHERE other = ?1", id)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	all := map[int64]bool{}
	for rows.Next() {
		var other int64
		if err := rows.Scan(&other); err != nil {
			return nil, err
		}
		all[other] = true
	}
	return all, rows.Err()
}

// avoided lists only those whom the account avoids, by the names they have now.
func (s *store) avoided(ctx context.Context, id int64) ([]string, error) {
	rows, err := s.db.QueryContext(ctx, "SELECT b.name, b.number FROM avoids v JOIN accounts b ON b.id = v.other WHERE v.account = ? ORDER BY b.plain, b.number", id)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	all := []string{}
	for rows.Next() {
		var b account
		if err := rows.Scan(&b.Name, &b.Number); err != nil {
			return nil, err
		}
		all = append(all, b.FullName())
	}
	return all, rows.Err()
}

func (s *store) meetAgain(ctx context.Context, id int64, fullName string) error {
	_, err := s.db.ExecContext(ctx, "DELETE FROM avoids WHERE account = ? AND other IN (SELECT id FROM accounts WHERE name || ' #' || printf('%04d', number) = ?)", id, fullName)
	return err
}

// --- Deciding ---

type report struct {
	Reason, Map, Facts, Name string
	At                       time.Time
	Match                    string
}

// suspect is somebody about whom there are reports that nobody has decided on.
type suspect struct {
	account
	Reports []report
	People  int // How many different ones sent them.
	Matches int
	Before  int // Reports that were decided on, other than with "nothing wrong".
}

func (s *store) suspects(ctx context.Context) ([]suspect, error) {
	rows, err := s.db.QueryContext(ctx, `SELECT `+accountColumns+`, count(DISTINCT r.sender), count(DISTINCT r.match),
			(SELECT count(*) FROM reports o WHERE o.about = a.id AND o.verdict NOT IN ('', 'nothing'))
		FROM reports r JOIN accounts a ON a.id = r.about WHERE r.verdict = '' GROUP BY a.id ORDER BY count(DISTINCT r.sender) DESC, count(*) DESC, a.id LIMIT 100`)
	if err != nil {
		return nil, err
	}
	var all []suspect
	for rows.Next() {
		var x suspect
		var people, matches, before int
		x.account, err = readAccount(withMore{rows, []any{&people, &matches, &before}})
		if err != nil {
			rows.Close()
			return nil, err
		}
		x.People, x.Matches, x.Before = people, matches, before
		all = append(all, x)
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}
	for i := range all {
		if all[i].Reports, err = s.reportsAbout(ctx, all[i].ID); err != nil {
			return nil, err
		}
	}
	return all, nil
}

// withMore reads a few columns behind those of an account.
type withMore struct {
	rows *sql.Rows
	more []any
}

func (w withMore) Scan(to ...any) error { return w.rows.Scan(append(to, w.more...)...) }

func (s *store) reportsAbout(ctx context.Context, id int64) ([]report, error) {
	rows, err := s.db.QueryContext(ctx, "SELECT reason, map, facts, name, at, match FROM reports WHERE about = ? AND verdict = '' ORDER BY at DESC LIMIT 50", id)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var all []report
	for rows.Next() {
		var r report
		var at int64
		if err := rows.Scan(&r.Reason, &r.Map, &r.Facts, &r.Name, &at, &r.Match); err != nil {
			return nil, err
		}
		r.Reason, r.At = reasons[r.Reason], time.Unix(at, 0)
		all = append(all, r)
	}
	return all, rows.Err()
}

const aWeek = 7 * 24 * time.Hour

var forGood = time.Date(9999, 1, 1, 0, 0, 0, 0, time.UTC)

// decide settles all reports about an account that wait. Only a person calls this, never a rule.
func (s *store) decide(ctx context.Context, id int64, verdict, reason string) error {
	change, until := "", s.now().Add(aWeek)
	switch verdict {
	case "nothing":
	case "no-voice":
		change = "UPDATE accounts SET no_voice = ? WHERE id = ?"
	case "ban-week":
		change = "UPDATE accounts SET banned = ?, ban_reason = ? WHERE id = ?"
	case "ban":
		change, until = "UPDATE accounts SET banned = ?, ban_reason = ? WHERE id = ?", forGood
	case "pardon": // Takes back whatever was decided before.
		change, until = "UPDATE accounts SET no_voice = 0, banned = ?, ban_reason = ? WHERE id = ?", time.Unix(0, 0)
		reason = ""
	case "rename":
		a, err := s.byID(ctx, id)
		if err != nil {
			return err
		}
		if err := s.setName(ctx, a, "Player", time.Unix(0, 0)); err != nil { // They may choose another one at once.
			return err
		}
	default:
		return errBadRequest
	}
	return s.within(ctx, func(tx *sql.Tx) error {
		if change != "" {
			args := []any{until.Unix(), reason, id}
			if verdict == "no-voice" {
				args = []any{until.Unix(), id}
			}
			if _, err := tx.ExecContext(ctx, change, args...); err != nil {
				return err
			}
		}
		if verdict == "pardon" {
			return nil
		}
		_, err := tx.ExecContext(ctx, "UPDATE reports SET verdict = ?, decided = ? WHERE about = ? AND verdict = ''", verdict, s.now().Unix(), id)
		return err
	})
}

// byFullName finds somebody as they are shown: "Ada #4821".
func (s *store) byFullName(ctx context.Context, full string) (account, error) {
	name, digits, _ := strings.Cut(full, "#")
	number, err := strconv.Atoi(strings.TrimSpace(digits))
	if err != nil {
		return account{}, errNoAccount
	}
	name = cleanName(name)
	return readAccount(s.db.QueryRowContext(ctx, "SELECT "+accountColumns+" FROM accounts a WHERE a.plain = ? AND a.number = ?", strings.ToLower(name), number))
}

// punished lists everybody who is banned or may not speak right now.
func (s *store) punished(ctx context.Context) ([]account, error) {
	rows, err := s.db.QueryContext(ctx, "SELECT "+accountColumns+" FROM accounts a WHERE a.banned > ?1 OR a.no_voice > ?1 ORDER BY a.plain, a.number LIMIT 500", s.now().Unix())
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var all []account
	for rows.Next() {
		a, err := readAccount(rows)
		if err != nil {
			return nil, err
		}
		all = append(all, a)
	}
	return all, rows.Err()
}
