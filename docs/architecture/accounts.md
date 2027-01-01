# Accounts and official matches

What a player has on our servers, and which matches pay. Friends find each other as
[Online lobbies](online-lobbies.md) says, and what can be earned is in [Levels and barrels](levels-and-barrels.md).

| | Official | Just for fun |
| :--- | :--- | :--- |
| Runs | On our servers only | On our servers, or on a player's own computer |
| Brings XP, levels and barrels | Yes. Alone against computer players, half | Never |
| Counts in the match history | Yes | No |
| Needs an account | Yes | On our servers, yes |

**Only our servers say what somebody owns.** The match server writes down what each player did, the lobby service pays
for it once, and it rolls what is in a barrel. The game shows what it is told. A player who changes the numbers on
their own computer sees them change back, and nobody else ever saw them.

| Part | What it does |
| :--- | :--- |
| `services/lobby` | Keeps the accounts in an [SQLite](../decisions/0006-accounts.md) file, `data/accounts.db`. `schema.sql` says what is in it |
| `game/progress/ledger` | The rules for XP and barrels, written once. The service runs them with `prop-server --rewards` |
| `platforms/common/network/account` | The game's side. Asks the service for one thing after the other |
| `game/ui/account_page` | The screens |
| `platforms/macos/online/kept_account` | Keeps the key on this Mac, in a file that only its user can read |

A game that was built without `-DPH_LOBBY_SERVICE` knows no servers. Then nothing here exists for it, and what is
earned stays on the computer as before.

## No sign-in

A player types a name, and that is all. The service makes a number for it, such as Ada #4821, and a secret key for this
Mac. There is no email and no password, so there is none to lose.

| To | The player |
| :--- | :--- |
| Play on a second Mac | Gets ten letters there are ten minutes for, and types them on the other one. Five Macs at most |
| Come back after losing their only Mac | Types the rescue code. The game offers it once, at level 5, and it is in the account page |
| Lock out a Mac they no longer have | Presses "Only this Mac" |
| Leave | Deletes the account, with everything in it |

**Apple and Steam can come later without a new start.** A key is one way into an account, in the table `ways_in`, and so
is the rescue code. Signing in with Apple or Steam becomes two more kinds of way in to the same account.

The service keeps the SHA-256 of each key and code and never the thing itself, so a copy of the file opens no account.

## What the service answers

All are `POST` with JSON and the player's `"key"`, and answer like `/v1/me` unless something else is said here.

| Request | Does |
| :--- | :--- |
| `/v1/accounts` `{"name"}` or `{"code"}` | A new account, or one more Mac for an old one. Answers with its `key`, once |
| `/v1/me` | The name, level and items, who is avoided, bans, and how many are online. The game asks once a minute |
| `/v1/me/do` `{"do": "keep 1"}` | Opens a barrel, keeps what was in it, and so on: `wishes` in `progress.go` |
| `/v1/me/name` `{"name"}` | Another name, once a day |
| `/v1/me/mac`, `/v1/me/rescue` | A code for another Mac, or the rescue code: `{"code"}` |
| `/v1/me/other-macs` | Locks out all the other Macs |
| `/v1/me/matches` | The last matches, and numbers over all of them |
| `/v1/me/meet-again` `{"name"}` | No longer avoids somebody |
| `/v1/me/delete` | Deletes the account |
| `/v1/quick` `{"version", "maps", "team_size"}` | A lobby with others who look for a match |
| `/v1/lobbies/CODE/everyone` `{"everyone"}` | Lets quick match fill up a lobby of friends, or no longer |

## How a round gets paid

```mermaid
sequenceDiagram
    participant M as Match server
    participant F as A file for this match
    participant L as Lobby service
    participant G as The player's game
    M->>F: What each player did in the round
    M-->>L: There is something to read
    L->>L: Pays each round once, in one step with writing it down
    G->>L: What do I have now?
    L-->>G: 12 levels, 2 barrels, 340 XP for this match
```

The file outlives both programs. When the service was stopped in between, it reads what is left at the next start. Each
round is in the table `rounds` under account, match and number, so it cannot be paid twice.

## Only the game as we made it

Nobody plays with a copy of the game in which files were changed.

1. `tools/players_copy.py` signs each copy for players. The signature covers every file in it, and the copy's id comes
   from that signature.
2. The game compares all of its files with the signature each time it starts, and says that it can't be played if one
   was changed, added or taken away. macOS itself only looks the first time. This takes a second or two and happens
   beside everything else. Copies for players also ignore all options of the command line, because some of them swap files.
3. The game says its id with every request. A service that was started with `-copies FILE` turns away every copy whose
   id is not in that file, because a copy that was changed and then signed again has another one. One id is in each line, and
   the file is read again when it changes.

A build for working on the game is left alone, and has an id that changes all the time. So a service for testing runs
without `-copies`.

**This does not stop somebody who rewrites the program itself**, so that it tells our servers the id of a real copy. No game
can rule that out. It is why nothing that matters is decided on the player's computer: what somebody owns, what they hit, and
[where the Props are](networking.md).

## Strangers

Everything here is ready, but quick match only brings strangers together when the service was started with `-strangers`.
Until then it opens a lobby of one's own, filled up with computer players.

| The player can | And then |
| :--- | :--- |
| Mute somebody | Their voice is gone for this match |
| Avoid somebody | Quick match never puts the two together again |
| Report somebody, for cheating, insults, a bad name or spoiling the match | It is on the page for reports, with what the match server knows about them |

**The page for reports** is at the address in `-admin`, which only the machine itself can reach. It asks for the key in
`data/admin-key`. There somebody can lose their voice or be banned for a week, be banned for good, or have their name
taken away. A report
never does anything by itself. Who is banned can still play for fun on their own computer.

## When something fails

| What | Then |
| :--- | :--- |
| Our servers do not answer | The game shows what it knew last. Official matches and barrels wait. Matches for fun work |
| The service stops in the middle of a match | It pays when it runs again |
| The file with the accounts is lost | `data/backups` has one copy for each of the last days. Keep another on a second machine |

## Not there yet

- **A new start at the release.** Everybody who tests keeps their name and starts again at level 1, with a badge of their
  own. That needs the badge, and one step that empties `progress` and `rounds`.
- **Rules of one's own in matches for fun**, such as longer rounds.
- **Signing in with Apple or Steam.** It should come before strangers play together: a name alone is free, so somebody
  who was banned can take a new one.
