# Weapons, gloves and finishes

Sources for section 3 of the [game spec](../../docs/spec/game-design-document.md): seven weapons at
real size, gloved hands that hold them, every first-person animation, 20 finishes in six families,
six glove skins, and four wear tiers.

**Status:** waiting for approval on the
[Weapons and finishes](https://claude.ai/artifact/QkPWUuMhBAEFndALNQdnfP) page. Once approved, the
models, textures and clips are exported to `content/weapons/`.

| File | What it is |
| :--- | :--- |
| `roster/<weapon>.py` | One weapon each, built part by part the way the real one is |
| `roster/holds.py` | Where each palm rests, for every moment a hand touches a weapon |
| `roster/moves.py` | What happens and when in every clip, and where the camera is |
| `roster/rules.py` | Reads the match rules' times from `game/sim/weapons.cpp` and says which clips differ |
| `kit.py`, `parts.py` | The shapes they are built from: pressed sheets, turned parts, tubes, pins, screws |
| `detail.py` | Fine marks baked into the normal map: seams, welds, stipple, lettering |
| `hands/` | The hand, three glove cuts and a sleeve, with their bones |
| `build.py` | Makes the weapon `.glb` files and bakes their masks |
| `grips.py` | Closes the fingers round each weapon until they touch. Results: `roster/grips.json` |
| `clips.py` | Bakes the animations |
| `bundle.py` | Joins weapon, hands and clips into one file, to try in the game |
| `patterns.py` | Draws the finish artwork as vector art |
| `plaza.py` | Renders the sunlit plaza used for reflections and the backdrop |
| `page/data.js` | The roster, materials, finishes, gloves and wear tiers, as plain data |
| `page/finish.js` | The finish painter: base material, then finish, then wear, in one shader pass |
| `page/effects.js` | Muzzle flash, smoke and flying cases |
| `page/` | The approval page |

## Rules

- Real weapons, modelled from scratch from how the real parts look and work. Never copy another
  game's models or skin artwork, and never put a maker's name or logo on one: all markings here are
  made up, and all patterns are original.
- True size, in metres. Weapons are never scaled up, in either view.
- Every part that moves on the real weapon is its own node, named for what it is: `bolt`, `slide`,
  `pump`, `magazine`, `trigger`, `charge` and so on. `socket-*` nodes mark the grip, support hand,
  muzzle, ejection port and sight.
- Every surface belongs to a zone: body, furniture, magazine, grip, steel, dark, accent, bright or
  copper. A finish says which zones it covers, so any finish fits any weapon.
- Hands have normal human proportions (19 cm). Gloves end at the wrist and are separate from the
  sleeve, so a glove skin works on any Hunter.

| Weapon | Length | Triangles |
| :--- | ---: | ---: |
| MP5 | 699 mm | 31,656 |
| M4A1-S | 909 mm | 62,307 |
| AK-47 | 891 mm | 48,894 |
| Remington 870 | 978 mm | 26,895 |
| Desert Eagle | 272 mm | 16,110 |
| Karambit | 184 mm | 8,664 |
| Workshop mallet | 329 mm | 32,644 |
| Gloves and sleeves, both hands | | about 24,000 |

## How a finish works

Models carry no colour of their own. They carry a zone per vertex, a mask texture (red: ambient
occlusion, green: worn edges, blue: creases) and a detail texture (red and green: slope, blue: how
deep the mark is). Gloves keep the zone number in the blue channel of their masks instead.
`finish.js` paints the full texture set for one weapon or pair of gloves, finish, wear number and
pattern number whenever that combination changes. After that it is an ordinary clear-coated metal
and paint surface. Two families also shift colour with viewing angle when drawn: candy coat and
pearlescent.

## How a clip works

A clip file holds nodes and animations only, so the same clips drive any glove and any finish. The
eye is at the origin, looking along -z. The `weapon` node carries the weapon in view space; moving
parts and both wrists are its children. `scenes[0].extras.fov` is the vertical field of view the hold
was made for. Each clip's `extras` give its `length` and its `events`: `shot`, `eject`,
`magazine-out`, `magazine-in`, `ready` and so on. After `ready` the player can fire again.

| Clip | |
| :--- | :--- |
| `draw`, `fire`, `inspect` | Every weapon |
| `reload` | A round is still in the gun. On the shotgun: one shell |
| `reload-empty` | The bolt, handle or slide has to be worked too |
| `fire-last` | The shot that empties the M4A1-S or Desert Eagle and leaves it open |
| `reload-start`, `reload-end`, `reload-end-empty` | The shotgun, before the first shell and after the last. The empty one pumps |

Every whole move starts and ends in the resting pose, the first frame of `inspect`. The match rules
decide how long a reload, a draw or a blow takes. `clips.py` compares each clip with them and prints
what does not fit.

## Build it

Needs Python 3.13, node, and Playwright for the stills. Everything lands in `build/`, which git
ignores.

```bash
pip install -r requirements.txt
python patterns.py
python build.py                       # or name the weapons you changed
HAND_TEXELS=4096 python -m hands.build field driver fingerless
python grips.py                       # only after changing a weapon's shape, a hold or the hand
python clips.py
python plaza.py env build/plaza.hdr
python plaza.py backdrop build/plaza.png
python page/assemble.py --stills      # the finished page is in build/page
```

Serve `build/page` with any static server to open it. Approvals only save on the shared page.

`python bundle.py ak-47` writes `build/first-person/ak-47.glb`, one file with the weapon, both
gloved hands and every clip. See the
[content pipeline](../../docs/architecture/content-pipeline.md) for trying it in the game.

## Licences

The hand starts from the generic hand of WebXR Input Profiles (MIT). Its licence is in
`hands/base/`. Lilita One is under the SIL Open Font License and Permanent Marker under Apache 2.0.
Both licences are in `fonts/`, with that of the marking font. three.js (MIT) is downloaded when the
page is assembled.
