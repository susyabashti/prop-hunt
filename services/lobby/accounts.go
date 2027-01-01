package main

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"database/sql"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"fmt"
	"math/big"
	"strings"
	"time"
	"unicode"
	"unicode/utf8"
)

var (
	errNoAccount = errors.New("no_account") // The key opens no account, or not any more.
	errBadName   = errors.New("bad_name")
	errNotNow    = errors.New("not_now") // Such as opening a barrel when there is none.
	errBanned    = errors.New("banned")
)

// banned is for a player who may not come in until then.
type banned struct {
	until  time.Time
	reason string
}

func (b banned) Error() string { return errBanned.Error() }

// account is one player. It has no address, no email and nothing else that says who they are.
type account struct {
	ID        int64
	Name      string
	Number    int
	Progress  string
	NoVoice   time.Time
	Banned    time.Time
	BanReason string
	Made      time.Time
	Renamed   time.Time
}

func (a account) FullName() string { return fmt.Sprintf("%s #%04d", a.Name, a.Number) }

const (
	rescueLetters = 20
	renameEvery   = 24 * time.Hour
	mostMacs      = 5
)

// secretKey is what a Mac keeps to come back. Only its hash is stored here, so a stolen file of accounts lets nobody in.
func secretKey() string {
	var k [32]byte
	rand.Read(k[:])
	return hex.EncodeToString(k[:])
}

func hashed(secret string) []byte {
	h := sha256.Sum256([]byte(secret))
	return h[:]
}

// cleanName tidies a name that somebody typed. Empty if it cannot be one.
func cleanName(typed string) string {
	if !utf8.ValidString(typed) || len(typed) > 200 {
		return ""
	}
	name := strings.Join(strings.Fields(typed), " ")
	letters := 0
	for _, r := range name {
		// Marks that go on top of others are left out, because heaps of them cover the lines around a name.
		if !unicode.IsLetter(r) && !unicode.IsDigit(r) && !strings.ContainsRune(" -_.'", r) {
			return ""
		}
		if unicode.IsLetter(r) || unicode.IsDigit(r) {
			letters++
		}
	}
	if n := utf8.RuneCountInString(name); n < 2 || n > 14 || letters < 2 {
		return ""
	}
	return name
}

// name gives an account a name with a number that nobody else of that name has.
func (s *store) name(ctx context.Context, tx *sql.Tx, name string, use func(number int) error) error {
	for range 50 {
		n, err := rand.Int(rand.Reader, big.NewInt(9999))
		if err != nil {
			return err
		}
		number, taken := int(n.Int64())+1, false
		if err := tx.QueryRowContext(ctx, "SELECT EXISTS (SELECT 1 FROM accounts WHERE plain = ? AND number = ?)", strings.ToLower(name), number).Scan(&taken); err != nil {
			return err
		}
		if !taken {
			return use(number)
		}
	}
	return errBadName // Thousands of players have it.
}

// join makes an account and returns the key for the Mac that asked.
func (s *store) join(ctx context.Context, typed string) (key string, err error) {
	name := cleanName(typed)
	if name == "" {
		return "", errBadName
	}
	progress, err := s.rules.obey(ctx, s.now(), "new", "")
	if err != nil {
		return "", err
	}
	var random [8]byte
	rand.Read(random[:])
	id := int64(binary.LittleEndian.Uint64(random[:])>>1 | 1)
	now := s.now().Unix()
	key = secretKey()
	return key, s.within(ctx, func(tx *sql.Tx) error {
		return s.name(ctx, tx, name, func(number int) error {
			if _, err := tx.ExecContext(ctx, "INSERT INTO accounts (id, name, plain, number, made, seen, progress) VALUES (?, ?, ?, ?, ?, ?, ?)", id, name, strings.ToLower(name), number, now, now, progress); err != nil {
				return err
			}
			_, err := tx.ExecContext(ctx, "INSERT INTO ways_in (kind, what, account, made) VALUES ('mac', ?, ?, ?)", hashed(key), id, now)
			return err
		})
	})
}

const accountColumns = "a.id, a.name, a.number, a.progress, a.no_voice, a.banned, a.ban_reason, a.made, a.renamed"

func readAccount(row interface{ Scan(...any) error }) (account, error) {
	var a account
	var noVoice, bannedUntil, made, renamed int64
	err := row.Scan(&a.ID, &a.Name, &a.Number, &a.Progress, &noVoice, &bannedUntil, &a.BanReason, &made, &renamed)
	if errors.Is(err, sql.ErrNoRows) {
		err = errNoAccount
	}
	a.NoVoice, a.Banned, a.Made, a.Renamed = time.Unix(noVoice, 0), time.Unix(bannedUntil, 0), time.Unix(made, 0), time.Unix(renamed, 0)
	return a, err
}

func (s *store) byKey(ctx context.Context, key string) (account, error) {
	return readAccount(s.db.QueryRowContext(ctx, "SELECT "+accountColumns+" FROM ways_in w JOIN accounts a ON a.id = w.account WHERE w.kind = 'mac' AND w.what = ?", hashed(key)))
}

func (s *store) byID(ctx context.Context, id int64) (account, error) {
	return readAccount(s.db.QueryRowContext(ctx, "SELECT "+accountColumns+" FROM accounts a WHERE a.id = ?", id))
}

// seen notes when somebody last played, for the day when accounts that nobody uses are cleared away.
func (s *store) seen(ctx context.Context, id int64) error {
	now := s.now().Unix()
	_, err := s.db.ExecContext(ctx, "UPDATE accounts SET seen = ? WHERE id = ? AND seen < ?", now, id, now-3600)
	return err
}

// allowed says whether they may play on our servers.
func (s *store) allowed(a account) error {
	if s.now().Before(a.Banned) {
		return banned{a.Banned, a.BanReason}
	}
	return nil
}

func (s *store) rename(ctx context.Context, a account, typed string) error {
	name := cleanName(typed)
	if name == "" {
		return errBadName
	}
	if name == a.Name {
		return nil
	}
	if s.now().Sub(a.Renamed) < renameEvery {
		return errNotNow
	}
	return s.setName(ctx, a, name, s.now())
}

func (s *store) setName(ctx context.Context, a account, name string, when time.Time) error {
	return s.within(ctx, func(tx *sql.Tx) error {
		use := func(number int) error {
			_, err := tx.ExecContext(ctx, "UPDATE accounts SET name = ?, plain = ?, number = ?, renamed = ? WHERE id = ?", name, strings.ToLower(name), number, when.Unix(), a.ID)
			return err
		}
		if strings.EqualFold(name, a.Name) {
			return use(a.Number)
		}
		return s.name(ctx, tx, name, use)
	})
}

// forget deletes an account with all it holds. Nothing brings it back but a backup.
func (s *store) forget(ctx context.Context, id int64) error {
	desk := s.desk(id)
	desk.Lock()
	defer desk.Unlock()
	_, err := s.db.ExecContext(ctx, "DELETE FROM accounts WHERE id = ?", id)
	return err
}

// --- More than one Mac ---

func (s *store) macs(ctx context.Context, id int64) (count int, rescue bool, err error) {
	err = s.db.QueryRowContext(ctx, "SELECT count(*) FILTER (WHERE kind = 'mac'), count(*) FILTER (WHERE kind = 'rescue') > 0 FROM ways_in WHERE account = ?", id).Scan(&count, &rescue)
	return
}

// addMac gives one more Mac a key. With too many, the one that came first has to ask again.
func (s *store) addMac(ctx context.Context, id int64) (key string, err error) {
	key = secretKey()
	return key, s.within(ctx, func(tx *sql.Tx) error {
		if _, err := readAccount(tx.QueryRowContext(ctx, "SELECT "+accountColumns+" FROM accounts a WHERE a.id = ?", id)); err != nil {
			return err
		}
		if _, err := tx.ExecContext(ctx, `DELETE FROM ways_in WHERE kind = 'mac' AND account = ?1 AND what NOT IN
			(SELECT what FROM ways_in WHERE kind = 'mac' AND account = ?1 ORDER BY made DESC LIMIT ?2)`, id, mostMacs-1); err != nil {
			return err
		}
		_, err := tx.ExecContext(ctx, "INSERT INTO ways_in (kind, what, account, made) VALUES ('mac', ?, ?, ?)", hashed(key), id, s.now().Unix())
		return err
	})
}

// newRescue makes the code that brings an account back when its only Mac is gone. The one from before no longer works.
func (s *store) newRescue(ctx context.Context, id int64) (code string, err error) {
	code = newLetters(rescueLetters)
	return code, s.within(ctx, func(tx *sql.Tx) error {
		if _, err := tx.ExecContext(ctx, "DELETE FROM ways_in WHERE kind = 'rescue' AND account = ?", id); err != nil {
			return err
		}
		_, err := tx.ExecContext(ctx, "INSERT INTO ways_in (kind, what, account, made) VALUES ('rescue', ?, ?, ?)", hashed(code), id, s.now().Unix())
		return err
	})
}

func (s *store) byRescue(ctx context.Context, typed string) (int64, error) {
	code := readLetters(typed, rescueLetters)
	var id int64
	err := s.db.QueryRowContext(ctx, "SELECT account FROM ways_in WHERE kind = 'rescue' AND what = ?", hashed(code)).Scan(&id)
	if errors.Is(err, sql.ErrNoRows) {
		err = errNoAccount
	}
	return id, err
}

// signOutOthers leaves only the Mac with this key.
func (s *store) signOutOthers(ctx context.Context, id int64, key string) error {
	_, err := s.db.ExecContext(ctx, "DELETE FROM ways_in WHERE kind = 'mac' AND account = ? AND what <> ?", id, hashed(key))
	return err
}
