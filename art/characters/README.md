# Hunters

The Hunters, as realistic people with normal human proportions. Everything is written as code and built
with Blender's Python module, so a face, a seam or a boot can be changed, rebuilt and compared like any other
source file.

| Path | Holds |
| :--- | :--- |
| `hunters/<id>/__init__.py` | Name, standing pose, how they stand around, and what they do when they are picked |
| `hunters/<id>/body.py` | Who the person is: age, build, sizes in centimetres, face, skin, eyes and hair |
| `hunters/<id>/clothes.py` | How each piece of clothing is cut and how it falls |
| `hunters/<id>/sheets.py` | The game pieces, and how each one is painted |
| `build.py` | Puts a Hunter together and writes the game file |
| `girth.py` | Measures a body with a tape, and makes one to given sizes |
| `human.py`, `head.py`, `face.py`, `hair.py`, `skinpaint.py` | The person: body shape, head, teeth and expressions, hair, skin |
| `uniform.py`, `carrier.py`, `headwear.py`, `mounts.py` | What soldiers wear: shirt and trousers with pockets, a plate carrier with its pouches, helmets and caps, and buckles, clips and cables that fit them |
| `ink.py` | Paints cloth in layers: weave, seams, patches, wear and dirt |
| `beard.py` | Beards, moustaches and brows out of single hairs, and the picture of those hairs |
| `cloth.py`, `pbd.py`, `fit.py`, `shapes.py`, `sew.py` | The clothes: patterns, a small cloth solver, boots, hats and small parts |
| `tailor.py`, `gear.py`, `fingers.py` | Clothes any Hunter can wear: shirt, collar, trousers, vest and shoes; belts, pouches, straps, chains and laces; gloves with and without fingers |
| `shell.py` | Masks and knitted hoods: a flat pattern with holes, laid round the head |
| `stuff.py`, `tex.py`, `assemble.py` | Materials painted per texel, texture tools, panels and texture space |
| `skel.py`, `rig.py` | Skeleton, weights, standing pose, occlusion and export |
| `folds.py` | Folds in the cloth at elbows, armpits, crotch, knees and ankles, painted on the finished file |
| `moves/` | Every movement: standing, steps, jumps, and what the hands do with each weapon |
| `tools/` | Look at a Hunter, check the game's rules, pack one for the art book |

| Hunter | State |
| :--- | :--- |
| The Marshal | Approved, in the game's content |
| Nonna | Approved, in the game's content |
| The Tinker | Approved, in the game's content |
| The Harbormaster | Approved, in the game's content |
| The Gatecrasher | Approved, in the game's content |
| The Detective | Approved, in the game's content |
| Old Crow | Approved, in the game's content |
| No Name | Approved, in the game's content |
| American Sniper | Approved, in the game's content |

Once a look is approved, `tools/release.py <id>` copies the finished file to [`content/characters/`](../../content/characters/)
and writes what the game needs to know about it in `hunters.json`. The `game_tests` check every Hunter listed there.

## Rebuild a Hunter

```sh
python3.13 -m venv .venv && . .venv/bin/activate
pip install bpy==5.3.1 pillow scipy
pip install --no-deps anny==0.6.2                 # only its body data is read

python art/characters/build.py marshal --size 1024 --fast   # a quick look, about two minutes
python art/characters/build.py marshal                      # the full build, about four minutes
python art/characters/tools/check.py build/characters/marshal.glb
python art/characters/tools/show.py marshal look.png --yaw 0,90,180
```

The clothes are cut and draped on the first run and kept in `build/characters/`. After a change to a
Hunter's `clothes.py`, add `--clothes` to make them all again. To drape only some pieces, name them first in a
run of their own: `build.py nonna --drape shawl,apron`.

Look at the draped cloth without paint with `tools/drape.py`, and at a head with `tools/bust.py`.

## Bodies

A Hunter must have a believable body. `SIZE` in `body.py` says how many centimetres a tape shows round the neck,
chest, waist, hips, upper arm, forearm, wrist, thigh, knee, calf and ankle, how wide the shoulders and the palm
are, and how long the hand is. `girth.sized` finds the shapes that give those sizes. `python girth.py marshal nonna`
prints the sizes next to an average and a strong man and woman, so nobody ends up thinner than a real person.
Keep the hand at 19 to 20 cm for men and about 18 cm for women: the grips on the weapons are fitted to it.

Clothes make a body look thin when they cling. Trousers need 1 to 2 cm of room all round at the thigh and
2 to 3 cm at the knee, sleeves 2 to 3 cm.

## Joints

With two bones at a joint, a bent knee turns into a hose, a raised shoulder caves in and a turned hand wrings the
whole forearm. So `build.py` ends with `joints.py`, which works on the finished file:

- It adds 14 helper bones: half way between the two bones of each shoulder, elbow, wrist, hip and knee, and two along
  each forearm that take part of the turn of the hand. No clip of a match moves them. `turns()` derives them from the other bones, and
  `game/play/hunter_motion.cpp` does the same in the game. Change both together. The clips for menus hold them ready-made.
- It gives skin and clothes new weights, by where each point is. Knees and elbows get a corner on the outside and a
  soft fold on the inside.
- It shapes what a body scan alone does not give a dressed person (`balance.py`, and `BALANCE` in
  `hunters/<id>/__init__.py`): narrower hips, a seat, trousers that fall round and full past the knee, a lower crotch,
  closer sleeves. Under a wide sleeve the step from arm to chest is spread out, or the cloth tears when the arm goes up,
  and skin under a vest or sleeve follows what covers it, or it shows through. A rolled sleeve that ends near the elbow
  hangs on the upper arm.
- It cuts out the skin that nobody can see under clothes (`unseen`), and pulls knots in the cloth smooth (`relax`).
- It cuts long triangles round the knees, as far as the 40,000 triangles allow, so a bent knee stays round. Long, thin ones
  anywhere get the other diagonal: they turn over when the cloth moves a little and show as dark slits.
- A skirt that hangs below the knee falls from the knee (`fall`), or it stands straight out when its wearer slides or sits.
- It finishes the shoes (`shoes.py`): a welt closes the gap between sole and leather, and long trousers end in a clean hem
  on the shoe, over the laces.

Look at them bent: `tools/pose.py` with the clip `sprint` at 0.2 and 0.45 seconds from the side, and
`stand+aim-ak-47` from the front and the back. `tools/through.py` lists where skin or a shirt comes through what lies over it:

```sh
python art/characters/tools/through.py build/characters/marshal.glb marshal-show.glb marshal-moves.glb --only picked,aim,reload
```

## Folds

Cloth that bends at a joint has creases there, also when the limb is straight. `folds.py` paints them on a finished Hunter:

```sh
python art/characters/folds.py build/characters/marshal.glb            # writes the file back; a second name keeps the first
```

It changes only the normal, colour and occlusion pictures of the clothes. Where the folds go comes from the bones and from
where the cloth ends, so run it once, after `joints.py` and any other change of shape. It refuses a file that has its folds.
`CLOTH` says per Hunter which sleeves and trouser legs are cloth, how deep they fold and how wide. A Hunter who is not
named there gets none. No light goes into the colour, only the slightly darker line that dirt leaves in a crease.

## Add a Hunter

1. Copy the folder in `hunters/` that is closest: shirt, vest, trousers and boots are in `marshal`, an apron and
   rolled sleeves in `tinker`, a jumper, bib and knitted hat in `harbormaster`, a skirt and long gloves in `nonna`,
   a hard mask and long hair in `gatecrasher`, a balaclava, a hat with a brim and a load vest in `detective`, a long coat, a beard with braids, a sash and a
   cocked hat in `blackbeard`, a closed wool overcoat, a tie, an eyepatch and riding boots in `oldcrow`,
   a draped poncho with tassels, a fleece vest, a neckerchief and a shaved beard in `noname`, a plate carrier with magazines,
   a radio and a cap worn backwards in `sniper`. The last six are cut with `tailor.py` and `gear.py`, which fit any body.
   Change the name of the folder in the imports and in every `where.load`.
2. `body.py`: choose the age, `muscle` and `weight` (from 0 to 1), then `SIZE`, then the face. Look at the head
   alone with `tools/bust.py <id> out.png`.
3. `clothes.py`: each function cuts one piece from the body and lets it fall. `ORDER` says which pieces need others
   first. Look at them without paint with `tools/drape.py <id> out.png`.
4. `sheets.py`: `pieces()` turns the cloth into light game meshes with panels, and one `p_…` function per material
   paints it. Keep the sum below 40,000 triangles: about 10,500 for the head, 7,500 for hair, 2,500 for gloves
   and the rest for clothes.
   Look at every tattoo and emblem at 18 to 60 pixels and turned as well: nothing in it may cross or hook.
   A Hunter with a covered face can add four things: `COVER(H, x)` names the points of the head that nobody sees, so
   they cost no triangles; `TUCK(H, x)` presses the skin behind the edge of an opening in; `CALM(H)` says how much of each expression is left at every point, so a cheek does not
   push through a mask; `MOVES` lists the sheets that stretch with the face, such as a balaclava.
5. `__init__.py`: `NAME`, `STAND`, `GROUND` (how high the soles lift the feet), `WAYS` and `PICKED`. Whoever wears something long and thin that lies on the ground in a slide also has `SITS`, how much higher than the Marshal they sit.
6. `build.py <id> --size 1024 --fast`, look from every side and from above, repeat. Look again with a weapon at the
   shoulder (`tools/pose.py`, clip `stand+aim-ak-47`): sleeves and straps that follow the wrong bone only show there. Name
   the cloth in `CLOTH` of `folds.py`. Then the full build, `folds.py`, `tools/check.py` and `tools/facing.py`.
7. Make the movements. Look for arms in the body with `tools/solid.py <model> <moves> --steps 16`.

When the look is approved, the Hunter goes into the game:

1. `tools/release.py <id>`, and `<id>-moves.glb` and `<id>-show.glb` into `content/characters/`. Write `line`, `about`, `says`
   and `gloves` in `hunters.json` by hand, and the rarity and the barrel in `content/rewards/skins.json`
   ([how](../../docs/architecture/levels-and-barrels.md#a-new-hunter)).
2. First person: measure the arm with `tools/arms.py <id>`, and describe it in `art/weapons/hands/arm.py`. A shirt, a jumper, a
   leather coat and a wool overcoat are there. Their own gloves and the colour of the skin are in `HUNTERS` of `art/weapons/page/data.js`.
   Then, in `art/weapons`, `python -m hands.build_arms <id>`, `page/assemble.py`, `export.py` and `game_pictures.py <id>`.
3. `tools/cards.py <id>` draws the card of the inventory.
4. Add the id to `kPicturedHunters` in `game/ui/catalogue.cpp` and to the lists in the `armory`, `interface` and `motion` tests.

Every Hunter is our own design. Pictures from other games show a direction, but faces, masks, patterns, tattoos,
names and models are never copied from them.

## Movement

Movements are computed, not recorded. Steps come from how far a leg reaches at each speed, so feet do not slide, and
the hands take the grips and reloads of the first-person clips in [`content/weapons/`](../../content/weapons/), so
both views agree. The hands of the first-person view are a little different in size, so `moves/clasp.py` closes each
Hunter's own fingers on the weapon until they touch it, with the first finger on the trigger. Fingers side by side
bend about as much (`APART`), or one of them slips into a gap of the weapon and looks deformed. `tools/holds.py`
prints how deep any finger is in the metal, how far the trigger is, how far the wrists are bent, how much
neighbouring fingers differ and how far the thumb stands off the hand. A hand that only looks for contact with the metal
turns away from its arm, so `Fit.cost` also knows how far a wrist, a forearm, a knuckle and a thumb go. `HELD` in `moves/arms.py` says how soldiers hold a long weapon when they do not aim: the
stock stays high at the shoulder, the muzzle points down, the left hand is under the handguard, and the first finger
lies straight above the trigger. In the menus the weapon hangs further across the body, with the left hand over the
handguard from the outside: from below, that hold asks a forearm for twice the turn it has. For the same reason
`put_hand` lets an elbow give way before a forearm turns more than about 80 degrees from "thumb up". After a change to
a weapon's clips or to a Hunter's body, make the movements again:

```sh
python art/characters/moves/build.py build/characters/marshal.glb content/weapons content/characters/marshal-moves.glb
python art/characters/moves/build.py build/characters/marshal.glb content/weapons marshal-show.glb show   # for menus
```

Body and clothes are solid for arms, hands and weapon. `Worn` in `moves/clear.py` fills everything worn on hips, belly
and chest to one shape, and `spread` in `moves/arms.py` changes each hold as little as it takes to stay outside of it: the
elbows swing out, the weapon moves a little from the body, and in a sprint the left hand finds its own place round the
handguard. So a vest full of pouches needs no numbers of its own. Free arms hang as far out as the clothes need. A shot
moves the weapon and not the elbow, and a blow has one way for the elbow through all of it (`elbow_path`). On the ground
in a slide the palm lies flat beside the hip, because a shoulder turns only about 50 degrees behind the chest. Check it
with every clip of a Hunter, which takes a few minutes:

```sh
python art/characters/tools/solid.py build/characters/marshal.glb content/characters/marshal-moves.glb
```

| File | Holds |
| :--- | :--- |
| `<id>.glb` | The Hunter, with one clip: `idle`, how they stand when nothing happens. `build.py` adds it with `moves/idle.py` |
| `<id>-moves.glb` | The same skeleton with a `weapon` bone in the right hand, the weapon's moving parts `feed` and `action` under it, and all the clips of a match. No meshes |
| `<id>-show.glb` | For the menus: `idle`, `idle-<weapon>`, `picked-<weapon>`, a greeting, and `check-<weapon>` and `loosen-<weapon>`, what they do now and then between two rounds of the idle. All of these end where the idle begins |

The game blends the clips in `game/play/hunter_motion.cpp`, and the `motion` test measures the result: feet stay
on the ground, both hands stay on the weapon, and nothing jumps from one frame to the next. A clip that repeats
must end exactly where it begins.

There are two ways to sprint with a long weapon, `sprint-<weapon>` with the muzzle low in both hands and
`raised-<weapon>` with the muzzle up beside the head in the right one. `game/play/sprints.h` chooses anew whenever a
player sets off.

Running (`moves/gait.py`) is measured on real runners, and `moves/slide.py` makes the slide: down on the left hip out
of either foot, along the ground, and up again over the foot ahead. The game plays `slide-up` by the way they make, not
by the clock, so that foot stands still.

Crouching (`moves/crouch.py`) is one knee on the ground while they stay in place, with either foot ahead, and a low walk
in all directions (`sneak` and `crouch` in `moves/gait.py`). `kneel-left` and `kneel-right` hold the way down, from
standing at the start to kneeling at the end, and the game plays them by how low the Hunter is. `slide-low` leads from
the slide onto one knee. `kneel-<weapon>` and `creep-<weapon>` are the arms for both. Measured on recordings of people
walking crouched and checked against film of Call of Duty and of people with rifles.

## Rules each Hunter keeps

- At most 40,000 triangles, 128 bones, four bones for each point, and 2048 px textures.
- Metres, +Y up, facing +Z, feet on the floor at the origin.
- Gloves are a mesh and a material of their own, so glove skins can replace them.
- Seven expressions: blink, happy, angry, surprised, suspicious, laugh and talk. All rest at 0 unless a clip
  uses them.
- New hair is made with `beard.py`. Put `STRANDS = dict(dark=…, light=…, grey=…, greys=…)` into `body.py` instead of `HAIR`, and take
  the cells `b.UNDER`, `b.LOCK`, `b.WISP` and `b.SHORT`. `b.full()` and `b.moustache()` return four layers each: a dark soft coat, locks,
  a few lighter hairs that cross them, and short ones alone on the skin at the rim. `hunters/sniper/body.py` shows it. Three things make
  it look like hair and not like strips of paper: hairs 0.3 mm wide on the sheet, each with its own colour, bend and end; roots at even
  distances (`b.even()`); and a relief, so that each hair catches the light by itself. Use two segments per lock: the bend is in the picture.
  A long or braided beard hangs its own locks on the chin and can use the same cells. Stubble is painted on the skin.
  A big beard needs a small `side`, or the hair in front of the ears stands off like shingles. White hair needs a light `dark` tone too.
  `python3 art/characters/build.py ID --hair FILE.glb` renews only the hair of a finished model and takes half a minute (`graft.py` puts it
  in). It needs the hat: `build.py ID --drape hat` makes that alone.
- Hair is cut out by its alpha (`MASK`), and clothes are drawn on both sides.
- No light is painted into the colours. Shade in the folds is stored on its own, in the red channel of the
  `orm` picture, and never goes below about 0.3.

## Body data and credits

The people start from the MakeHuman base mesh, its shape targets and its game skeleton (MakeHuman Community,
MPFB2), and their expressions use the Face Units asset pack by Mika Suominen. Both are released under CC0 1.0.
They are read from the data folder of the `anny` package 0.6.2 on PyPI. That package's own code is not used
and nothing of it is stored here.

How the hips, chest, head and legs move in a run are averages of recordings from the CMU Graphics Lab Motion Capture
Database (mocap.cs.cmu.edu), created with funding from NSF EIA-0196217. The recordings themselves are not stored here.
