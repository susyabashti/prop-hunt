# Networking

How 4v4 to 6v6 matches work over a network. The code is in [`game/net`](../../game/net/), and in
[`platforms/common/network`](../../platforms/common/network/) for what has to call the operating system.

## Shape

One server runs each match and decides everything that matters: movement, hits, health, form
changes, whistles and the clock. Players send only their inputs. The server is the shared game code
built without graphics, so rules cannot drift apart between server and app.

| File | What it does |
| :--- | :--- |
| `net/server` | Runs a match for the people connected to it, with bots in the empty places |
| `net/client` | Runs ahead of the server for your own player, and blends everyone else |
| `net/knowledge` | Decides what each player may know. Everything sent to a player goes through it |
| `net/view`, `net/protocol` | What the messages look like |
| `net/replay` | Records how each Prop was caught, on the server, and puts a replay together again at the player |
| `net/outfit` | How a player looks to everyone: which Hunter, gloves and weapon finishes. The rules never see it. Everyone is also told which weapons they bring, so that the finishes are painted in time |
| `net/steady` | Resends what must arrive, over a connection that loses things |
| `net/local_link` | A server and its players in one program, for practice and for tests |
| `platforms/server` | `prop-server`, a match server without a screen |

- **Online matches** run on dedicated servers. The server program is plain C++ with no Mac
  dependency, so it can run on low-cost Linux machines.
- **Private and local matches** can run the same server inside the host's app.
- **Later platforms** join the same servers. Every platform sends and receives the same messages.

## Keeping it responsive

| Concern | Approach |
| :--- | :--- |
| Your own movement | Applied at once on your machine, then corrected if the server disagrees. Corrections are blended, not snapped |
| Other players | Shown about 50 ms in the past, blended between two server updates, so they move smoothly |
| Shooting | The shot is drawn at once. The server rewinds everyone to what the shooter saw, up to 200 ms, and decides the hit |
| Recoil | Part of the rules: it lifts where the weapon points, the same on both sides. A player who has pulled it back keeps the view where it is, and tells the server so with one bit of the input |
| Hit marks | Shown only when the server confirms, so a decoy never flashes a false "living Prop" tick |
| Lost packets | Inputs are repeated in the next few packets. Updates carry only what changed since the last one received |

| Setting | Target | Measured with 12 players |
| :--- | ---: | ---: |
| Server simulation, updates and inputs | 60 per second | 60 per second |
| Download per player | under 30 KB/s | 6 KB/s of messages, about 10 with network overhead |
| Upload per player | under 10 KB/s | 2 KB/s of messages, about 6 with network overhead. 5 KB/s more while talking |
| Server work for each step | under 16 ms | 1.2 ms on average, 16 ms once at the start of a hunt |
| Comfortable round-trip delay | up to 80 ms | 3 visible corrections a minute, 1% lost |
| Still playable | up to 150 ms | 4 visible corrections a minute, 3% lost |

## Hidden Props must stay hidden

In most shooters, a cheat that reads the game's memory shows enemies through walls. Here it would
end the game at once, because it could show which barrel is a person. So the server does not tell
Hunters.

1. **A Prop, a decoy and a loose barrel look the same on the wire.** Hunters receive "object 41,
   barrel, here", with the same fields for all three. No flag, name, health or team is attached.
2. **An object is only sent once the Hunter could possibly see it**, whichever of the three it is. If
   only Props were held back, a late arrival would give them away.
3. **Object numbers carry no hint.** They are made up for each Hunter. Something that moved while out
   of sight comes back under a new number, and the old one stays where it was last seen until the
   Hunter looks there again. A Prop that changes its disguise keeps its number for those who could see it, with the
   colour of its smoke, and is another object for everybody else.
4. **Loose objects are placed at random every round**, so comparing the world with the map file shows
   nothing.
5. **Sounds arrive as a sound at a place**, not linked to an object or a player. The place is blurred by
   about as much as human hearing is, and always the same way for the same spot, so listening to many
   whistles does not average it out.
6. **Timing gives nothing away.** A locked Prop is updated exactly as often as a barrel: never.
7. **Killing a decoy and hitting a Prop are told apart only after the server resolves the shot.**

A Prop that moves in view can still be seen moving. That is the game.

### Replays

A replay is not a film. The server keeps the last seconds of what each Hunter saw and did, and the player's own
machine draws that again: 5 seconds before the catch and 1.2 after it, about 20 KB.

| Who gets it | When |
| :--- | :--- |
| The Prop that was caught | At once. They are out of the round already |
| Everyone, for the last catch of a round | Only when the round is over |

It holds only what that Hunter was told at the time, so it names no Prop but the one that was caught. No Hunter is
sent any of it while the round goes on. It travels in small pieces between the usual updates.

## Match flow

The server owns one clock for the round. Phases, the whistle countdown and Final Frenzy are sent as
the server time at which they happen, so every player's countdown and music agree. All whistles in
a cadence are scheduled a moment ahead and play together.

A player who drops keeps their place for 60 seconds. Their Prop stays where it was.

## Transport

[netcode](https://github.com/mas-bandwidth/netcode) carries the traffic, encrypted, over UDP. The
[decision](../decisions/0002-network-library.md) says why. There are two ways in:

- **On our servers**, a [lobby service](online-lobbies.md) turns a six-letter code into a pass for each player.
- **On the same network**, a host hands out an invite code of 24 letters that holds the address and a secret.

Without a code nobody can connect or listen in.

| Traffic | Delivery |
| :--- | :--- |
| Inputs, world updates | Newest wins, lost ones are not resent |
| Sounds, shots, hits, scores, what stage it is | Always arrives, in order |
| Voices | Lost ones are not resent. About 3 KB/s for each teammate who talks |

The server passes a voice on only to the speaker's own team, in the lobby as well, and stores nothing. It takes at
most as many messages from a player as speech needs. [Sound](audio.md#talking-to-your-team) has the rest.

## How it is tested

`ctest --test-dir build` runs all of these:

- A server and 12 scripted players, on a good connection, at 80 ms with 1% loss and at 150 ms with 3%
  loss. It checks the traffic, the corrections and that everyone is drawn where they really were.
- A reader of everything Hunters are sent. It fails if anything singles out a living Prop, and also if a
  Prop in plain view is ever missing.
- A reader of every replay. It fails if a Hunter gets a piece before the round is over, or if one names another Prop.
- Messages that are damaged, made up or lost, dropped players who come back, and bots making room.

## Open questions

- In which regions the online servers are.
- Accounts and friends: Game Center covers Apple platforms only, so cross-platform play needs its
  own account system.
