# Levels and barrels

What a player gets for playing, and how it is kept. Everything a player can earn is for looks only. The badges and the
way it all looks were approved on 2026-12-30.

| Part | What it does |
| :--- | :--- |
| `game/sim/deeds` | Watches a match and counts what each player does in a round |
| `game/net` | The server tells every player their own deeds once the round is over, and nobody else's. So nobody learns from them where somebody hides |
| `game/progress` | Turns deeds into XP, levels and barrels, opens barrels, and writes and reads it all as text |
| `game/ui/owned` | What a player may put on: earned skins, the first Hunters, and those they met |
| `game/ui/rewards.cpp` | The screens: XP after a match, all levels, opening a barrel |

`game/progress` never asks for the time or makes up a number. The app hands it the day and something that is hard to
guess, so the tests can play through years, and a server can run the same code.

## XP

| For | XP |
| :--- | ---: |
| Playing a round, winning it | 50, and 25 more |
| Winning the match | 150 |
| A catch, a hit on a Prop that a teammate catches | 75, 40 |
| A clean catch, in which half of the last shots hit | 20 more |
| Every 30 seconds hidden, surviving the round | 15, 100 |
| Getting away after a hit, a decoy that is shot | 50, 25 |

- One round pays 600 at most, and winning the match comes on top.
- Matches with nobody but computer players pay half.
- The first 5,000 XP of a week count double. Above 25,000 they count a quarter. A week begins on Monday.
- The first match always reaches level 2, and with it the first barrel.

There are 40 levels. The first takes 1,000 XP and each one more than the last, up to 46,600: 700,200 in all, about 36
weeks for somebody who plays 13 matches a week. That comes from bot matches that were counted, not from real players, so
it has to be checked once there are some.

Level 2 and every fifth level pay a barrel. All weapons are free for everybody.

## Hunters

Everybody starts as the Marshal and has the first four: Marshal, Nonna, Tinker and Harbormaster. The levels 10, 15, 20 and
25 bring one more each, in a barrel of their own. **Nobody knows who it is before it is open**: the levels only show a hat and
a question mark. It is somebody the player has not met, and the chances are those of the barrels below. So a rare Hunter
tends to come late, and whoever has one early was lucky.

| Hunter | Rarity |
| :--- | :--- |
| Strongman | Common |
| Lookout | Fine |
| Detective | Rare |
| Gatecrasher | Legendary |

The rarity is in `content/characters/hunters.json`. A Hunter without one is there for everybody from the start. When a new
one comes, `kLastStranger` in `game/progress/progress.h` has to grow by five levels.

## Barrels

A barrel offers three skins and the player keeps one. One is for a weapon they carry, one is Fine or better, and none is
one that they already have in as good a condition.

| | Chance | Skins |
| :--- | ---: | :--- |
| Common | 55% | Harbor Copper, Ripple Steel, Quench Blue, Halftone Dusk, Shard, Plaza Tile |
| Fine | 30% | Sapphire, Ruby, Emerald, Sundown Fade, Clockmaker, Bonehead |
| Rare | 12% | Nautilus, Scarab, Sea Opal, Amethyst |
| Legendary | 3% | Kraken's Toll, Lantern Dragon, and every pair of gloves |

After 19 barrels without a Legendary skin the next one has one. The condition is rolled as well: Factory New 10%,
Minimal Wear 25%, Field-Tested 45%, Battle-Scarred 20%, and an exact wear within it. A new finish has to be put into one of
the rows, in `game/progress/progress.cpp`, or no barrel will ever hold it.

The three stay on offer until one is kept, even if the player leaves the game.

## Where it is kept

On the player's own computer, next to the settings, as lines of text. Lines that a version does not know are skipped, and
numbers are kept within limits. Somebody who wants to can change that file, which hurts nobody as long as it is only for
looks. So **nothing earned this way may ever be traded or sold**. Once there are accounts, the match server
reports the deeds of each match, and a service of ours pays them once and opens the barrels with this same code.

The level that others see comes from the player's own game too, and is only shown.

`--all-skins` starts the Mac app with every skin and Hunter, for trying them out. It leaves what was earned alone.
