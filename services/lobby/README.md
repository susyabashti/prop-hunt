# Lobby service

Brings friends in different homes into the same match: opens a lobby, gives out its code and link, and hands every player
a pass for the match server. [Online lobbies](../../docs/architecture/online-lobbies.md) says how it works and how to
try it.

| File | Holds |
| :--- | :--- |
| `web.go`, `invitation.html` | What the game asks for, and the page behind a link |
| `lobbies.go` | Which lobbies are open, and their limits |
| `match.go` | Starts and watches match servers |
| `pass.go` | Makes passes. Must match netcode 1.5.1 and `platforms/common/network/socket_link.cpp` |
| `store.go`, `schema.sql`, `accounts.go` | The [accounts](../../docs/architecture/accounts.md), in a file |
| `web_accounts.go`, `progress.go` | What a player asks about their account, and what they earn and open |
| `results.go`, `history.go` | Reads what match servers write down, pays for it, and adds it up |
| `quick.go` | Quick match, and who is online |
| `reports.go`, `admin.go`, `admin.html` | Reports, and the private page for bans |
| `copies.go` | Turns away copies of the game that were changed |
| `install/` | Packs the server and installs it on a Linux machine with one command |
| `code.go`, `limit.go` | Codes, and how often one home may ask |

`go run . -help` lists the options.
