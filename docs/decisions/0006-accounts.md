# 0006: Accounts are ours, without a sign-in, in an SQLite file

**Status:** decided, January 2027, for testing with friends.

## What we decided

A player chooses a name and has an account. A secret key on their Mac opens it. Our lobby service keeps all accounts in
one SQLite file next to itself. [Accounts](../architecture/accounts.md) has the details.

## Why no sign-in yet

| | Only a name | Sign in with Apple | Steam |
| :--- | :--- | :--- | :--- |
| Works for a test among friends today | Yes | Needs Apple's paid membership | Needs the game to be on Steam |
| The player has to | Type a name | Press a button | Own the game there |
| Keeps a banned player out | No | Mostly | Mostly |
| Comes back after losing the Mac | With a code they wrote down | Yes | Yes |

We do not know yet where the game will be sold. So an account is ours, with a number of its own, and each way to open it is a
row in a table. Apple and Steam can be added to accounts that exist.

## Why SQLite

| | SQLite | PostgreSQL | A hosted database |
| :--- | :--- | :--- | :--- |
| To install and look after | Nothing | A second program | An account and a bill |
| To move to another machine | Copy a file | Export and import | Nothing |
| A round is paid exactly once | Yes, in a transaction | Yes | Depends |
| More than one machine for accounts | No | Yes | Yes |

One machine handles far more players than we will have for a long time: each asks once a minute and after a round. We use
`modernc.org/sqlite`, which is SQLite translated to Go, so the service stays one file without a C compiler.

## What would change our minds

Accounts that more than one machine has to write to. The store is behind the functions in `store.go` and `accounts.go`, and the
schema uses nothing that PostgreSQL lacks.
