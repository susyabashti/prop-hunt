-- Times are seconds since 1970, days are days since then, and lengths are in seconds.

CREATE TABLE accounts (
    id         INTEGER PRIMARY KEY,         -- Random, so it says nothing about anybody. Never 0.
    name       TEXT NOT NULL,
    plain      TEXT NOT NULL,               -- The name in small letters. Two of the same have different numbers.
    number     INTEGER NOT NULL,            -- 1 to 9999.
    made       INTEGER NOT NULL,
    seen       INTEGER NOT NULL,
    renamed    INTEGER NOT NULL DEFAULT 0,
    progress   TEXT NOT NULL,               -- What game/progress/ledger.h writes.
    no_voice   INTEGER NOT NULL DEFAULT 0,  -- Until then.
    banned     INTEGER NOT NULL DEFAULT 0,  -- Until then.
    ban_reason TEXT NOT NULL DEFAULT '',
    UNIQUE (plain, number)
) STRICT;

-- The ways into an account. Today that is a secret key on each of the player's Macs, and the rescue code. Signing in with
-- Apple or Steam will be two more kinds of them, for the same account.
CREATE TABLE ways_in (
    kind    TEXT NOT NULL,                  -- 'mac' or 'rescue'.
    what    BLOB NOT NULL,                  -- The SHA-256 of the key or the code. They are random and long, so nobody can guess them.
    account INTEGER NOT NULL REFERENCES accounts ON DELETE CASCADE,
    made    INTEGER NOT NULL,
    PRIMARY KEY (kind, what)
) STRICT, WITHOUT ROWID;
CREATE INDEX ways_in_by_account ON ways_in (account);

-- Official matches that have paid somebody.
CREATE TABLE matches (
    id        TEXT PRIMARY KEY,
    map       TEXT NOT NULL,
    team_size INTEGER NOT NULL,
    began     INTEGER NOT NULL
) STRICT;

-- What each player did in each round, and what it paid. A round is in here once, so it cannot be paid twice.
CREATE TABLE rounds (
    account   INTEGER NOT NULL REFERENCES accounts ON DELETE CASCADE,
    match     TEXT NOT NULL REFERENCES matches,
    round     INTEGER NOT NULL,
    ended     INTEGER NOT NULL,
    people    INTEGER NOT NULL,
    xp        INTEGER NOT NULL,
    won       INTEGER NOT NULL,
    hid       INTEGER NOT NULL,
    survived  INTEGER NOT NULL,
    hidden    INTEGER NOT NULL,
    disguise  TEXT NOT NULL,                -- What the player was for most of that time.
    catches   INTEGER NOT NULL,
    our_wins  INTEGER NOT NULL,             -- After this round.
    their_wins INTEGER NOT NULL,
    over      INTEGER NOT NULL,             -- It was the last one of the match.
    match_won INTEGER NOT NULL,
    PRIMARY KEY (account, match, round)
) STRICT, WITHOUT ROWID;
CREATE INDEX rounds_by_time ON rounds (account, ended);
CREATE INDEX rounds_by_match ON rounds (match);

CREATE TABLE avoids (
    account INTEGER NOT NULL REFERENCES accounts ON DELETE CASCADE,
    other   INTEGER NOT NULL REFERENCES accounts ON DELETE CASCADE,
    since   INTEGER NOT NULL,
    PRIMARY KEY (account, other)
) STRICT, WITHOUT ROWID;
CREATE INDEX avoids_by_other ON avoids (other);

-- What players say about each other. The facts come from the match server, never from whoever reports.
CREATE TABLE reports (
    id       INTEGER PRIMARY KEY,
    about    INTEGER NOT NULL REFERENCES accounts ON DELETE CASCADE,
    sender   INTEGER REFERENCES accounts ON DELETE SET NULL,
    reason   TEXT NOT NULL,                 -- 'cheating', 'insults', 'name' or 'spoiling'.
    lobby    TEXT NOT NULL,
    match    TEXT NOT NULL,
    map      TEXT NOT NULL,
    at       INTEGER NOT NULL,
    facts    TEXT NOT NULL,                 -- Such as "round=3 catches=5 shots=40 hits=31".
    name     TEXT NOT NULL,                 -- What they were called then.
    verdict  TEXT NOT NULL DEFAULT '',      -- Empty while it waits.
    decided  INTEGER NOT NULL DEFAULT 0,
    UNIQUE (about, sender, reason, match)
) STRICT;
CREATE INDEX reports_waiting ON reports (about) WHERE verdict = '';
