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
| `code.go`, `limit.go` | Codes, and how often one home may ask |

`go run . -help` lists the options.
