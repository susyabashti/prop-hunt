# Hunters

The four Hunters, as realistic people with normal human proportions. Everything is written as code and built
with Blender's Python module, so a face, a seam or a boot can be changed, rebuilt and compared like any other
source file.

| Path | Holds |
| :--- | :--- |
| `hunters/<id>/body.py` | Who the person is: age, build, face, skin, eyes and hair |
| `hunters/<id>/clothes.py` | How each piece of clothing is cut and how it falls |
| `hunters/<id>/sheets.py` | The game pieces, and how each one is painted |
| `build.py` | Puts a Hunter together and writes the game file |
| `human.py`, `head.py`, `face.py`, `hair.py`, `skinpaint.py` | The person: body shape, head, teeth and expressions, hair, skin |
| `cloth.py`, `pbd.py`, `fit.py`, `shapes.py`, `sew.py` | The clothes: patterns, a small cloth solver, boots, hats and small parts |
| `stuff.py`, `tex.py`, `assemble.py` | Materials painted per texel, texture tools, panels and texture space |
| `skel.py`, `rig.py` | Skeleton, weights, standing pose, occlusion and export |
| `moves/` | Every movement: standing, steps, jumps, and what the hands do with each weapon |
| `tools/` | Look at a Hunter, check the game's rules, pack one for the art book |

| Hunter | State |
| :--- | :--- |
| The Marshal | Approved, in the game's content |
| Nonna | Approved, in the game's content |
| The Tinker | Approved, in the game's content |
| The Harbormaster | Approved, in the game's content |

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

## Movement

Movements are computed, not recorded. Steps come from how far a leg reaches at each speed, so feet do not
slide, and the hands take the grips and reloads of the first-person clips in [`content/weapons/`](../../content/weapons/),
so both views agree. After a change to a weapon's clips or to a Hunter's body, make the movements again:

```sh
python art/characters/moves/build.py build/characters/marshal.glb content/weapons content/characters/marshal-moves.glb
python art/characters/moves/build.py build/characters/marshal.glb content/weapons marshal-show.glb show   # for menus
```

| File | Holds |
| :--- | :--- |
| `<id>.glb` | The Hunter, with one clip: `idle`, how they stand when nothing happens. `build.py` adds it with `moves/idle.py` |
| `<id>-moves.glb` | The same skeleton with a `weapon` bone in the right hand, and all the clips of a match. No meshes |
| `<id>-show.glb` | For one Hunter up close: `idle`, `idle-<weapon>` and `picked-<weapon>`, a greeting that ends where the idle begins. Not in the repository |

The game blends the clips in `game/play/hunter_motion.cpp`, and the `motion` test measures the result: feet stay
on the ground, both hands stay on the weapon, and nothing jumps from one frame to the next. A clip that repeats
must end exactly where it begins.

## Rules each Hunter keeps

- At most 40,000 triangles, 128 bones, four bones for each point, and 2048 px textures.
- Metres, +Y up, facing +Z, feet on the floor at the origin.
- Gloves are a mesh and a material of their own, so glove skins can replace them.
- Seven expressions: blink, happy, angry, surprised, suspicious, laugh and talk. All rest at 0 unless a clip
  uses them.
- Hair is cut out by its alpha (`MASK`), and clothes are drawn on both sides.
- No light is painted into the colours. Shade in the folds is stored on its own, in the red channel of the
  `orm` picture, and never goes below about 0.3.

## Body data and credits

The people start from the MakeHuman base mesh, its shape targets and its game skeleton (MakeHuman Community,
MPFB2), and their expressions use the Face Units asset pack by Mika Suominen. Both are released under CC0 1.0.
They are read from the data folder of the `anny` package 0.6.2 on PyPI. That package's own code is not used
and nothing of it is stored here.
