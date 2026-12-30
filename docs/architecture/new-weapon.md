# Adding a weapon

From photographs to a finished gun in a match, in the order that works. Written for somebody who has not seen the
first seven being made. Each step says what a Glock-18 would need. Details of every tool are in
[`art/weapons/README.md`](../../art/weapons/README.md); read that first, then this.

**The short way:** start from the gun that is most alike, and change it. A pistol starts from the Desert Eagle, a rifle
that locks open from the M4A1-S, one that does not from the AK-47 or the MP5, a shotgun from the Remington 870. Never
start from an empty file. `git grep -n desert-eagle -- art game platforms` shows every place a pistol appears.

## Who does what

| Part | Where | Whose |
| :--- | :--- | :--- |
| Model, holds, first-person clips, recoil in the hands, export, menus | `art/weapons`, `game/ui`, `content/weapons` | You |
| Damage, spread, climb, how long a reload takes | `game/sim/weapons.cpp` | Match rules. Propose numbers, they test the balance |
| Sounds | `art/audio`, `game/audio/match_sounds.cpp` | Sound. You give them the times |
| How others see a Hunter hold, fire and reload it | `art/characters/moves`, `content/characters` | Characters' movements. Last, once your clips are final |

The owner approves how everything looks and sounds, from a picture or a film, never from a description. There are three
such moments, and nothing after one is worth making before it:

1. **The gun**: from both sides, close up, and held in first person.
2. **The movements**: a film with sound of every reload, first with a round in the chamber, then empty, and of firing.
3. **From outside**: a film of a Hunter who does the same.

Merge only when all three are approved and the tests pass.

## Set up

Python 3.13 with `art/weapons/requirements.txt`, node with Playwright, a C++20 compiler and CMake. The match and its tests
build on Linux as well: `cmake -S . -B build && cmake --build build -j4`, then `ctest --test-dir build -j2 -E '^talk$'`.
More than two at a time runs out of memory with 16 GB.

`art/weapons/build/` is not in git, and a single gun needs the gloves in it. Make what is missing once, in this order, with
the commands under "Build it" in the README: `patterns.py`, `hands.build`, `hands.build_arms`, `build.py`, `clips.py`,
`plaza.py`. After that a change to one gun takes:

| Command, in `art/weapons` | For a pistol |
| :--- | ---: |
| `python build.py glock-18` | 1 minute |
| `python grips.py glock-18` | 2 minutes |
| `python clips.py glock-18` | 1 to 5 minutes |
| `python clear.py glock-18 --gloves work,thin` | some minutes |
| `python page/assemble.py` | 2 minutes |
| `node page/stills.mjs build/page OUT '^side-glock'` | seconds |
| `node page/frames.mjs build/page OUT.jpg glock-18 reload-empty@0-2.4/.1` | seconds |
| `python export.py glock-18` | seconds |

Always name the gun. Without a name `grips.py` solves every hold again, and holds that were approved move a little.

## 1. References

Look for them before the first line of code: a side photograph from exactly 90 degrees, on which you can measure; close-ups
of the back, top, muzzle and magazine; the maker's table of sizes and weights; film of an empty reload and one with
rounds left, at real speed, of somebody trained; film of a single shot from the side, slowed down. Write down for each
reload when the hand touches what. How Counter-Strike 2 and Call of Duty show the gun helps to judge a pose.

Pictures and film are for study. They never go into the repository or on a page, only links in your notes do. Models, skins and clips
of other games are never copied. If a site asks for proof that you are no robot, use another site.

> **Glock-18.** [The maker's page](https://eu.glock.com/en/products/pistols/g18) gives slide 186 mm, whole length 204, width
> 34, height with magazine 155, barrel 114, 625 g without a magazine, 705 g with an empty one, 940 g loaded, 19 rounds
> of 9 mm (17 in a shorter magazine), about 20 shots a second in automatic fire. Choose one generation and keep to its photographs: finger
> grooves, rail and slide marks differ.

## 2. The match rules

Add a row to `kWeapons` in `game/sim/weapons.cpp`, **at the end**. The place in the table is the number that
matches and the default loadout use (`{0, 4, 5}` in `weapons.h`), so a row in the middle changes everybody's guns. The table holds up to 16
(`kMostWeapons`). Raise `kProtocol` in `game/net/protocol.h`, because an older game does not know the new number.

- `.category` says what sort of weapon it is, such as `WeaponCategory::kPistol`. The Loadout shows it in that category, and
  the slot it is carried in follows from it. Without one, the game does not compile. A sort that is not there yet is a new
  line in `WeaponCategory` (`weapons.h`) and its name in `category_words()` (`game/ui/catalogue.cpp`), nothing else.
- Climb follows the free recoil of the real gun: momentum of bullet and powder, squared, over twice its weight. The
  comments in `weapons.cpp` and `roster/recoil.py` have those of the other guns. Do not copy a pattern from a game.
- A gun with a magazine needs four times: `reload`, `reload_empty`, `fast_reload`, `fast_reload_empty`. Empty
  takes longer. Take them from your film, then let the clips meet them exactly.
- Ask the match rules' owner to play rounds of computer players, several hundred, before and after. 250 are too few to compare.

> **Glock-18.** `.id = "glock-18"`, `WeaponCategory::kPistol`, magazine 19. About 3.4 Ns and 0.94 kg make 6 J: between the
> M4A1-S (4) and the AK-47 (6.5), but with only the wrists behind it, so begin near 1.2 degrees for a shot. Between 1.2 and 2.0
> seconds for the reloads. The rules know only `automatic` or not. A switch between single shots and bursts would be a new rule:
> make it fire single shots first, and ask.

## 3. The model

`roster/<gun>.py`, one function that returns a `Weapon`, listed in `WEAPONS` in `roster/__init__.py`. `Ref(x0, axis, mm)` turns pixels of the
side photograph into millimetres, so read the outlines off it. Every part is added to a zone and, if it moves, to a group named for what it is.

- **True size.** `build.py` prints the size. Compare it with the maker's table.
- **Shapes from how the real one is made**: sheet steel is `plate`, turned parts `lathe`, everything between `skin` over
  rings. Edges are bevelled or they catch no light. A few big shapes that are right beat many small ones.
- **Small parts make it real**: pins, screws, the catch, the extractor, slide grooves, sight dots, the round in the magazine.
  Cut lines, letters and stipple are `w.mark(...)`, which costs no triangles.
- **No maker's name or logo.** Markings are made up, like `FISTFUL OF PROPS` on the others.
- **Groups the game looks for**: `magazine`, `rounds`, `trigger`, `slide` or `bolt`, `release`.
- **Sockets**: `grip`, `support`, `muzzle`, `eject`, `magazine`, `sight`, `trigger`, and what a hand works, such as `slide` or `catch`.
- **At most 60,000 triangles**, because gun, gloves and arms share 90,000. A pistol needs 15,000 to 20,000.

Then its row in `WEAPONS` of `page/data.js`: `stock` gives every zone a material and colour, `art` and `focus` say where
a finish puts its picture. All finishes and the wear work at once; look at one of each family. A new finish is not part of a new gun.

> **Glock-18.** From `deagle.py`, keeping its slide, trigger and magazine. Zones: slide and barrel `body` and `steel`, the frame
> `furniture` as polymer, stipple on `grip`. No hammer and no safety lever: a striker inside, a small lever in the trigger, a
> selector at the back left of the slide, and a slide stop on the left of the frame. The magazine is steel in polymer.

## 4. The holds

`HOLDS` in `roster/holds.py` says what each hand has to reach, `VIEW` in `roster/keys.py` where the eye and elbows are.
Copy those of the gun you started from, move the numbers, run `grips.py`, and look.

- `trigger_hand` needs the trigger finger **on** the trigger, with `press` 1 to 1.6 mm so that thin gloves reach it too.
- Give ring and little finger places of their own, 15 mm apart, or the fingers spread and the last one hangs below the grip.
- `grips.py` prints what is not good: more than 4 mm deep, a goal that is off, a part that does not touch.
- One hold serves all eight Hunters. Test `armory-hands` checks each with their own gloves and arms.

> **Glock-18.** `grip`, `safe`, `pull`, `support`, `magazine`, `slide` and `catch` as for the Desert Eagle, with a grip that is thinner by
> 5 mm and more upright. The thumb of the left hand presses the slide stop (`catch`).

## 5. The clips

Fourteen for a pistol: `draw`, `fire`, `fire-last`, `inspect`, `reload`, `reload-fast`, `reload-rush`, each of these three
with `-empty`, and `sprint`, `slide-down`, `slide`, `slide-up`. A long gun has `sprint-raised` too. A gun that does not lock open has no `fire-last`.

- `roster/moves.py`: a function for the gun, and its name in `MOVES` at the end. `roster/fast.py`: the two fast ones.
  `roster/running.py`: a row in its table. `roster/recoil.py`: a row in `RECOIL`. `clips.py`: its name in `ROUNDS`, if
  rounds show in the magazine.
- Write the empty reload first. `both()` and `chambered()` make the other one from it.
- `clips.py` prints every clip whose time differs from the match rules. There must be no such line.
- What the owner asked for, and what every reload has to show:
  - **With a round in the chamber only the magazine changes.** Bolt, slide and handle do not move.
  - **Empty, the gun stands open** (or is cocked by its handle, if the real one does not lock open), the hand visibly
    strikes the catch, and the slide is seen running home in 0.10 s: `runs()`. Turn the gun so that the player can see it.
  - **The old magazine falls** as an object: event `magazine-drop`, followed by 0.1 s of clean fall in the clip, then `pouch`.
  - **No hand, finger or forearm inside the gun**, in any frame. `clear.py` must say `clear`, except for single frames under 4 mm.
  - Fast ones are bolder, not the calm one played quicker, and the two differ from each other.

Look at a sheet of frames after every change, then at the film. Check the moments between the keys: that is where a hand
takes the short way through the gun.

> **Glock-18.** `deagle()` in both files without `hammer` and `safety`; `recoil` about the wrists as there, with a
> push of 3.6 m/s instead of 5.6. The slide goes back about 40 mm: measure it on the film.

### The show inspection

Pressing inspect twice plays the clip `show`: the gun is opened up the way the real one comes apart. It is an extra. `inspect`,
on one press, stays as it is. The M4A1-S in `roster/show.py` is the one the owner approved, after turning down a careful
version of the same moves. Start from it, and make it like this:

1. **Look up how the real gun comes apart**, from its manual and from film, and write down each step and which hand does it.
   Never carry a step over from another gun: a Glock's slide comes off forward, a Desert Eagle loses its barrel first.
   What does not open, such as the karambit, is spun and tossed instead.
2. **Give the model its inside**: what is seen once it is open, with `inside=True`, and the open places in `w.opened`, or they are
   baked black. Walls need a thickness everywhere. `armory-models` counts every hole. `roster/ar15.py` has the parts of an AR-15,
   `roster/ak47_inside.py` those of an AK-47, `roster/mp5_inside.py` those of an MP5.
   Every side that a hand or the opened gun turns towards the player counts, also the outside of what comes out. Film it in the
   game to see it: `--match-film folder --moves show --from eyes --weapon ak-47`. Whatever is flat black there was forgotten.
   An end that opens (the back of the MP5's receiver) gets its face back as part of what comes off, or `armory-models` finds holes.
   Changing a model moves the hands in every clip that keeps out of its way. So that reloads stay as they were, mark what
   only the show sees as `tucked` and give the plain shapes it replaces in `w.stands`: `clear.py` uses those for all
   other clips. Watch the triangles: at most 90,000 with gloves and arms (`armory-models`).
3. **Handle it like a soldier who has done it a thousand times.** Never like someone presenting it:
   - A throw from one pose to the next takes 0.2 to 0.35 s: a short swing back, too far, and back (`thrown()`). Then 0.5 to
     0.9 s of rest in which there is something to see. Then the next.
   - In those rests the gun is steep, rolled over and large in the picture, never level and small in the middle.
   - The next hand sets off before the last one is done. No hand waits in the air, and the gun never holds still for one.
   - The whole hand grabs, the heel of the hand strikes. No fingertips. On their way hands are half closed (`claw`, `hook`), never
     spread. New holds go into `holds.py`: see `ram`, `slam`, `assist` and `yank`.
   - A round is seen at least once.
   - `hard=2.2` makes every event a blow, and adds the node `head`, with which the camera jolts.
4. **The hand that strikes hides the gun** if it comes from the player's side. Move the gun aside for that moment.
   A hand that reaches very high shows where the arm model ends, its sleeve cut off in the air. Lower the gun in that pose,
   and look for it in spins and tosses.
5. `clear.py <gun>:show`, a sheet of frames every 0.05 s wherever a hand moves, then the film.
6. Put its length into `.show` in `game/sim/weapons.cpp`, and its events into `s.show` in `match_sounds.cpp`. Pins and
   catches sound as heavy as the bolt: `STRUCK` in `art/audio/handling.py`.

Eight to eleven seconds in all. The owner sees a film with sound before it is merged.

## 6. The game's own lists

| File | What to add | Glock-18 |
| :--- | :--- | :--- |
| `art/weapons/carried.py`, `MOVING` | What moves on the light gun that others see | `feed=("magazine", "rounds"), action=("slide",)` |
| `art/weapons/page/effects.js`, `app.js` | Flash and case on the review page, who holds it there | As the MP5's case, a smaller flash |
| `game/play/effects.cpp`, `kMuzzles` | Flash, smoke, case, bullet and crater | `kSmallCase`, 0.0090, 0.034 |
| `game/play/magazines.cpp`, `kWeights` * | Grams of an empty magazine and of a round | 80 and 12 |
| `game/play/stand_ins.cpp` * | A few boxes, shown if the model is missing | As the Desert Eagle, shorter |
| `game/ui/catalogue.cpp`, `kWeaponWords` | One line, five bars. Its place here is its place within its category | After the Desert Eagle |
| `game/ui/catalogue.cpp`, `kPictures` * | `weapon-<gun>.webp` and its size, after the mallet's | |
| Lists of guns in `motion_tests`, `magazine_tests`, `feel_tests`, `effects_tests` * | Its id, wherever guns like it stand | |
| `docs/spec/game-design-document.md` A2, A3 | Climb and seconds | |

**No test notices a missing entry marked \*,** nor a gun without a shot's sound. Check those by hand.

Then `python export.py glock-18`, which writes the gun, its light copy and `looks.json`. For the menus
`python game_pictures.py weapon-glock` draws the picture into `build/game-pictures`. It only replaces pictures that are already in
`content/ui/pictures`, so copy a new one there yourself, and put the printed size into `kPictures`.
`python game_pictures.py look-glock-18` draws it in every finish, as a new last row of `weapon-skins.webp`. Its size
follows from the tables. The test `interface` compares it, so it fails until the picture has the row.

## 7. Sounds

Give the sound owner the events and seconds of all six reloads: the `events` in the clips. They

1. find **real recordings** of the gun, or of the closest one, public domain or CC BY. No tones or noise made by code: the
   first gun sounds had them and were rejected;
2. add the gun to `GUNS` in `art/audio/guns.py`, and to `MOVES`, `SIZE`, `SHUTS`, `OPENS` and `RUNS` in `handling.py`;
3. run `python3 art/audio/build.py weapons/glock-18` (the first run downloads 4 GB) and commit what it writes, with
   `CREDITS.md`. A CC BY source also goes into `content/licences/licences.json`;
4. add the times to `sounding()` in `game/audio/match_sounds.cpp`, loaded and empty, for calm and both fast ones.

A time there is the moment of contact. For `slide-run` it is the click, and the slam comes 0.10 s later, so the clip has to
close in that moment. If you change a clip afterwards, change its times too.

> **Glock-18.** The libraries in use have a Walther PPQ and an H&K P30L, both 9 mm pistols: the PPQ for the hands'
> sounds, the P30L for the shot in the open. Look for a real Glock first, and tell the owner what it is made from.

## 8. From outside

Only when the clips are approved, because every change makes this again for all eight Hunters. In `art/characters/moves/arms.py`
the gun goes into `KINDS` and `MOVING`, a long gun into `HELD` as well, and every gun into `HIGH`, which says how it is reloaded. `moves/build.py` makes the rest from your
clips: hold, aim, fire, every reload, for a match and for the menus. Eight Hunters take about an hour. `tools/holds.py` and
`tools/clash.py` measure the result. The files are 30 MB in a public repository, so push them once, when they are finished.

> **Glock-18.** `KINDS` "pistol", `MOVING` `feed="magazine", action="slide"`. No row in `HELD`. `tilt` in `HIGH` rolls the well towards the hand from the waist.
>
> **Radian Model 1.** `KINDS` "long", `MOVING` `feed="magazine", action="bolt"`, `HELD` as the M4A1-S. Its row in `HIGH` limits with `yaw` and `roll` how far
> the rifle swings: first person turns it to show the port or the handle, and from outside that folds the left wrist. `palm` turns the hand that hits the bolt catch.
>
> **AK-47.** `rock` and `cock` in `HIGH`: the muzzle comes down while a magazine is rocked out, and the rifle is lower while its handle is pulled, so that the hand
> does not hide the face. **Remington 870.** First person pushes shells in from behind the gun, where no arm of the same body reaches. From outside the hand comes from below.

The brass counter for catches needs a place too: a line in `PLACES` in `art/weapons/counter/place.py`, on a flat part of the
side that the player sees, clear of the hands and of everything that moves. `python place.py OUT <weapon>` draws it.

## 9. Check and merge

```sh
ctest --test-dir build -j2 -R 'armory|rules|feel|effects|audio|interface|hunters|motion|magazines|scene' --output-on-failure
```

Until each step is done the tests say what is missing: `armory-*` the model, clips, sockets and recoil, `effects` the
muzzle, `interface` the menus, `audio-match` the reload sounds, `hunters`, `motion` and `scene-*` the movements from outside. Run a failed test
alone while you mend it, and all of them once at the end.

See the finished gun in the real game: `--weapon glock-18` with `--clip`, `--finish` or `--hunter-is`, and films with
`--moves reload-fast --from eyes`. Without a Mac, GitHub's draw them: "Pictures from GitHub" in
[`CONTRIBUTING.md`](../../CONTRIBUTING.md).

`game/tests/approved_looks.inc` may get a row for the gun once it is approved. Real names of guns are trademarks. Which
names stay is settled before the game is sold, so keep the name in `kWeapons` and `data.js`, and out of pictures.

## Mistakes made on the first guns

| What went wrong | What to do |
| :--- | :--- |
| The hand sank into the shotgun, and the trigger finger lay beside the trigger | Look at both sides of every hold, close up |
| Hands went through the gun in the middle of a reload | `clear.py` on every reload, with thin gloves too |
| The magazine vanished in the air | `magazine-drop`, 0.1 s of fall, `pouch` |
| Every reload cocked the gun, even with a round in the chamber | Two modes, always |
| The bolt closed out of sight and without a sound | Turn the gun, 0.10 s run, slam as the loudest sound of the reload |
| Numbers were fine, but a forearm went through the chest | Look at pictures of every gun **and** measure. Neither is enough |
| `clear.py` was fine, but the hand held the wrong place | Look at each hold from both sides at its moment of work |
| A slanted magazine showed a bullet poking out of its front | Rounds sink along the lean of the magazine (`LEANS` in `clips.py`) |
| Recoil was one clip that jumped the same way each time | `recoil.py`. Never put a kick into a clip |
| Recoil was kind to the player | Work it out from the real masses |
| A dotted line shimmered along the AK-47's cover | Plates inside stay 1 mm clear of the surface above them |
| Holes showed where a plate reached past what it lay on | `back=True` |
| A hold was solved again and approved fingers moved | Name the gun or `gun:hold` for `grips.py` |
| Two copies of the sources, one old | One worktree. Clips are baked from what is committed |
| The first show inspection was handled with care, like something in a shop window | Rough, fast, with the whole hand: see "The show inspection" |
| Questions about a look without a picture | A film or picture with every question |
| A part taken off the gun passed through its wall or through an arm | Measure every loose part against the gun, the other parts and both arms. `clear.py` only looks at hands |

If the same check fails three times in a row, stop turning numbers. Look at the picture, go back to the reference, or ask.
