# Networking

Design for 4v4 to 6v6 matches. Nothing here is built yet. Numbers are targets to test against.

## Shape

One server runs each match and decides everything that matters: movement, hits, health, form
changes, whistles and the clock. Players send only their inputs. The server is the shared game code
built without graphics, so rules cannot drift apart between server and app.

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
| Hit marks | Shown only when the server confirms, so a decoy never flashes a false "living Prop" tick |
| Lost packets | Inputs are repeated in the next few packets. Updates carry only what changed since the last one received |

| Setting | Target |
| :--- | ---: |
| Server simulation | 60 steps per second |
| Updates to each player | 60 per second |
| Inputs from each player | 60 per second |
| Download per player | under 30 KB/s |
| Upload per player | under 10 KB/s |
| Comfortable round-trip delay | up to 80 ms |
| Still playable | up to 150 ms |

## Hidden Props must stay hidden

In most shooters, a cheat that reads the game's memory shows enemies through walls. Here it would
end the game at once, because it could show which barrel is a person. So the server does not tell
Hunters.

1. **A Prop, a decoy and a loose barrel look the same on the wire.** Hunters receive "object 41,
   barrel, here", with the same fields for all three. No flag, name, health or team is attached.
2. **Object numbers carry no hint.** They are shuffled every round and reassigned when a Prop
   changes form.
3. **Whistles arrive as a sound at a place**, not linked to an object.
4. **Objects Hunters could not possibly see are not sent** where the map makes that certain.
   Players do hear through walls, so sounds are sent separately.
5. **Timing gives nothing away.** Loose objects and decoys are updated on the same schedule as a
   locked Prop, so an object that updates more often does not stand out.
6. **Killing a decoy and hitting a Prop are told apart only after the server resolves the shot.**

A Prop that moves in view can still be seen moving. That is the game.

## Match flow

The server owns one clock for the round. Phases, the whistle countdown and Final Frenzy are sent as
the server time at which they happen, so every player's countdown and music agree. All whistles in
a cadence are scheduled a moment ahead and play together.

A player who drops keeps their place for 60 seconds. Their Prop stays where it was.

## Transport

[GameNetworkingSockets](https://github.com/ValveSoftware/GameNetworkingSockets) carries the traffic:
encrypted UDP with both reliable and unreliable messages.

| Traffic | Delivery |
| :--- | :--- |
| Inputs, world updates | Unreliable, newest wins |
| Form changes, decoys, damage, round events | Reliable and in order |

## How we will test it

- A headless server plus 12 scripted players on one Mac, run for full matches.
- The same with added delay, jitter and loss: 80 ms with 1% loss, and 150 ms with 3% loss.
- A check that reads everything a Hunter's machine receives and fails if any field separates a
  living Prop from a decoy or loose object.

## Open questions

- Who hosts the online servers, and in which regions.
- Accounts and friends: Game Center covers Apple platforms only, so cross-platform play needs its
  own account system.
