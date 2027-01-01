# Online lobbies

How friends in different homes get into the same match. The match itself works as [Networking](networking.md) says.

```mermaid
sequenceDiagram
    participant A as Ada's game
    participant L as Lobby service
    participant M as Match server
    participant G as Grace's game
    A->>L: Open a lobby on the village
    L->>M: Start, with a new key
    M-->>L: Ready
    L-->>A: Code K7QF2M, a link, Ada's pass
    A->>M: Connect with the pass (UDP)
    G->>L: Join K7QF2M
    L-->>G: Grace's pass
    G->>M: Connect with the pass (UDP)
```

| Part | What it does |
| :--- | :--- |
| [`services/lobby`](../../services/lobby/) | The lobby service, in Go. Starts and stops match servers, gives out codes, links and passes |
| [`platforms/server`](../../platforms/server/) | The match server. With `--watched` the service runs it, one program for each match |
| `platforms/common/network/lobby_service` | The game's side: asks for a pass, then connects with it. The same on every platform |
| `platforms/macos/online` | Sends the request over HTTPS. Each platform brings its own |

The lobby that players see, with its teams, bots and who is ready, is inside the match server. The service knows only
a code and the way in. When the player who opened a lobby leaves, it goes on for the others.

## Codes, links and passes

- **A code** is six letters and digits, such as `K7QF2M`. O counts as 0, and I and L as 1. There is no U. It is valid
  for as long as its lobby is open.
- **A link**, such as `https://play.example.com/j/K7QF2M`, opens a page with a button that starts the game with the
  code filled in. The player still presses Join, because any web page can open such a link.
- **A pass** lets one player connect to one match, within 30 seconds. It is a connect token of the
  [netcode library](../decisions/0002-network-library.md), sealed with a key that only the service and that match
  server know. So nobody can make a pass, and no player can listen in on another.

A dropped player's game asks for a new pass by itself and gets its place back, which the match server keeps for
60 seconds.

## The service answers

| Request | Answer |
| :--- | :--- |
| `POST /v1/lobbies` `{"key", "version": 20, "map": "village", "team_size": 4, "official": true}` | `201` `{"code", "link", "pass", "beside", "official"}` |
| `POST /v1/lobbies/K7QF2M/passes` `{"key", "version": 20}` | The same |
| `GET /j/K7QF2M` | The page for a friend |
| `GET /healthz` | `ok` |

`key` is the one of the player's [account](accounts.md), which has more requests of its own. With `"beside": true` the match runs on the same machine as the service. The game then connects to the address where it
found the service, with the port from the pass, and not to the address in the pass. So both ends can know the machine by
different addresses.

`version` is `kProtocol` in `game/net/protocol.h`. Errors are `{"error": "..."}`: `no_account` (401), `banned` and `unknown_copy` (403), `no_lobby` (404), `other_version`
(409), `slow_down` (429), `busy` (503), `bad_request` (400) and `failed` (500). The game has words of its own for each.

## Limits

They keep the cost where it is and stop anyone from trying out codes. They are in `usualLimits` and `newLobbies` in
`lobbies.go`.

| What | Limit |
| :--- | :--- |
| Matches on one machine | 5, or `-matches`. A match takes about a fifth of a processor core and 35 MB |
| Matches opened from one home | 3 at a time. Six openings at once, then one every 20 seconds |
| Wrong codes from one home | 20 at once, then one every 3 seconds. There are about a billion codes |
| A lobby nobody is in | Closes after 90 seconds |

A home is one IPv4 address or an IPv6 /64. Addresses are kept in memory for these limits and never written to the log.

## When something fails

| What | Then |
| :--- | :--- |
| The game cannot reach the service | "Play with friends" opens a lobby for the same network instead, and says so |
| The service stops or crashes | Matches go on until everyone has left. Nobody new can join them, and who drops out cannot come back |
| The service is told to stop (`SIGTERM`) | It opens no more lobbies and waits up to 45 minutes for the matches to end |
| A match server crashes | Its players are told, and the code stops working |

## Try it on one machine

```bash
cmake -S . -B build && cmake --build build --target prop-server lobby_players
```

```bash
cd services/lobby && go run . -prop-server ../../build/platforms/server/prop-server -content ../../content
```

Then start the game with `--lobby-service http://127.0.0.1:8080`. The accounts are in `services/lobby/data`, which git ignores. The tests run the real match server and four players
with the game's own code, who meet, play, lose their connection and come back:

```bash
cd services/lobby && PROP_BUILD=../../build go test ./...
```

On a server of its own, `-address` is its public IPv4 address, and `-domain` gets a certificate by itself. TCP port 443 and the
UDP ports from 40100 have to be open. A game gets the service's address when it is built, with
`-DPH_LOBBY_SERVICE=https://...`.

## In a private network

The service can run at home without being open to the internet. Everyone who plays then needs
[Tailscale](https://tailscale.com/kb/1084/sharing) and has the machine shared with them. No port has to be opened.

1. In Tailscale's settings, turn on MagicDNS and HTTPS certificates. The machine's name then stands in a public list.
2. Get the package: `services/lobby/install/package.sh` makes it on a Linux machine, and every run of the "Lobby service"
   check on GitHub keeps one under Artifacts.
3. On the machine, `tar -xzf fistful-server.tar.gz && sudo fistful-server/install.sh`. With `--check` it only says
   whether all is ready. The same two commands bring it up to date later, and the accounts stay.

It runs as a systemd service with a user of its own, who can write nowhere but in `/var/lib/fistful-server`, and never takes
more than four cores and 2 GB. Tailscale answers at `https://NAME.TAILNET.ts.net:8443` with a certificate that renews itself, and
passes the requests on (`tailscale serve`). Only with `-origin` does the service believe what that says about who asks.
`sudo /opt/fistful-server/install.sh --remove` takes everything away again, except the accounts.

A friend's Tailscale may give the machine another address when theirs has it in use already. That is why `beside` is there.

## Not there yet

- **It does not run anywhere yet.** Builds have no lobby service until there is a server, so friends play on the same
  network as before.
- **One machine.** The service starts match servers beside itself. More machines need another `starter` in `match.go`.
- **Friends lists.** Friends find each other with a code each time.
- **Another map for the same lobby.** A match server plays one map for as long as it runs.
- **Players who only have IPv6.** The match servers listen on IPv4. Most such networks translate, but not for an
  address inside a pass.
