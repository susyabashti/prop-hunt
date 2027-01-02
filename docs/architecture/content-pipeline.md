# Content pipeline

How a design in [`art/`](../../art/) becomes something the game loads from
[`content/`](../../content/). Following these rules means a look approved in the design system
carries into the game without being remade.

## Models

- **Format:** glTF 2.0 binary (`.glb`), one object per file.
- **Units and axes:** metres, +Y up, facing +Z. The origin sits at the centre of the base, so an
  object placed on the floor touches it.
- **Bevels are real geometry** on edges that form the silhouette. Smaller edges use the normal map.
- **Collision** is a second mesh in the same file named `collision`: one box, capsule or simple
  convex shape that matches the visible size. The spec requires hitboxes to match what players see.

| Object | Triangles, close up | Texture size |
| :--- | ---: | ---: |
| Hunter | 40,000 | 2048 |
| First-person weapon and gloves | 90,000 | 4096 |
| Tier 1 prop (large) | 12,000 | 2048 |
| Tier 2 prop (medium) | 8,000 | 1024 |
| Tier 3 prop (tiny) | 5,000 | 1024 |

These are ceilings, not goals. Tiny props get plenty because Hunters inspect them from very close.

### Characters

The loader refuses a file that breaks one of these limits, and says why.

| | Limit |
| :--- | ---: |
| Bones in one skeleton | 128 |
| Bones pulling on one vertex | 4 |
| Expressions (morph targets) stored in one mesh | 64 |
| Expressions showing at once. With more, the 8 strongest show | 8 |

- Keep the head as its own mesh part. Expressions then store only the head's vertices, which keeps
  memory small.
- Expressions store position and normal changes. Name each one, such as `smile` or `blink-left`.
- Leave expressions at 0 in an animation unless it uses them. An animation is played as it is written, so
  one that holds five faces fully on shows all five at once.
- Animations are named too, and run at 30 keys per second. The game blends between them.
- A Hunter's movements are in a file of their own, `<id>-moves.glb`: the same skeleton and the clips, without a
  mesh. So a new movement does not store the 20 MB model again. `game/play/hunter_motion.h` blends them, from how
  fast and which way the Hunter goes, where they look and what happened to them.
- Hair and other shapes with holes use the glTF `MASK` alpha mode. They are drawn from both sides when marked
  two-sided, and otherwise from the front only. Hunters' other materials marked two-sided are drawn from both sides
  too, and so is all that the player holds in first person. Everything else is drawn from the front only, even when
  marked two-sided, because most tools mark every material.

### Choosing a Hunter

The screen for choosing a Hunter shows everyone listed in `content/characters/hunters.json`, in that order. To add one,
put their files next to it and add an entry. With a line in
`content/rewards/skins.json` players find them in a barrel, see [Levels and barrels](levels-and-barrels.md), and without one everybody has them. The screen needs no new code, and the build draws the portrait and the
picture of their gloves from the model.

| Field | Holds |
| :--- | :--- |
| `id`, `name`, `model` | The name in files, the name players see, and the model |
| `line` | Two or three words under the name, such as "Weathered lawman" |
| `about` | One or two sentences about them |
| `says` | Something they say, without quotation marks |
| `gloves` | What their own gloves are called. Without it, the screen shows none |

- **`<id>-show.glb`** is optional and holds only movements for this screen and for the main menu, on the bones of the
  model: `idle-<weapon>`, a calm stand that loops, `picked-<weapon>`, a greeting, and `check-<weapon>` and
  `loosen-<weapon>`, played in turn between two rounds of the idle. All of them end where the idle begins. Without the file they
  stand as `idle` in their model has them. A clip's extras may hold `faces`, a list of `name`, `start` and `end` in
  seconds, for the expressions that go with it.
- The portrait shows the first moment of `idle-mp5`, cut off at the chest and without the weapon.
- The weapon is held by the node `weapon` in that file. Make the file again when the model's skeleton changes.
- Gloves are the parts whose material is named `<id>-gloves`. The picture shows their backs with the fingers up, and as
  straight as they were modelled.
- The light comes from `content/ui/light/plaza-evening.hdr` and `game/render/stage.h`, and is the same for everyone.

### First-person weapons

A set is three models that the game joins as it loads, matching nodes by name. So any gloves fit any Hunter's arms
on any weapon, and one set of clips moves them all. `game/play/armory.h` does this.

| In `content/weapons/` | Holds |
| :--- | :--- |
| `<weapon>.glb` | The weapon, its clips, and the bones of both hands with nothing on them |
| `gloves/<gloves>.glb` | A pair of gloves on the same bones |
| `arms/<hunter>.glb` | A Hunter's forearms and sleeves on the same bones, with finished pictures inside |
| `carried/<weapon>.glb` | The weapon other players see: light, with the same sockets, at most 5,000 triangles. Two parts of a gun are shapes of their own: `feed`, the magazine or shell, and `action`, the bolt, slide, pump or handle. The Hunters' clips move them |
| `<weapon>-marks.jpg`, `-detail.png` | What the game paints the weapon from. Gloves have the same two. See [Painted surfaces](#painted-surfaces) |
| `patterns/<artwork>.png` | Artwork that finishes put on |
| `looks.json` | Every material, finish, pair of gloves and wear tier |

- The eye is at the origin, looking along -Z.
- The scene's extras hold `fov`, the view the weapon is posed for, in degrees from top to bottom. Without it the
  game uses 37.8, and a weapon posed for another view sits in the wrong place.
- Each moving part of the weapon is its own node, such as `magazine` or `bolt`.
- Clips are named `draw`, `fire`, `reload` and `inspect`. A node that a clip does not move goes back to its rest
  position.
- A clip's extras may hold `length` in seconds and `events`, a list of `time` and `name`, such as
  `magazine-out`. The game reports each one as it passes, for sounds and effects. After `ready` the player can
  fire again.
- `fire` may last longer than the time between shots. Each shot starts it again.
- Optional clips: `reload-empty` for a gun with no round left in it, and `fire-last` for a shot that leaves the gun
  open. Parts stay where `fire-last` leaves them, through every other clip, until the gun is loaded.
- A gun that loads shell by shell has `reload-start`, `reload` for one shell, `reload-end`, and `reload-end-empty` if
  it began empty. They follow each other without a blend, so each has to start exactly where the one before ends.
- The first moment of `inspect` is how the weapon is held when nothing happens. Every other clip begins and ends there, except those for running and sliding.
- `socket-sight`, `socket-muzzle` and `socket-grip` are empty nodes with +Z along the barrel and +Y up. Aiming brings
  `socket-sight` to the middle of the view, shots seem to leave from `socket-muzzle`, and the weapon sways around
  `socket-grip`. Empty cases come out of `socket-eject` when the clip says `eject`. `game/play/weapon_view` adds the sway, the steps and the aim, so no clip needs them.
  Running and sliding are clips again (`sprint`, `slide-down`, `slide`, `slide-up`). `game/play/carry` lays them under the clip that plays.
  A long gun may have `sprint-raised`, as long as `sprint`: then each sprint is one of the two, and `game/play/sprints.h` picks the same one that others see.
- `magazine-drop` in a reload clip is the moment when nothing holds the old magazine any more. From there the game lets
  a real one fall, with the speed and spin that the node `magazine` has in the next 0.03 seconds of the clip, and hides
  the nodes `magazine` and `rounds` until the event `pouch`, when the next one is in the hand. So the clip has to carry
  the beginning of the fall, for at least 0.1 seconds and without a jump. `rounds` is what can be seen in a magazine that
  is not empty. The reload clips in `<id>-moves.glb`, for everyone who looks on, say the same about the node `feed`.
- A gun may have faster reloads for a fight, `reload-fast`, `reload-rush` and `reload-race`, with the same endings as
  `reload`. The rules choose among them (`Actor::reload_style`), and `Weapon::fast_reloads` says how many there are. A gun without them plays the calm one.
- A gun with a selector (`Weapon::full_auto`) has the node `selector`, at rest on single shots, and the clips `to-auto`
  and `to-single`, 0.3 seconds long. The lever snaps over at 0.12 seconds, together with the sound `selector` in the
  gun's folder. No other clip moves it: the game holds it where it was put. `fire-auto` is an optional shorter `fire`.
- A second magazine, `spare` with `spare-rounds`, is seen only from the event `spare` until `swap`. At `swap` it has to
  be exactly where `magazine` is, which takes its place.
- In a match, `Hands::act()` turns what the rules decided into clips. Reload clips play 1.2 times as fast in the
  Final Frenzy.

### Weapons in the menus

- The Loadout draws the large weapon live, in the finish the player has on it, with `game/play/weapon_stage`. A new
  weapon or finish needs nothing for this.
- The sun, the lens and the light around are those of the weapons page, so a still picture can turn into the live one.
  The light around is `content/ui/light/plaza-day.hdr`: the page's `plaza-light.webp`, made by `art/weapons/plaza.py`,
  averaged down to 128 x 64.
- A closer look also shows the weapon in the player's own hands, with `game/play/hands_stage`. It uses the first-person model,
  arms, gloves and clips of a match, seen as on a screen as wide as the window. A new weapon needs nothing for this either.
- Inspecting works there by the rules of a match: one press plays `inspect`, a second one within 0.45 seconds `show`. The
  sounds are those of the match, from `game/audio/match_sounds`.
- Wherever a weapon is small, a still picture shows it: `content/ui/pictures/skins-<barrel>.webp` has the skins of each barrel, and
  `skins-plain.webp` the weapons without one. A new one needs `python game_pictures.py look-<weapon>--<look>` in `art/weapons`.

### Simpler versions

Export only the full shape. As a model loads, the game makes up to three lighter versions of each part for far
away, and up to three more for shadows, by merging points. They share the full shape's points, so they bend with
the same bones and expressions. The game measures how far off each one is and uses it only where that is under 0.6
of a pixel, or one dot of a shadow. The rule is the same for a living Prop, a decoy and a loose object.

Many small islands in the texture layout leave less to merge, because a point on the border of an island can only
move along it. To compare a view with and without simpler versions, add `--full-shapes`.

### What the loader refuses

It checks every number in a file and gives a reason when it says no. The common ones are pictures kept
outside the file, mirrored nodes (apply the scale before exporting), more than four bones on a vertex, and
occlusion kept in a different picture from roughness and metalness.

Tangents may be left out. The loader works them out in the way that baking tools expect (MikkTSpace).

### Trying a file

These work before a model has a place in the game:

```bash
"build/platforms/macos/A Fistful of Props.app/Contents/MacOS/A Fistful of Props" --hands weapon.glb
```

```bash
"build/platforms/macos/A Fistful of Props.app/Contents/MacOS/A Fistful of Props" --hunter hunter.glb
```

`--hands` puts a weapon in your hands: click to fire, R to reload, F to inspect. `--hunter` stands any model in
the plaza and plays its first animation. Add `--expression smile=1` to see a face. Add
`--screenshot out.png --clip reload --clip-time 1.0` to save a picture of one moment instead of opening
the window.

`--weapon ak-47` puts a finished weapon in your hands. Add `--finish krakens-toll`, `--gloves maestro-gloves`,
`--wear 0.1`, `--pattern 137` and `--hunter-is nonna` to choose how it looks and who holds it.

`--map village` opens a map, and `--props 1` puts loose objects in its spots, different for each number. To try
files that are not in `content/` yet, add `--content FOLDER`, laid out like `content/`.

### Nothing may give a living Prop away

A living Prop, a decoy and a loose object of the same kind must look identical. Any effect meant to
make Props stand out applies to all three or to none. The rim light is for Hunters only: no Prop,
decoy or loose object ever gets one.

## Maps

A map is a folder in `content/maps/`: `village`, `workshop`, `harbor`, `kitchen`, `gulch`, `baths`, `layover` or `lido`.

- **`map.glb`** holds everything players cannot move, in pieces of 8 metres or less, so the game can skip what is
  out of view. Pieces that look the same should share one mesh. It has no bones, no expressions and no collision
  shapes. Until it exists, the game draws the solids from `map.json` in plain colours, so a layout can be walked
  before its art is made. Grass uses a material named `Grass`. Its pieces have their origin at the height of the
  ground, because the game bends each blade by how far above that it is. Cloth that hangs loose is in pieces of its
  own with a vertex attribute `_SLACK`: how many metres of it hang free of what holds it at each point, up to 2, and
  0 where it is tied. The game moves it along its normals. Below 0 is cloth against a wall, whose normals point away
  from that wall and which never moves the other way. Cloth has no simpler versions, so keep it light. A cogwheel
  has a node of its own at its axle, and an animation that turns that node once round. The game plays it for ever.
  Nothing a player can stand on may turn, because it would not carry them.
- **`map.json`** holds everything else, and is all the match server reads. Distances are in metres, angles in
  degrees, north is -Z, and `turn` is a rotation as x, y, z, w.

| Field | Holds |
| :--- | :--- |
| `format` | 1 |
| `id`, `name` | The folder's name, and the name players see |
| `bounds` | `lo` and `hi`. Everything happens inside this box |
| `sunHeading` | Clockwise from north |
| `huntSeconds` | Optional: how long a hunt lasts here. Without it the rules say, which is 210 |
| `sky` | Optional: colours of its own for the sky as the screen shows them, `top`, `low` and `haze` (at the horizon). Without it, the blue sky that the maps share |
| `solids` | What players bump into: `shape` (`box`, `cylinder`, `capsule` or `hull`), `size`, for a hull its `corners` (x, y, z of each, one after the other, from the middle of its base), `at` (the centre of its base), `turn`, `material`, and `seeThrough` for railings, glass and anything not drawn, which bullets pass. `art/maps/build.py` makes them follow the finished art |
| `grounds` | Optional. Uneven ground: heights on a grid of squares, what each square is made of (a space is a hole), and `ceiling` for one that is seen from below. It holds from one side only, so a cave can have its own ground and ceiling below the land. Made by `art/maps/terrain.py` |
| `lamps` | Up to 32: `at`, `radius`, `colour` such as `#ffb45e`, `strength` (1 is a wall lantern), `flicker` |
| `spots` | Where loose objects may stand: `at`, `yaw`, and `tiers`, such as `[1, 2]` for large and medium |
| `spawns` | `hunters` and `props`, at least 6 each: `at`, `yaw` |
| `zones` | Places that sound different: `name`, `sound` ([one of these](audio.md#places)), `lo`, `hi`. The first that fits wins |
| `water` | Optional. Boxes of water deep enough to swim in: `lo`, `hi`. At most 6 are drawn. They may overlap. The bottom and the sides are solids of their own |
| `sounds` | Optional. Things that are heard all the time: `sound`, which is `fountain`, `gears` or `lantern`, and `at` |
| `reflection` | Optional. `at` is where the picture that shiny things reflect is taken, and `lo` and `hi` the open space around it. Without it, the middle of the map |

Materials are `stone`, `wood`, `metal`, `ceramic`, `glass`, `fabric`, `rubber`, `plaster`, `water`, `flesh`, `snow` and `ice`. They
decide how a bullet hit looks and what a landing raises. A puddle is a very thin `water` solid, and whatever lands or
moves in it splashes.

### Small loose things

Apples, coins and leaves that scatter when somebody runs past or shoots. They are only for the eye. Every player's
machine moves its own, the server knows nothing about them, and they never stop a step or a shot.
`game/play/clutter` moves them. A map without a `clutter.json` has none.

`content/clutter/clutter.json` lists the kinds:

| Field | Holds |
| :--- | :--- |
| `id`, `model` | A name, and the `.glb` next to this file |
| `shape` | `ball`, `box` or `cylinder`. A ball with three different sizes rolls like a lemon |
| `size` | Width, height and depth in metres. A handle may stick out |
| `grams`, `material` | How hard it is to push, how it bounces and how it sounds |
| `flutters` | Optional. `true` for leaves and paper, which fall slowly and rise in the wake of a runner |

`content/maps/<map>/clutter.json` lists the `things`, at most 200: `id`, `at` (the centre of its base) and either `yaw`
or `turn`. Place them at rest, and keep them 60 cm from every spot for a loose object. Things in a stack are separate
entries.

The old magazines that Hunters let go of fall among them, with the same physics. `game/play/magazines` makes one from the
parts `magazine` and `rounds` of each gun. Up to 48 lie there until the round is over, and then the oldest makes room.
They sink in water, bounce less on wood and cloth, and a runner's foot sends one a little way now and then.

What is new on screen makes no stir: things that lie where it stands are beside it from the first moment on. That is
the same for a living Prop, a decoy and a loose object, so they give nobody away. A Prop that waits sways a little,
and that moves nothing either.

## Textures

| Map | Channels | Colour space |
| :--- | :--- | :--- |
| Base colour | RGB, plus alpha if needed | sRGB |
| Surface | R occlusion, G roughness, B metalness (the glTF layout) | Linear |
| Normal | OpenGL direction (+Y up), as glTF requires | Linear |

Store pictures in the file as PNG or JPEG. The Mac build compresses each one once for the GPU, and does only new
or changed ones after that. On disk each is packed once more with LZFSE, which loses nothing and halves it. It is
unpacked while it loads. A file opened with `--hunter` or `--hands` from outside `content/` skips this, so it
takes four times the memory.

The originals stay in the repo's models and are 446 MB of them. `tools/players_copy.py` makes the copy of the app for
players, where 80 bytes stand in for each: what its compressed copy and the map's light are named after. The game reads
both kinds.

Paint no lighting into base colour. Keep it between about 0.04 and 0.85 so bounced light behaves.

### Painted surfaces

Weapons and gloves come without colours. When one is loaded, the game paints it from the bare material, the finish,
how worn it is and its pattern number. So a skin works in every condition, with no pictures stored
for each. Which weapon a skin is for is a rule of the game, in `game/progress/skins.cpp`. The rules are in `game/render/paint.h`, and the review page in `art/weapons/page/finish.js` follows the
same ones: change both together.

| Picture | Channels, all linear |
| :--- | :--- |
| Marks, weapon | R occlusion, G edges that hands rub, B creases that hold dirt |
| Marks, gloves | R and G the same, B the number of the area. Never blend it between texels, and store it as PNG |
| Detail | R and G the slope of engraving, pins and seams, B how deep they are |

A weapon says which area each point belongs to in a vertex attribute, `_ZONE`, a number into `weaponZones` in
`looks.json`.

On the Mac, `metal/finish_painter` does the painting: everything in the scene while it loads, and one finish at a time in
the background when `Scene::repainted` says that a look changed during a match. `metal/scene_images` decides what is
painted or read from a file, and in which size. The clear coat follows the smooth shape and not the fine relief, as
varnish does.

A painted picture reaches the renderer as an `ImageFile` with a `painting` and no `file`. Three in a row share one
painting: colour, surface and normal. Their channels are listed at `Painted` in `paint.h`.

### Cloth and leather

Threads and leather grain are far finer than a Hunter's pictures, so they are drawn on top of those. `content/fabrics/fabrics.jpg`
holds a close-up of each fabric that repeats, most of them from scans of the real thing. The build compresses them, like the
pictures of models. For each sheet of clothes one small
picture says which fabric is where, which way its threads run and how strong they are. A material names it in its `extras`:
`"fabric": {"index": <texture>}`. It holds numbers, so it stays a PNG and is never compressed or blended.

In a Hunter's `sheets.py` a painter names its fabric, such as `cloth="linen"`, or several with masks:
`cloth=[("linen", 1.0), ("leather", mask), (None, button)]`. Where the next one covers more than half, it wins. Threads run up,
or along a long piece that does not stand; `Piece(..., grain=(x, y, z))` says otherwise. Leave threads and grain out of the
colour and height of such a piece, or they show twice. The list is in `art/fabrics/fabrics.py`, and `art/fabrics/make.py`
makes the close-ups. The same is drawn by `metal/shaders/fabric.h` in the game, `art/fabrics/page.js` on review pages and
`art/fabrics/draw.py` in Blender, so `tools/pose.py` shows it. Change all three together.

## Materials

Materials use glTF's standard surface plus its official extensions, so they preview correctly in
browser viewers as well as in the game.

| Look in the spec | How it is stored |
| :--- | :--- |
| Wood, stone, plaster, painted surfaces | Standard metallic-roughness |
| Brushed brass, iron, steel | Metalness 1 plus `KHR_materials_anisotropy` |
| Glazed ceramic, glossy paint, candy coat | `KHR_materials_clearcoat` |
| Pearlescent finishes | `KHR_materials_iridescence` (loads, but is not drawn yet) |
| Velvet, burlap, felt | `KHR_materials_sheen` |
| Glass and liquids | `KHR_materials_transmission`, `_ior`, `_volume` |
| Lamps, forge, glowing liquid | `emissive` plus `KHR_materials_emissive_strength` |
| Skin | Extra field `subsurface`: RGB colour and a radius in millimetres |
| Wet stone | Extra field `wetness`: 0 to 1, darkens and smooths the surface |

## Lighting to preview under

The art book was approved on 24 December 2026, and its stage light is the reference. The game's copy of
those numbers is in `game/render/look.cpp`, one set for each phase of a match: Hiding, Active Hunt and
Final Frenzy. The `mac_light` test draws the same plain shapes in the game and fails if a colour lit by
the sun or sky drifts from the art book.

The sky a player sees has its own colours, separate from the light the sky casts. Haze at the horizon matches
the art book's backdrop. The stage has
no visible sky, so the blues above it come from the spec.
