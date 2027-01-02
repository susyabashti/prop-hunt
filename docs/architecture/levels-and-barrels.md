# Levels and barrels

What a player gets for playing, and how it is kept. Everything a player can earn is for looks only. The badges and the
way it all looks were approved on 2026-12-30, the barrels and their rarities on 2027-01-01.

| Part | What it does |
| :--- | :--- |
| `game/sim/deeds` | Watches a match and counts what each player does in a round |
| `game/sim/honours.h` | The badges that go with a name, as the others get to see them |
| `game/net` | The server tells every player their own deeds once the round is over, and nobody else's. So nobody learns from them where somebody hides |
| `game/progress` | Turns deeds into XP, levels and barrels, and writes and reads it all as text |
| `game/progress/skins`, `game/progress/barrels` | Read the two lists in `content/rewards`: everything that can be won, and the barrels it is in |
| `game/progress/opening.cpp` | The rules for opening a barrel. It names no skin and no barrel |
| `game/progress/honours` | The twelve badges, the levels of the weapons and the badge of the year: names, numbers and what they bring |
| `game/progress/posters` | The wanted posters: what they ask for, when they come and what they count |
| `game/ui/owned` | What a player may put on: earned skins, the first Hunters, and those they met |
| `game/ui/belongings` | All of it as one list for the inventory, sorted, filtered and searched |
| `game/ui/inventory.cpp` | The inventory |
| `game/ui/rarity` | The colours that names have by rarity. A new rarity needs its two colours there |
| `game/ui/rewards.cpp` | The screens: XP after a match, all levels |
| `game/ui/barrels.cpp` | Picking a barrel, opening it, and what was kept |
| `game/ui/level_up.cpp` | The moment a level is reached: the new badge after a match, and the sign for a weapon during one |
| `game/ui/posters.cpp` | The posters on their wall |
| `game/ui/badges.cpp` | The rest of them: the wall of badges, the name card, the levels of the weapons, the badge of the year |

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
- A wanted poster pays 400. It is never doubled, halved or cut.
- The first match always reaches level 2, and with it the first barrel.

There are 40 levels. The first takes 1,000 XP and each one more than the last, up to 46,600: 700,200 in all, about 36
weeks for somebody who plays 13 matches a week. That comes from bot matches that were counted, not from real players, so
it has to be checked once there are some.

Level 2 and every fifth level pay a barrel. All weapons are free for everybody.

## Hunters

Everybody starts as the Marshal and has the first four: Marshal, Nonna, Tinker and Harbormaster. The others are in the
barrels, like skins, and have a rarity like skins. Somebody the player has already can come again, and brings nothing new.

Who they are is in `content/characters/hunters.json`. What can be won, how rare and where, is a line under `hunters` in
`content/rewards/skins.json`, with the same id. **Without that line a Hunter is there for everybody from the start.**

The day on which somebody came is saved with them, for the inventory. Those who came before 2027 have none and are listed last.

## Wanted posters

Small things to do. They are there to give a match a purpose of its own, not to make anybody play on a day they don't want to:
**none of them runs out, and nothing is lost by staying away.** So there are no clocks and no days in a row.

| | Comes | Waits | Pays |
| :--- | :--- | :--- | :--- |
| Small | One each day, up to three after a few days away | Until it is done | 400 XP |
| Big | One each week, on Monday | Until it is done | A quarter of a barrel |

Which one comes follows from the day alone, so everybody starts with the same one on the same day. Once a day a small one can be
swapped for another. What is done gets a stamp and hangs there until the next one comes.

Computer players take one to three matches for a small one and four to six for a big one. Two small ones depend on what somebody
carries, a pistol or a melee weapon, and computer players hardly use those. The numbers have to be looked at again with
real players.

Like everything else that pays, they are counted from what the server tells once a round is over, so a poster never gives away who
is still hiding. A match with nobody but computer players counts as well. A new poster is a line in `kPosters` in
`game/progress/posters.cpp` and a portrait in `art/posters`.

## Barrels

| | Name | What is in it | Hunters in it |
| :--- | :--- | :--- | :--- |
| `deep` | Dead Calm | Harbor, sea and ice | Lookout, Rare; Blackbeard, Legendary |
| `market` | Bad Apple | Fruit, ice cream and the fair | Strongman, Uncommon |
| `night` | Moonshine | Brass, steel and fire | Detective, Epic; American Sniper, Legendary |
| `gold` | Fool’s Gold | Hills, deserts and what is buried there | Gatecrasher, Legendary; Old Crow, Epic; No Name, Legendary |
| `level` | Bounty | One skin for each of the three weapons carried, out of all the others | |

**The player picks the barrel**, and can look at everything that is in it. Three things are on offer, and
they keep one. What may be picked depends on what the barrel was for:

| Came from | Can be |
| :--- | :--- |
| Level 2 and every fifth level | Any of them |
| Four big posters | One of the four series |
| Hiding, at levels 10 and 20 | Bounty |

How it goes, in `game/progress/opening.cpp`:

1. For each thing on offer the rarity is rolled first: 55, 27, 12, 5 and 1%. The level of the player never changes that.
2. If there is nothing of that rarity, it is the next lower one, and without a lower one the next higher.
3. Within the rarity each thing is as likely as the others.

**It is pure chance.** What the player has makes no difference, and neither do the barrels before: the same skin can come any
number of times, a Hunter too, and no barrel has to have a Legendary. Only the three on offer are never the same, or there would
be nothing to choose. A Hunter who comes again brings nothing new.

Players are not told the chances. What comes out of these rules for a barrel is never quite the same: `Progress::chances` works
it out, and the tests hold the rules against it. A screen that shows chances one day should take them from there.

The condition is rolled as well: Factory New 10%, Minimal Wear 25%, Field-Tested 45%, Battle-Scarred 20%, and an exact wear
within it. It decides how worn the thing is painted, and no screen says it. The three stay on offer until one is kept,
even if the player leaves the game.

### What can be in them

**Each skin is for one weapon**, so a skin is the pair of a weapon and a look: two weapons may have a look of the same name, and
each is a skin of its own. All of them stand in one list, [`content/rewards/skins.json`](../../content/rewards/skins.json), with
name, rarity, barrel and text. It is built into the game, and everything asks it: barrels, the Loadout, what was saved, the
pictures and the Items page. `game/progress/skins` reads it.

| | Common, 55% | Uncommon, 27% | Rare, 12% | Epic, 5% | Legendary, 1% |
| :--- | :--- | :--- | :--- | :--- | :--- |
| MP5 | Plaza Tile, Halftone Dusk | | Ruby | Nautilus | |
| M4A1-S | Shard | Clockmaker, Sundown Fade, Alley Tag | | Sea Opal | Amethyst |
| AK-47 | | Emerald | Night Watch | Scarab | Kraken’s Toll |
| Radian Model 1 | High Country | Thunderhead | Glacier | | |
| Remington 870 | Lumberjack | Forager | | Maestro | Lantern Dragon |
| Desert Eagle | Harbor Copper | Sapphire | Bonehead | | |
| Glock-18 | Lemon Grove | Gelato | | Pomegranate | |
| Karambit | Quench Blue | Ripple Steel | Forge Glow | | |
| Mallet | High Striker, Marquetry | | Abalone | | |
| Gloves | | | | Quench Blue, Shard | Kraken’s Reach, Sapphire, Scarab, Maestro |

**A skin with an empty `barrel` can no longer be won, and whoever has it keeps it.**

### A new skin

1. Its look: `FINISHES` in `art/weapons/page/data.js`, then `python export.py` for `looks.json`.
2. Its line in `content/rewards/skins.json`, and its weapon and id at the end of `game/tests/released_skins.txt`.
3. `python game_pictures.py look-<weapon>--<look>` in `art/weapons`. Each barrel has a sheet of pictures of its own, so the others
   stay as they are.
4. The Items page: `python art/items/assemble.py <build folder> --stills`. The owner approves the look there.

Another rarity or barrel is one word in the list, and no code.

### A new barrel

1. Its entry at the end of `content/rewards/barrels.json`: id, name, a line about what is in it, one about its name, a colour.
2. What is in it: skins and a Hunter with its id as their `barrel` in `skins.json`. Six things or more.
3. Its picture: an emblem and colours in `art/barrels`.

It then stands beside the others and can be picked. Nothing else has to be changed. To retire one, give it
`"open": false`: nobody can pick it any more, and what came out of it stays. The name may change at any time,
the id never.

### A new Hunter

Their line under `hunters` in `skins.json`, with the id they have in `hunters.json`:
`{"look": "strongman", "rarity": "Uncommon", "barrel": "market"}`. Both have to reach the game together.

**An id is never changed, taken away or used again for something else**, because players own things by it. The `progress` test
compares the list with `released_skins.txt`, and finds a skin without a look, a rarity nobody knows, and a weapon with fewer than
three skins. Every weapon needs three, because weapon levels 10, 15 and 20 bring one each.

### What was saved before

Until January 2027 any skin could be on any weapon. When a file from then is read (`format` below 2), such a skin moves to its own
weapon in the condition it has. If the player already has as good a one there, they get a barrel for it. A skin this version
does not know, because a later one wrote it, is not shown but stays in the file.

Until then there was also one kind of barrel, a golden one for level 40, and barrels with a Hunter in them. Those that still
waited are barrels for any series now, and a golden one is two.

## Badges

Twelve badges are for great rounds. The server notices eight of them, in `DeedWatcher::feats` in `game/sim/deeds`, and
`Progress::add` counts what the other four need over a match or over all of them. A player can put three on their name card, and everybody sees those beside the
name at the end of a match.

| Badge | How |
| :--- | :--- |
| Quick draw | Catch three Props in ten seconds |
| One-person posse | Catch every Prop of a round yourself |
| Bullseye | Catch three Props in a round without a missed shot |
| Close shave, Old school | Catch three Props in a match with the karambit, or with the mallet |
| Last second | Catch the last Prop with five seconds to go |
| Bounty hunter | Catch 1,000 Props |
| Never there | Survive every hiding round of a match without a scratch |
| Last one standing | Win a round as the only Prop left |
| Nerves of steel | Survive a round without changing form or moving |
| Close call | Survive a round with 5 health or less |
| Sly fox | Have 500 of your decoys shot |

Each series of barrels has one more, for having had everything in it. Those follow from the list of barrels.

A new one for a great round goes at the end of `Badge`, and its picture at the end of `EARNED` in `art/badges/pack.py`.

## Weapon levels

Each weapon has 20 levels, and so has hiding. The XP that were earned with it count, but nothing for rounds, wins or a
doubled week. Those of pistols and melee weapons count three times, because they are used far less. The first level takes 300 and each one more than the last. All of them share the same 20 badges.

| Level | A weapon brings | Hiding brings |
| ---: | :--- | :--- |
| 5 | | Gold coins out of your decoys |
| 10 | A skin for it, which is a surprise | A barrel, Bounty |
| 15 | The same | Gold dust for a new disguise |
| 20 | The same | A barrel, Bounty |

How rare it is is rolled as in every barrel, so no skin belongs to a level.

A Hunter hears of a new weapon level at once, on a small sign below the clock. The server only tells what a round paid when it
is over, so that nobody can learn from it who is still hiding. Until then the player's own game counts the catches it has
seen, which never comes to more than the server pays. What was earned in other ways shows when the round is over.

## Rewards for Props

A Prop has to look like any other thing, so nothing can be worn while hiding. What they earn shows in the three moments when
they are seen anyway:

| | When | How many |
| :--- | :--- | ---: |
| Smoke | They change their disguise, and somebody watches | 9 |
| Decoys | One of their decoys is shot: what flies out | 17 |
| Last laugh | They survived. One after the other the living Props hop, spin or wobble and whistle, once the round is over | 9 |

Levels 3, 8, 13 and so on up to 38 bring one, eight for each climb to the top, in the order of `prop_gift` in
`game/progress`. What a player owns follows from their levels, so it is not kept anywhere. All of them are listed in
`game/sim/prop_looks.cpp`. A new one goes at the end of its list, because the number of each is sent and saved.

**None of this may tell a Hunter anything early.** They learn the colour only with a change they could see, the things in a
decoy only when it bursts, and the laughs only after the round. A Prop, a decoy and a barrel all have a colour of 0 until
then. `secrets` in `online_tests.cpp` checks this.

## The badge of the year

At level 40 a player takes the badge of the year and starts again at level 1. They press a button for that, so it can wait,
and XP that were earned at the top count for the next climb. Everything else stays. The levels pay their barrels again, but
the barrel of level 2 comes only the first time.

The badge can be earned several times a year: its stones go from pearl to emerald, sapphire, amethyst and ruby. **Each year
needs a badge of its own**, drawn in `art/badges/year.py`, with `kLastYear` in `game/progress/honours.h` and `year_badge()` in
`game/ui/catalogue.cpp`. Without one, the last there is goes on being earned.

## Where it is kept

With an [account](accounts.md) on our servers, and nowhere else. The service pays each round once and opens the barrels with
this same code, in `game/progress/ledger`.

A game that knows no servers keeps it on the player's own computer, next to the settings, as lines of text. Lines that a version does not know are skipped, and
numbers are kept within limits. Somebody who wants to can change that file, which hurts nobody as long as it is only for
looks. So **nothing earned this way may ever be traded or sold**.

In an official match the level, the badges and the skins that others see come from the account. In all others they come from
the player's own game, and are only shown.

`--all-skins` starts the Mac app with every skin and Hunter, for trying them out. It leaves what was earned alone.
