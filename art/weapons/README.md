# Weapons, gloves and finishes

Sources for section 3 of the [game spec](../../docs/spec/game-design-document.md): seven weapons at
real size, gloved hands that hold them, every first-person animation, 33 finishes in six families,
six glove skins, the Hunters' arms, and four wear tiers.

**Status:** approved on 25 December 2026, on the
[Weapons and finishes](https://claude.ai/artifact/QkPWUuMhBAEFndALNQdnfP) page. The game's copies are in
[`content/weapons/`](../../content/weapons/).

| File | What it is |
| :--- | :--- |
| `roster/<weapon>.py` | One weapon each, built part by part the way the real one is |
| `roster/holds.py` | What each hold is for: where the palm goes and what the fingers have to reach |
| `roster/moves.py` | What happens and when in every clip, and where the camera is |
| `roster/fast.py` | The two fast reloads of every weapon |
| `roster/keys.py` | What both are written with: a hand on a hold, beside it, or fetching something |
| `roster/running.py` | The same for sprinting and sliding |
| `roster/rules.py` | Reads the match rules' times from `game/sim/weapons.cpp` and says which clips differ |
| `kit.py`, `parts.py` | The shapes they are built from: pressed sheets, turned parts, tubes, pins, screws |
| `detail.py` | Fine marks baked into the normal map: seams, welds, stipple, lettering |
| `hands/` | The hand and eight gloves, with their bones, in every size from slim to broad |
| `hands/arm.py`, `hands/drape.py` | The Hunters' forearms and sleeves. Their folds come from a small cloth simulation |
| `hands/worn.py` | What they wear on their wrists: a watch and a bracelet, shape and paint |
| `hands/ink/` | Their tattoos, white on black, drawn by `ink.py` of each Hunter in `art/characters/hunters/` |
| `hands/arm_paint.py`, `hands/build_arms.py` | Paints skin, cotton, denim, knit, leather and herringbone wool, and writes the arm files |
| `build.py` | Makes the weapon `.glb` files and bakes their masks |
| `grasp.py`, `grips.py` | Fit the hands to each weapon. Results: `roster/grips.json` |
| `clips.py` | Bakes the animations |
| `clear.py` | Keeps the left hand out of the weapon during a reload, and measures it |
| `bundle.py` | Joins weapon, hands and clips into one file, to try in the game |
| `export.py` | Writes everything the game loads to `content/weapons/` |
| `carried.py` | Makes the light shapes of weapons that other players hold, with the two parts that move |
| `patterns.py` | Draws the finish artwork as vector art |
| `plaza.py` | Renders the sunlit plaza used for reflections and the backdrop |
| `page/data.js` | The roster, materials, finishes, gloves and wear tiers, as plain data |
| `page/finish.js` | The finish painter: base material, then finish, then wear, in one shader pass. The game's copy of its rules is `game/render/paint.h`: change both together |
| `page/frames.mjs` | Many moments of a weapon's clips in one picture, to look a movement over |
| `page/looks.mjs` | Turns `data.js` into the game's `looks.json` |
| `page/effects.js` | Muzzle flash, smoke and flying cases |
| `page/` | The approval page |

Making another weapon? Follow [Adding a weapon](../../docs/architecture/new-weapon.md).

## Rules

- Real weapons, modelled from scratch from how the real parts look and work. Never copy another
  game's models or skin artwork, and never put a maker's name or logo on one: all markings here are
  made up, and all patterns are original.
- True size, in metres. Weapons are never scaled up, in either view.
- Every part that moves on the real weapon is its own node, named for what it is: `bolt`, `slide`,
  `pump`, `magazine`, `trigger`, `charge` and so on. `socket-*` nodes mark the grip, support hand,
  muzzle, ejection port and sight.
- Every surface belongs to a zone: body, furniture, magazine, grip, steel, dark, accent, bright or
  copper. A finish says which zones it covers, so it could be painted on any weapon. In the
  game each skin is for one weapon only: see `content/rewards/skins.json`.
- Hands have normal human proportions (19 cm).
- Gloves and arms are separate files on bones of the same names, so any glove fits any Hunter. Until
  a player equips a pair, a Hunter wears their own: `work` for the Marshal, the Tinker and the
  Harbormaster, `rubber` for Nonna, `thin` for the Gatecrasher, `studded` for the
  Detective and the Lookout, and `cropped` for the Strongman.
- One glove file fits slim and broad hands. It holds the glove for the slimmest Hunter and a shape named
  `broad` for the broadest (`hands/size.py`), and `breadth` in `page/data.js` says how much of it each
  Hunter gets. Only the back, the sides and the wrist grow. The palm side and the length of the fingers
  stay, so every grip still fits.
- Arms match the Hunters in `art/characters/`: colours, how thick the arm is, and where the sleeve
  ends. The values are in `HUNTERS` in `hands/arm.py`, and in `page/data.js` for own gloves and for
  the skin that open gloves show. Change them when a Hunter changes.
- In your own hands the game draws both sides of a surface, because a glove is open at the wrist. In others' hands it
  draws only the front. An open shape shows its hollow inside, or a hole, wherever its back can be seen. Plates that
  lie on something may stay open behind. Where one reaches past what it lies on, give it `back=True`. The game's
  `armory-models` test looks for such places in every clip.
- Weapon, gloves and arms stay under 90,000 triangles together, the most the game allows in first
  person. The M4A1-S in the Tinker's hands comes to 89,150, so nothing here can grow much.

| Weapon | Length | Triangles |
| :--- | ---: | ---: |
| MP5 | 699 mm | 32,176 |
| M4A1-S | 909 mm | 62,056 |
| AK-47 | 891 mm | 49,250 |
| Remington 870 | 978 mm | 26,901 |
| Desert Eagle | 272 mm | 16,562 |
| Karambit | 184 mm | 8,704 |
| Workshop mallet | 329 mm | 32,644 |
| Gloves, both hands | | 15,582 to 18,224 |
| Arms, both sides | | 5,184 to 11,160 |

## How a finish works

Models carry no colour of their own. They carry a zone per vertex, a mask texture (red: ambient
occlusion, green: worn edges, blue: creases) and a detail texture (red and green: slope, blue: how
deep the mark is). Gloves keep the zone number in the blue channel of their masks instead.
`finish.js` paints the full texture set for one weapon or pair of gloves, finish, wear number and
pattern number whenever that combination changes. After that it is an ordinary clear-coated metal
and paint surface. Two families also shift colour with viewing angle when drawn: candy coat and
pearlescent.

The Hunters' arms take no finish. They come with their own colour, normal and
occlusion-roughness-metal textures inside the file.

## How a hold is made

`grasp.py` feels its way round the real shape of a weapon. It moves the palm and every joint until the skin
touches without sinking in, the fingers reach their goals (the first finger on the trigger, for example), the
wrist stays as straight as it can and no joint bends further than a person's. It tries many starts, because a
hand easily gets stuck halfway.

- One set of holds serves every Hunter and glove. It is made for a hand of middling breadth and minds the
  broadest and the slimmest.
- A hold that is there already stays, touched up, unless another is clearly better. `--near` only touches up.
  `python grips.py ak-47:charge` makes one hold again.
- `front` is where a fingertip lies on the trigger, `pulled` where it lies when the trigger is back. The fire
  clips go from the hold `grip` to `pull` and back.
- A thumb bends about its own axis, `THUMB_BACK` in `hands/base.py`. It is not the axis of the fingers.
- The game's `armory-hands` test checks every weapon with every Hunter's own gloves and sleeves: nothing more
  than 4 mm deep, which is soft leather giving way, and the first finger within 2 mm of the trigger.

Between two holds a hand moves in a straight line, which often leads through the weapon. `arc` and `loose` in
`roster/moves.py` swing it out and open the fingers on the way.

## How a clip works

A clip file holds nodes and animations only, so the same clips drive any glove and any finish. The
eye is at the origin, looking along -z. The `weapon` node carries the weapon in view space; moving
parts and both wrists are its children. `scenes[0].extras.fov` is the vertical field of view the hold
was made for. Each clip's `extras` give its `length` and its `events`: `shot`, `eject`,
`magazine-out`, `magazine-drop`, `pouch`, `magazine-in`, `ready` and so on. After `ready` the player can fire again.

| Clip | |
| :--- | :--- |
| `draw`, `fire`, `inspect` | Every weapon |
| `reload` | A round is still in the chamber, so only the magazine changes. On the shotgun: one shell |
| `reload-empty` | The bolt, handle or slide has to be worked too. On the shotgun: the first shell, straight into the open chamber |
| `fire-last` | The shot that empties the M4A1-S or Desert Eagle and leaves it open |
| `reload-start`, `reload-end` | The shotgun, before the first shell for the tube and after the last |
| `reload-fast`, `reload-rush` | Two faster ways to reload in a fight, equally long, each with the same endings as `reload` |
| `show` | The M4A1-S, AK-47 and MP5 so far: it opens up for a look inside, in `roster/show.py` |
| `sprint`, `slide-down`, `slide`, `slide-up` | Running and sliding, every weapon. `sprint` and `slide` go round and round |
| `sprint-raised` | The second way to run with a long gun, with the muzzle up. Round and round too |

Every whole move starts and ends in the resting pose, the first frame of `inspect`. Running and sliding
do not: the game lays them under whatever else the hands do. `roster/running.py` keeps the times of the
stride and of the slide, which are those of the Hunters seen from outside. The match rules
decide how long a reload, a draw or a blow takes. `clips.py` compares each clip with them and prints
what does not fit.

A reload follows how each weapon is really handled, and its times come from film of people doing it: `swings`
lets the weapon lag behind the hand like a weight, every event makes it give a little, `falls` drops or throws
the old magazine with gravity, and `empty` hides the rounds in it.

There are two of each (`both()`). With a round in the chamber only the magazine changes (`chambered()`). An empty weapon
has to be made ready to fire. The M4A1-S and the Desert Eagle stand open after their last shot: the hand strikes the
catch, and the bolt or slide runs home in 0.10 s (`runs()`), slow enough for an eye and an ear to follow. The AK-47 and
the MP5 do not lock open in real life, so they are cocked by their handle.

At the event `magazine-drop` the old magazine is free: from there the game lets a real object
fall, with the place, speed and spin the clip has at that moment, and hides the one in the clip until `pouch`.

In some fast reloads the hand brings the new magazine while the old one is still in the gun. The new one is the node
`spare`, with `spare-rounds`, between the events `spare` and `swap`. `bundle.py` adds both to the weapon.

No hand may go into a weapon. A key says where the hand goes, `near()` is the open hand beside a hold, and
`clear.py` moves hand, fingers and forearm round whatever is still in the way. `python clear.py` measures every
frame, and the test `armory-reloads` does the same with the finished models.

`hard` in a clip means that the weapon is handled the way a soldier does, as in `show`. Every event gives the weapon that
many times the usual blow, and the clip gets a node `head`: the turn of the player's head, which follows the weapon a
moment late and jolts with every blow. The game turns the camera with it, as far as the setting for camera shake allows.
`thrown()` makes the throws: a short swing back, over in a quarter of a second, a little too far, and back.

The kick of a shot is not in a clip. `roster/recoil.py` has the numbers, the clip file carries them in
`scenes[0].extras.recoil`, and `game/play/recoil.h` and `page/recoil.js` play them with springs. Change those two together.

## Build it

Needs Python 3.13, node, and Playwright for the stills. Everything lands in `build/`, which git
ignores.

```bash
pip install -r requirements.txt
python patterns.py
python build.py                       # or name the weapons you changed
HAND_TEXELS=4096 python -m hands.build                # or name the cuts you changed
python -m hands.build_arms            # or name the Hunters you changed
python grips.py                       # only after changing a weapon's shape, a hold or the hand; 3 minutes
python clips.py
python plaza.py env build/plaza.hdr
python plaza.py backdrop build/plaza.png
python page/assemble.py --stills      # the finished page is in build/page
```

When everything above is made, `python export.py` writes the game's files, in about two minutes. `python export.py ak-47` writes only that weapon and `looks.json`, in seconds. Then run
the game's `armory-models`, `armory-hands` and `armory-paint` tests. The last compares average colours with approved
ones in `game/tests/approved_looks.inc`, so it fails when a finish no longer looks the way it did.

`python game_pictures.py` draws the pictures of weapons, finishes and gloves that the game's menus show, in
about ten minutes. With a part of a name, such as `finish-` or `hands-nonna`, it only draws those. It prints their sizes for `game/ui/catalogue.cpp`, and the `interface` test compares them.

Serve `build/page` with any static server to open it. Approvals only save on the shared page.

`python bundle.py ak-47` writes `build/first-person/ak-47.glb`, one file with the weapon, both
gloved hands, the Marshal's arms and every clip. `--hunter nonna` and `--gloves driver` choose
others. See the
[content pipeline](../../docs/architecture/content-pipeline.md) for trying it in the game.

## Licences

The hand starts from the generic hand of WebXR Input Profiles (MIT). Its licence is in
`hands/base/`. Lilita One is under the SIL Open Font License and Permanent Marker under Apache 2.0.
Both licences are in `fonts/`, with that of the marking font. three.js (MIT) is downloaded when the
page is assembled.
