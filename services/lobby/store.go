package main

import (
	"context"
	"database/sql"
	_ "embed"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"sync"
	"time"

	_ "modernc.org/sqlite"
)

//go:embed schema.sql
var schema string

// store keeps the accounts in one file. Moving to another machine means copying that file.
type store struct {
	db    *sql.DB
	rules rules
	now   func() time.Time
	logf  func(format string, args ...any)
	desks [64]sync.Mutex // One order at a time for each account. Accounts share these.
}

func openStore(folder string, r rules, logf func(string, ...any)) (*store, error) {
	if err := os.MkdirAll(folder, 0o700); err != nil {
		return nil, err
	}
	// What was paid stays paid, even if the power fails right after.
	db, err := sql.Open("sqlite", "file:"+filepath.Join(folder, "accounts.db")+"?_pragma=journal_mode(WAL)&_pragma=synchronous(FULL)&_pragma=foreign_keys(ON)&_pragma=busy_timeout(5000)&_txlock=immediate")
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(1) // Everything here is quick, and so nothing ever waits for a lock inside SQLite.
	var version int
	if err = db.QueryRow("PRAGMA user_version").Scan(&version); err == nil && version == 0 {
		_, err = db.Exec("BEGIN;" + schema + "PRAGMA user_version = 1; COMMIT;")
	} else if err == nil && version != 1 {
		err = fmt.Errorf("the accounts are of version %d, which this program does not know", version)
	}
	if err != nil {
		db.Close()
		return nil, err
	}
	return &store{db: db, rules: r, now: time.Now, logf: logf}, nil
}

func (s *store) close() { s.db.Close() }

// desk is where the orders for an account wait for each other.
func (s *store) desk(account int64) *sync.Mutex {
	return &s.desks[uint64(account)%uint64(len(s.desks))]
}

// within runs steps of which either all count or none.
func (s *store) within(ctx context.Context, steps func(tx *sql.Tx) error) error {
	tx, err := s.db.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer tx.Rollback()
	if err := steps(tx); err != nil {
		return err
	}
	return tx.Commit()
}

const backupsKept = 14

// backUp writes today's copy of everything into a folder, unless it is there, and throws the oldest ones away.
func (s *store) backUp(ctx context.Context, folder string) error {
	if err := os.MkdirAll(folder, 0o700); err != nil {
		return err
	}
	path := filepath.Join(folder, "accounts-"+s.now().UTC().Format(time.DateOnly)+".db")
	if _, err := os.Stat(path); err == nil {
		return nil
	}
	half := path + ".half"
	os.Remove(half)
	if _, err := s.db.ExecContext(ctx, "VACUUM INTO ?", half); err != nil {
		return err
	}
	if err := os.Rename(half, path); err != nil {
		return err
	}
	all, err := filepath.Glob(filepath.Join(folder, "accounts-????-??-??.db"))
	if err != nil {
		return err
	}
	slices.Sort(all)
	for _, old := range all[:max(0, len(all)-backupsKept)] {
		if err := os.Remove(old); err != nil {
			return err
		}
	}
	return nil
}

func (s *store) backUpEveryDay(ctx context.Context, folder string) {
	for {
		if err := s.backUp(ctx, folder); err != nil && ctx.Err() == nil {
			s.logf("no backup of the accounts: %v", err)
		}
		select {
		case <-ctx.Done():
			return
		case <-time.After(time.Hour):
		}
	}
}
