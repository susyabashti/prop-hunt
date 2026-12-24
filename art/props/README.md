# Props

All 57 props from section 5 of the [game design document](../../docs/spec/game-design-document.md), and the
setting of each map. Everything is written as code and built with Blender's Python module, so a prop
can be changed, rebuilt and compared like any other source file.

| Path | Holds |
| :--- | :--- |
| `village.py`, `workshop.py`, `harbor.py` | 19 props each, with their HP, hit shape, sound and description |
| `settings/` | The plaza, the attic and the pier that the props stand in |
| `kit/shapes.py`, `kit/bits.py` | Bevelled building blocks: planks, turned shapes, tubes, rope, cloth, leaves |
| `kit/materials.py` | The material library. Names and colours follow the approved foundations |
| `kit/export.py`, `bake.py` | Bakes each prop to one texture set and writes the game-ready model |
| `review/` | The review page where the props are approved, and the code of its live 3D viewer |

The look of all 57 props was approved on 24 December 2026. The models that the game loads are in
[`content/props/<map>/`](../../content/props/), with a `props.json` beside them that lists each prop's HP,
size, hit shape and sound.

## Rebuild a prop

```sh
python3.13 -m venv .venv && . .venv/bin/activate
pip install bpy==5.3.1 pillow

python art/props/bake.py wine-barrel          # one prop
python art/props/bake.py village --jobs 4     # one map
```

A large prop takes two to five minutes on one processor core and a small one takes about one minute. Each
prop's shape and colours are repeatable, because its name is the seed for its random numbers.

## Rules each prop keeps

- One mesh, one material and one texture set. Glass, liquid and glowing parts are separate meshes, because
  the game draws them with their own shaders.
- Triangles: 12,000 for Large, 8,000 for Medium and 5,000 for Tiny. Textures: 2048 px for Large and 1024 px
  for the others.
- A mesh named `collision` in the same file is the simple shape that bullets test against.
- Real bevels on every outline, and no light painted into the colours.
- A living Prop, its decoys and the ordinary object all use this one model and material.

## Rebuild the review page

```sh
cd art/props/review && npm install && cd -
page=/tmp/props-page

python art/props/review/pack.py content/props $page
node art/props/review/optimise.mjs content/props/village $page/models
node art/props/review/pictures.mjs $page village
python art/props/settings/render.py plaza --props content/props --out $page/img
python art/props/review/pack.py content/props $page
```

Repeat the three middle lines for `workshop` with `attic` and for `harbor` with `pier`. The page folder can
then be opened through any local web server. The map pictures take about ten minutes for each map without
a graphics card.
