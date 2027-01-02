# Screens: menus and in-match interface

What every menu and in-match screen looks like and how it behaves, for whoever builds it natively.
The pictures are on the design canvas
[Menus and in-match screens](https://claude.ai/artifact/JuBdiM7xqkWygUjtF5xpF1), which the owner
approves (sign-in needed). The codes below, such as `H2`, are the screen names there.

**Status:** all approved. The menus and in-match screens were approved on 2026-12-24. The main menu
picture, the gloves (the fourth Loadout slot and M6b), the first-person hold with arms, choosing a
Hunter (M5b and M5c), muting a teammate (M4 and H6) and the Credits page (M11b) were approved on 2026-12-25.

| File | What it is |
| :--- | :--- |
| [`ui.json`](ui.json) | Sizes, positions, states and timings, to read into code |
| [`icons/`](icons/) | The icon set: SVG on a 24-point grid, one colour, tinted when drawn |
| [`content/ui/fonts/`](../../content/ui/fonts/) | The two fonts the game loads, with their licences |

Colours and fonts belong to `art/foundations/`. The names used here (sun, ink, paper, Hunter, Prop)
are the palette names from there. `ui.json` repeats the values so it can be used by itself.

## The rules

1. **If you can press it, it has thickness.** Buttons, sliders and selected cards have a 3-point ink
   outline and a solid ink lip below. Pressing sinks them onto the lip. Things that are only read
   have no lip.
2. **Menus are paper, the match is smoke.** Menus use solid cream panels. In a match, panels are
   see-through dark brown over a blurred copy of the world.
3. **The middle belongs to the world.** In a match everything fixed sits at the edges. Only the aim
   point, hit marks, sound marks and short messages may enter the middle.
4. **Never colour alone.** A team colour always comes with its icon: a hat for Hunters, a barrel with
   eyes for Props. Low, empty and popped states also change shape or words. The one exception is
   [the colour of a name](#names-show-how-rare-something-is).
5. **One yellow button.** Sun yellow marks the one main action on a screen, the selected item, and
   you in every list of players.

## Layout and scaling

- Positions are in points on a **1440 × 900** reference screen.
- Scale by `min(width / 1440, height / 900)`, then by the player's text size setting.
- In a match, each group keeps its distance from its own corner or edge, so a wider screen shows
  more world and not a stretched interface. The edge margin is 32.
- Menus keep the 1440 × 900 block centred, and the background scene fills the rest.
- No text is smaller than 13 points. Anything pressable is at least 44 points high, except the keys
  shown in hints.

## Screens and how they connect

| Code | Screen | Goes to |
| :--- | :--- | :--- |
| M1 | Main menu | M2, M5, Inventory, Rewards, M7, quit |
| M2 | Play: the maps as a list of tiles, the one you point at over the whole screen, team size, quick or private | M3 |
| M3 | Finding a match. The menu stays usable | M4 when found, M1 on cancel |
| M4 | Lobby: both teams, ready, swap team, invite | H1 or P1 when the countdown ends |
| M5 | Loadout: what you carry, large, with its skins. A category along the top opens its weapons as tiles | M5b, M6, M6b |
| M5b | Choose a Hunter: a list of portraits, and one large live Hunter to turn and look at. M5c shows it with 24 | M5 |
| M6 | A closer look: turn the weapon, see and inspect it in your hands, move the light | M5 |
| M6b | A closer look at the gloves, alone or holding your weapon | M5 |
| Inventory | All that the player has earned, to sort, filter and search. Each opens large, to put it on | M5b for a Hunter, M1 |
| M7 to M11 | Settings: graphics, controls, crosshair, sound, accessibility | back to where you came from |
| M11b | Settings, Credits: whose work is in the game, with each licence | back to where you came from |
| M12 | Pause. The match keeps running behind it | the match, M5, M7, M1 |
| H1 | Hunter, hiding phase: frosted view, countdown, last loadout change | H2 |
| H2 | Hunter, active hunt | H3, H4 |
| H3 | Hunter, whistles sounding and a hit on a living Prop | H2 |
| H4 | Hunter, Final Frenzy | R1 |
| H5 | Hunter, inspecting a weapon. The match interface fades out | H2 |
| H6 | Scores, held open with Tab | the match |
| P1 | Prop, hiding phase: pick a starting form | P2 |
| P2 | Prop, moving | P3, P4, P5 |
| P3 | Prop, locked with the camera free | P2 |
| P4 | Prop, your whistle sounding | P3 |
| P5 | Prop, hit and running, with a flash just used | P6 |
| P6 | Prop, popped and watching a teammate | R1 |
| R1 | Round over: who won, score, sides swap | H1 or P1, or R2 |
| R2 | Match over: result, awards, both teams | M4 on play again, M1 |

## Hunters and gloves

- Every Hunter comes with their own gloves. Until the player equips a pair, the gloves in M5 are
  those, by name, and they are what first person shows.
- The first tile of the gloves in M5 is the Hunter's own pair, to go back to it.
- First person (H2 to H5) shows the arms of the Hunter the player chose, with the gloves they wear.
- All Hunters play the same, and teammates may choose the same one. The panel in M5b says so.

## Choosing a Hunter

The numbers are in `hunterPicker` in `ui.json`.

- One Hunter stands full height between the two panels, drawn live, and moves all the time. They hold
  the player's primary weapon from the Loadout. No panel ever covers them.
- The list on the left holds a portrait and a name for each Hunter: two columns up to 8 Hunters, three
  smaller columns from 9, and it scrolls when it is full. Portraits are still pictures, made from the
  models in the same light, so only one Hunter has to be loaded at a time.
- Looking at a Hunter and choosing one are separate. The one you look at has the yellow outline. The
  one you play keeps the check, and the yellow Choose button turns into a flat "Your Hunter".
- Left and right look at another Hunter, Return chooses, Esc goes back to the Loadout. Dragging turns
  the Hunter, and they coast to a stop. Scrolling comes closer, up to the face and chest.
- Changing Hunter is a short fade. Until the model is ready, show its still picture in the same place.
- The place behind is the plaza in the evening, out of focus. The sun comes from the front left and two
  lights from behind draw the edge of the Hunter. Only their shadow falls on the ground: sharp at the
  soles, soft further away.

## Picking maps

The owner chose this version on 2027-01-01 from [two to click through](https://claude.ai/artifact/UkA6VCTS2YCZR1oUzzbGqU).
It replaces a row of cards that got thinner with every new map. The code is `game/ui/map_picker.cpp`.

- Tiles keep their size, three in a row, however many maps there are. Twelve fit. With more, the list scrolls and a cut-off row
  at the bottom shows that there is more. The scene `play-many` shows it with 24.
- The map you point at, or move to with the keys, fills the screen, with its name and one line about it. The list stands on the
  dark left side, so the right half of a map's picture should hold what is worth seeing.
- A quick match starts at "Any map". The first tile you press picks only that map, and more presses add more. With none or all
  of them picked it is any map again. An empty box on each tile says that several can be picked.
- "Any map" and how many are picked stand beside the team size, in the bar that never moves. Going back to any map keeps what was picked,
  one press away.
- A private match has exactly one map, which is kept apart from those for a quick match.
- White is the frame of the one you look at, yellow with a check that of those you picked.

A map's picture is `content/ui/pictures/map-*.jpg`, 1920 by 1200, drawn by the game itself from a place where the best of the map is
on the right, above the bar, and nothing busy is behind the name. These three were drawn with `--props 1 --phase hunt --size 2560x1600`:

| Map | `--from-point` |
| :--- | :--- |
| Village Plaza | `0.8,4.6,10.2,-6.5,2.6,-5` |
| Toy Workshop | `5.5,4.6,12.8,-7,1.6,-2` |
| Harbor Tavern | `12.5,5.5,13,-9,1.8,6` |

## The Loadout

The numbers are in `loadout` in `ui.json`. The owner chose this version from
[two to click through](https://claude.ai/artifact/CnLhmfKejUyPPEJu93bUre), where every part has its reason, from the
[Laws of UX](https://lawsofux.com). Weapon and skins are one flow, not two screens.

- It opens on the weapon you carry, large, with its skins beside it. That is what most people come for, so it takes no
  click (Pareto Principle), and what you look at is the largest thing there (Von Restorff Effect).
- On the left is all you carry: the Hunter, three weapons, gloves, and your Prop. Pictures only, as each is known by its shape. Yellow is
  the open one (Selective Attention).
- Along the top are the categories, in words: SMGs, rifles, shotguns, snipers, machine guns, pistols, melee and gloves.
  Only those with something in them show. One category at a time keeps the choice small, however many weapons come (Hick's Law).
- A category opens its weapons as large tiles, three in a row, a name and a picture each, in the skin the player has on
  them. They scroll, and a cut-off row at the bottom shows that there is more.
- Choosing a weapon also takes it along and returns to the large view. Choosing a skin puts it on. Nothing asks for a
  confirmation, and the weapon on the left hops when it changes (Doherty Threshold, Peak-End Rule).
- The skins are those the player has earned, after the plain weapon. One that they have twice shows once, in its better
  condition.
- The Prop has three parts: its smoke, what is in its decoys, and its last laugh. A barrel stands where a weapon would and
  tries out each one that is chosen, with its sound.
- The eye opens a closer look. All else goes away: turn it, move the light, see it in your hands, inspect it.
- What the keys do shows only to those who use them, and always in the closer look (Tesler's Law).
- Q and E, or the lower shoulder buttons, go through the categories. 1 to 5, or the upper ones, go through what you
  carry. F or a press on the right stick looks closer. Esc goes back one step at a time.

No empty places and no locks show for skins that a player does not have. The one list of skins that a player can put on is
`skins_for()` in `game/ui/owned.cpp`.

## Names show how rare something is

The owner asked for it on 2027-01-01, after Counter-Strike 2: the name of something is painted in the colour of its rarity
wherever it stands, and no screen says the rarity in words. A weapon with a skin is one line in that colour, "MP5 | Emerald",
gloves are "Gloves | Scarab" and Hunters, in the inventory, "Hunter | The Lookout". Nothing below it repeats the weapon or the rarity.

| | On paper | On the world or on smoke |
| :--- | :--- | :--- |
| Common | `#6b6762` | `#b9b6b0` |
| Uncommon | `#0f6bd8` | `#5ab4ff` |
| Rare | `#5a149e` | `#a56eff` |
| Epic | `#c4189a` | `#ff86d9` |
| Legendary | `#c01519` | `#ff5548` |

- They are in `game/ui/rarity.cpp` and nowhere else. What everybody has, such as a plain weapon, keeps the ordinary colour.
- It holds for the inventory, the Loadout, barrels, the list of Hunters, the weapon in a match, its inspection, and replays.
- When a Hunter takes out a weapon with a skin, its name stands above the ammunition for 2.6 seconds.
- The skin stands alone only where its weapon is already named, as in the list of skins beside an open weapon, and the weapon
  alone where there is room for no more, as on the sign for a last chance.
- The colours can be told apart without seeing red or green. For players who chose other team colours, small diamonds say it
  too, one for each step. Menus that are read aloud say the word.

## The inventory

- It has its own row in the main menu, because what somebody owns is not the same question as what they carry.
- It lists only what was earned, the newest first: whoever comes here has most often just got something. Nothing is locked or
  missing, so it never looks like a shop (Zeigarnik Effect, left out on purpose).
- A tile has a picture, a line in the colour of the rarity, and the name in the same colour below it, as players know it from
  Counter-Strike (Jakob's Law). The line lets the eye find the rare ones in a full page (Von Restorff Effect). Yellow with a
  check is what the player has on.
- Hunters are cut out from the chest up and stand behind that line, lit from one side, as the agents there are. The pictures
  are made by `art/characters/tools/cards.py`, all in one file. Run it after adding or changing a Hunter.
- The tabs are those of the Loadout, and work the same way, with Hunters and All added (Jakob's Law). Only those with something
  in them show.
- Three ways to narrow it down stand in one row: search, rarity and order. The switches for the rarity are the only place that
  names the colours, so this is where they are learnt (Recognition over recall).
- Search finds the name, the weapon, the type, the rarity and the barrel it comes out of, in any order: `ak kraken`,
  `bad apple`. It needs no Return.
- How worn a skin is stays hidden for now, here, in the Loadout and in a match (the owner's wish of 2027-01-01). It is still
  kept, and still seen on the weapon. So two of the same skin are one tile with "×2" in its corner, for the less worn one.
- One line at the bottom says what a thing for the Prop is for, because its picture can't.
- A click opens it large, and one yellow button puts it on. A Hunter opens where Hunters are chosen.
- With nothing in it, it says where things come from, and leads to a barrel that waits or to a match.

## XP, levels and barrels

Approved on 2026-12-30, from a [page to click through](https://claude.ai/artifact/QSFBAohmaZzqo2QEy85qRH). What pays how much is in
[Levels and barrels](../../docs/architecture/levels-and-barrels.md).

- After a match, "Next" on the scores leads to one more page: the player's own badge, the bar that fills, and what the XP were
  for. The next level is not beside it. When the bar is full, the badge comes to the middle, is unscrewed from its seat,
  and the next one is pressed in and locked. It is staged like a scene in a film: a dark page, bars above and below, and
  light and sparks that break out on the beats of the music. It takes about five seconds and one press skips it. While XP are counted, notes climb.
- When a weapon reaches a level during a match, a small sign below the clock does the same with its badge. It waits while
  something more important is on the screen, such as a replay. The timing of both, and of their sounds, is in
  `game/ui/level_up.cpp`.
- A barrel that came with a level shows there, and nowhere during the match.
- Every level has its own badge, made in [`art/badges`](../badges/). It also stands beside each player in the scores at
  the end of a match.
- The level has its own card on the main screen, at the bottom right: the badge, the bar, and how many XP are left. While
  a barrel waits, it sits on the edge of the card. The card and the row Rewards lead to the same screen, with all levels
  and what comes with them.
- The player picks a barrel first. They stand in a row, and below is all that is in the one they look at, each with the colour of
  its rarity. Pointing at a thing says its name, and a click shows it large: a weapon can be turned, lit and held as in the
  Loadout, gloves too, and a Hunter stands there. What the player has is not marked, because anything can come again. The
  chances and how worn a skin is are not said either. A barrel opens only with the yellow button or its key.
- Three smaller ones come out of it. Each pops with one press and shows its thing with the name in the colour of its rarity, and
  the player keeps one. Leaving the screen loses nothing: the three wait.
- A new Hunter stands there themselves, drawn live, in front of the light of their rarity.
- Rewards has three pages along the top, as the Loadout has its categories: Level, Badges and Mastery. Q and E or the
  lower shoulder buttons go through them.
- A badge that is still to come is only a dark shape. One line at the bottom says how to earn the one that is pointed at. A
  click on an earned one puts it on the name card, and with three there already it takes the place of the oldest.
- Mastery has a tile for every weapon and one for hiding. A weapon leads to its category in the Loadout, where the
  horseshoe of its level stands beside its name.
- After a match, one row shows what is new: badges first, then a Hunter, then weapons that went up. Three at most.
- At level 40 the yellow button is "Take your badge". Nothing starts again before the player presses it.

## Muting a teammate

The numbers are in `mute` in `ui.json`.

- In the lobby (M4) and the scores (H6), each teammate who is a person has a small speaker button at the
  same place in the row. You, bots and the other team have none, because there is nothing to mute.
- The button is drawn smaller than 44 points, so the area that takes the press is as high as the row.
- It changes only what you hear. Nobody is told. It lasts until one of you leaves.
- Heard is a paper button on its lip. Muted is dark and sunken, with a crossed speaker, and the word
  "Muted" beside the name. The mark for talking stays beside the name, and is hidden while muted.
- The team list at the bottom left of a match shows a crossed speaker for a muted teammate.
- While Tab is held the pointer is free. Clicks go to the table and never fire, and the mouse does not
  turn the player, but the movement keys keep working. Up and down pick a row and Return mutes. On a
  controller, with the scores button held, the D-pad picks a row and ✕ mutes, and neither does what it
  does in the match. Nothing is picked until the first press.

## Credits

The numbers, and the words for work without a licence text, are in `credits` in `ui.json`.

- Some of the code and art we use may be shipped only with its licence. The page shows the list that
  ships with the game, `content/licences/licences.json`, so the two can never differ.
- Four groups: Code, Fonts, Sounds and Hunters. The list is on the left, and the chosen work with its
  whole licence on the right. The game's version is at the bottom.
- Left and right change the group, up and down pick a row, and Return or scrolling reads on. Every text
  starts at its top. A name that is too long takes a second line and is never cut.
- Lines inside a paragraph of a licence are joined. The words are never changed.

## In-match parts

- **Clock and score** (top centre). Phase name under the time, round wins on each side, and how many
  Props are still hiding. In Final Frenzy the clock turns yellow.
- **Room for the Prop** (Props). A small Prop stands low in the middle of the picture, so nothing covers
  the bottom centre. Health is in the left corner under the teammates. The whistle, the charges and the
  key hints are in the right corner, and so is the name of the teammate you watch.
- **Whistle countdown** (Props, bottom right). A ring that drains over 20 to 25 seconds. In the last
  5 seconds it turns yellow and ticks. While whistling it is a solid yellow disc with a red edge and
  two spreading rings. Hunters never see the countdown.
- **Health** (Props). A picture of the current form, its size tier and its health. Below 40% the bar
  turns red and the number yellow. Damage just taken shows as a pale stretch that shrinks away.
- **Charges** (Props). One yellow bar per use left. At zero the whole button dims.
- **Ammo** (Hunters, bottom centre). A low strip: rounds left, one tick per round, and the three
  weapon slots as cream silhouettes. At a quarter of the magazine or less the number and ticks turn
  yellow and a reload hint appears above the strip.
- **Weapon and gloves** (Hunters, lower right). Nothing in the interface may cover them. The sleeve
  may pass behind the ammo strip. The weapon stays clear of the aim point.
- **Hit marks** (Hunters). Four shapes that read without colour: small grey ticks for scenery,
  yellow ticks with springs for a decoy, large white ticks with a red centre for a living Prop, and
  a red burst for a pop.
- **Sound marks.** An arc around the aim point that points at a whistle, footsteps or a shot, larger
  when closer. Off by default, and open to everyone in Accessibility.
- **Prop forms are secret.** Hunters never see what a living Prop is disguised as, in the scores or
  anywhere else. The server should not send it to them for display.

## Controls

From the spec: right mouse or L2 locks a Prop, F or the D-pad inspects a weapon. The rest are
proposals: E copies the prop you point at, R changes to a random one (R reloads for a Hunter), Q
drops a decoy, G flashes, Z and X turn a locked Prop, V talks, and Tab holds the scores open. All can
be changed in Settings. Hints switch between keyboard and controller with the last device touched.

## Drawing it natively

The design uses only things a game renderer can draw directly:

- **Panels, buttons, bars, dots:** one rounded-box shader with fill, inner outline, lip offset and
  soft shadow.
- **Rings and arcs:** one arc shader with round ends.
- **Smoke panels:** ink at 50% to 66% over a blurred copy of the frame. Reuse the small blurred
  image that the bloom pass already makes. A separate blur would not fit the 0.4 ms shared by tone
  mapping and the interface in the [performance budget](../../docs/architecture/performance-budget.md).
- **Text and icons:** distance-field atlases, so one set stays sharp at every size. Build them from
  `content/ui/fonts/` and `icons/` when the game is built. Do not commit them.
- **Menu backgrounds:** the live map or attic scene, blurred. The large weapon in the Loadout is
  the real model.
- **Digits:** Lilita One's numbers are not all the same width. Place each digit of a clock or
  counter in a cell 0.56 of the text size, centred, so the numbers do not jitter.

Both fonts, Lilita One and Nunito, use the SIL Open Font License, so they can ship with the game as
long as the licence files beside them ship too.

## Accessibility

Text size, sounds shown on screen, three team colour sets, softer flashes, reduced motion, solid
panels instead of smoke, hold or press once, and menus read aloud. Reduced motion removes springs,
spreading rings and screen shake, and keeps fades. Take the starting values from the system's own
accessibility settings where it has them. What a voice says is described in
[Sound](../../docs/architecture/audio.md#menus-read-aloud).

The test `layout` draws every screen at all three text sizes and in small and large windows, and fails when words or
buttons run into each other or leave their panel. A new screen is checked once it is in `SampleMatch::scenes()`.
Words of any length, such as names, go through `Ui::fitted()` or `Ui::text_within()`.

## Sample content

Player names, times, pings, scores and the weapon bars in M5 are samples. Weapon numbers come from
the game's own data. The weapons are the project's own models, and their names and finishes come from
the weapon roster. The main menu, match search and M5b show the real plaza and the real Hunters. The
dark figures in M5c stand in for Hunters added later. The scenes behind the other screens are stand-ins
for the real maps.
