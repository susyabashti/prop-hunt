# Maps

A map begins as a layout in plain blocks. It is played and approved like that before any finished art is made. The
finished art is then generated from the same layout, so what is drawn and what is solid cannot drift apart.

| File | Holds |
| :--- | :--- |
| `<map>.py` | One map's layout: rooms, stairs, spots for objects, starting places, lamps, sounds and place names |
| `layout.py` | The parts every layout is made of, such as walls with openings, floors with holes, stairs and railings. `carve` cuts rooms and passages out of a solid block |
| `build.py` | Writes `content/maps/<map>/map.json`, the file the match rules read, with solids that follow the finished art. Refuses a stair where a Hunter would hit their head |
| `finish/` | Makes `content/maps/<map>/map.glb`, the finished art, from the layout |
| `review/` | The pages that show a map: `pack.py` for a layout, with its texts in `<map>.words.json`, and `pack_finished.py` for the finished art, with its texts, views and pictures in `<map>.finished.json` |

```bash
python3 art/maps/build.py village                               # after every change to the layout or the finished art: a minute or two
build/game/map_check village content                            # can anyone get stuck, get out, or see too far?
build/game/map_check village content --walks 20                 # the same, with more ways to look for places out of sight
build/game/surface_check village content --list                 # do bullets and players meet what is drawn?
build/game/bot_matches 6 4 0.5 village content                  # who wins?
python3 art/maps/review/pack.py village build /tmp/village-page # the page
```

## Finished art

```bash
python3 art/maps/finish/sheets.py SHEETS                          # the surfaces, once: slow, and needs Blender's bpy
python3 art/maps/finish/make.py village SHEETS                    # the model, after every change to the layout: seconds
python3 art/maps/finish/holes.py village                          # is everything drawn that a player can look at?
python3 art/maps/finish/doubles.py content/maps/village/map.glb   # do two surfaces lie in the same place? They tear one another apart
python3 art/maps/finish/preview.py village content/maps/village/map.glb OUT square tavern   # pictures, with bpy
python3 art/maps/review/pack_finished.py village content/maps/village/map.glb build OUT     # the page to walk through
```

| File in `finish/` | Holds |
| :--- | :--- |
| `sheets.py` | 21 surface sheets, photographed straight down from the approved materials: paving, masonry, planks, painted wood, sand, foliage and so on |
| `mesh.py`, `surfaces.py` | Making shapes that are laid out on those sheets, and the walls and floors, without the parts nobody can see |
| `parts.py` | What is built more than once: windows, doors, shutters, awnings, roofs, railings, furniture, plants |
| `builder.py` | The steps that are the same for every map |
| `fit.py` | Makes what is solid follow what is drawn, for `build.py` |
| `house.py` | What the workshop and the harbor share: panelled rooms, timber and rope railings, workbenches, rugs, lampshades |
| `plaza.py`, `attic.py`, `pier.py` | What only the village, the workshop and the harbor have: their colours, their own pieces, and what stands around them |

- A solid in the layout has a `part` name when `finish/` draws something other than a plain block for it. Whatever is
  drawn fills its solid: tables are draped and counters are closed, because the server hides what is behind a solid.
- What is solid follows the art by itself, see [below](#what-is-solid). Nothing has to be done for it in the layout.
- Furniture never quite fills its box, so walls and floors carry on behind and under it.
- Decoration never looks like an object of the round. No loose pots, crates or chairs that are only for show.
- The game leaves out the side of a face that nobody looks at, and for shadows it looks from the sun. A wall or roof that
  is only seen from inside still needs a plain outer side, or the sun shines through it. A test looks for such places.
- Pieces are 8 metres or less and use one material each. The village has 660 of them and 650,000 triangles, the workshop
  650 and 730,000, the harbor 800 and 760,000.
- What nobody in the map can see, such as the far slope of a roof, gets a plain sheet.
- GitHub refuses files over 50 MB, and `make.py` prints how big the model is.
- Grass is its own piece for each square, with the piece's origin at the height of its floor, and a material called
  `Grass`. The game sways it and bends it away from whoever walks through.
- Cloth that hangs free sways, and swings when someone goes past. Give `grid`, `face` or `put` its `slack` (see
  `Mesh.put`), and enough points to ripple. `make.py` keeps it in pieces of its own, called `... loose`. The page
  moves it with the game's own `game/render/cloth.h`.
- What turns, such as a cogwheel, is made inside `Maker.turning`, and gets a node and an animation of its own. `train` in
  `attic.py` sets wheels so that their teeth meet and stay together. Nothing a player can stand on may turn, because it
  would not carry them.
- Water, down to the smallest puddle, is a solid made of `water` in the layout, so that steps and shots splash. What a
  puddle looks like is drawn by `finish/puddles.py`: water fills the joints of the very stones that lie under it.

## What is solid

A layout says that a kettle is a box. If that box stayed in the game, bullets would leave their marks in the air around
the kettle, and a board that only the finished art has would let players jump into it. So `build.py` compares the layout
with the finished art and writes other solids (`finish/fit.py`):

- A solid with a `part` name that has air in it gives way to `hull` solids of the shape that is drawn. A hull is given by
  its corners and has no dents, so a cup becomes several of them. A box stays inside where one fits, because only boxes
  hide what is behind them on the server.
- Whatever sticks out of all solids by more than 7 cm gets hulls of its own.
- Left as they are: walls and floors without a `part` name, ramps and steps, and everything `seeThrough`. Cloth that
  sways, plants, glass, and things shorter than 28 cm or thinner than 7 cm can be shot and walked through.

`surface_check` then plays a Hunter who runs, jumps, crouches and shoots everywhere, and lists where a bullet stops in the
air, where one flies through something, and where the eyes get into something. It fails if that happens too often, and runs
with the other tests for every map in the list in `game/CMakeLists.txt`. `--near x,y,z,metres` looks at one place closely.

For a layout without finished art `build.py` keeps the plain blocks. `--plain` does that for any map.

## The kitchen

Everything in `kitchen.py` is ten times life size, so sizes come from real kitchens and a Hunter is 18 cm tall there.
Its art therefore has surfaces of its own, on which single threads and pores can be seen:

```sh
python3 art/maps/finish/kitchen_sheets.py SHEETS                  # steel, frost, wood, enamel, cloth: a minute, without Blender
python3 art/maps/finish/kitchen_prints.py SHEETS                  # everything printed or written, after the fonts and drawings of art/props/labels.py
```

| File in `finish/` | Holds |
| --- | --- |
| `scullery.py` | The room, what is inside its walls, the window, the slopes and the lamps |
| `scullery_fittings.py` | The fridge, the cupboards and the sink, the cooker and the larder |
| `scullery_things.py` | What stands about. Each thing fills the solid with its `part` name, and none looks like an object of the round |
| `scullery_kit.py` | What these share: prints, panelled fronts, mouldings, crumbs, ice, cloth |

Whites, such as enamel, paint and cloth, are drawn once and coloured in `WHITES` in `make.py`.
## Rules for a layout

- Metres, +Y up, north is -Z, and the middle of the map at ground level is the origin.
- Doors are at least 1.1 m wide and 2.2 m high. Main routes are at least 1.7 m wide.
- A lip under 0.32 m is walked over, a jump clears 0.95 m, and a slope of up to 50 degrees can be climbed.
- The hole above a stair starts 0.7 m from its foot under a 2.85 m ceiling. Slides are closed below and have rails, so
  that nobody gets caught at their sides.
- A map with a `map.json` is in the game. Leave that file out of the main branch until the layout is approved.
- The outer walls are at least 0.5 m thick, and the ground has no gaps.
- A wall not marked `seeThrough` hides what is behind it even on the server, so it must be drawn solid.
- Every shop and yard has at least two ways out.
- Aim for 300 to 380 objects in a round. More objects help the Props, and more than 400 has not been measured.
- Hunters should win 45 to 55 of 100 rounds between bots of skill 0.5.

## The Wild West town

`gulch.py` is a tribute to de_westwood. Three things in it are not in the other maps: a hunt that lasts longer
(`hunt_seconds`), a sky of its own (`sky`), and houses of thin boards, whose finest edges stay sharp to save triangles
(`fine` in `finish/builder.py`).

```sh
python3 art/maps/finish/town_sheets.py SHEETS                     # painted boards, barn wood, dirt, red rock, canvas, signs: seconds, without Blender
```

| File in `finish/` | Holds |
| --- | --- |
| `town.py` | The colours of every house, doors, boardwalks, roofs, furniture, rocks, and the desert around the town |
| `town_rooms.py` | What hangs on walls and beams, the shelves, the telegraph line and the birds |
| `town_sheets.py` | The surfaces, and every sign and poster. The words are ours, the fonts are in `art/maps/fonts` |

## The Rivals' Baths

`baths.py` is our own swimming bath of two clubs, half blue and half red. It is the map with real water. `m.water(lo, hi)`
in a layout fills a box of the map: everybody floats, swims and dives in it (`game/sim/swim.h`), and the game draws it by
itself (`game/render/water.h`), so the finished model has none. Boxes may lie half inside each other. Leave the bottom and
the sides as solids. Water no deeper than a hand is a thin solid of `water`, as in the fountain of the village.

```sh
python3 art/maps/finish/baths_sheets.py SHEETS                    # glazed brick, pool tiles, floors, wallpaper, tiled pictures, signs: seconds, without Blender
```

| File in `finish/` | Holds |
| --- | --- |
| `bathhouse.py` | The bands of coloured brick, doors, arches, the pool, the slide, the iron roof, all furniture, signs, and the town around the baths |
| `baths_sheets.py` | The surfaces, and every sign, poster and tiled picture. The words are ours, the fonts are in `art/maps/fonts` |

Bands of brick are cut in whole courses of `ROW` (4/54 m). Keep heights at multiples of it.

## Frozen Layover

`layover.py` is an original map: an airliner that lies across a frozen river. New in it is uneven ground (`terrain.py`), with
caves below it that have a ground and a ceiling of their own.

```sh
python3 art/maps/finish/glacier_sheets.py SHEETS                   # snow, ice, rock, the plane's metal, seats: about a minute, without Blender
python3 art/maps/finish/glacier_prints.py SHEETS                   # everything the airline and the station have printed: seconds
```

| File in `finish/` | Holds |
| --- | --- |
| `glacier.py` | Puts the parts together and names what covers each surface |
| `glacier_land.py` | Snow, rock and ice over the uneven ground, caves, the waterfall, firs and the mountains. The model follows the ground people walk on, and gets rough only where nobody can stand |
| `airliner.py` | The plane inside and out: round skin over the flat solids, engines, wings, seats, cockpit, bar |
| `observatory.py` | The weather station, its cellar, the snow tunnel, the camp and the radio mast |
| `glacier_sheets.py`, `glacier_prints.py` | The surfaces, and the pictures of Halfway Airways. Name, emblem and words are ours |

## Coral Lido

`lido.py` is an original map: an open-air pool of the 1930s by the sea, emptied for cleaning, with a mint side for bathers and a
coral side for guests.

```sh
python3 art/maps/finish/seaside_sheets.py SHEETS                   # plaster, tiles, mosaic, terrazzo, parquet, signs and posters, without Blender
```

| File in `finish/` | Holds |
| --- | --- |
| `seaside.py` | What covers each surface, doors, windows, rails, the pool, the beach under water, signs, and the town and palms around it |
| `seaside_things.py` | All furniture, tents, sunshades, plants, the letters on the roof, and what makes each room a place of its own |
| `seaside_sheets.py` | The surfaces, and every sign, poster and tiled picture. The words are ours, the font is in `art/maps/fonts` |

The model holds no water where one can swim: the game draws the sea. `preview.py` puts a stand-in there.
