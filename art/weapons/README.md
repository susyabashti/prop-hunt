# Weapons and finishes

Sources for section 3 of the [game spec](../../docs/spec/game-design-document.md): seven weapons,
20 finishes in six families, and four wear tiers.

**Status:** waiting for approval on the
[Weapons and finishes](https://claude.ai/artifact/QkPWUuMhBAEFndALNQdnfP) page. Once approved, the
models and textures are exported to `content/weapons/`.

| File | What it is |
| :--- | :--- |
| `guns.py` | The seven weapons: MP5, M4A1-S, AK-47, Remington 870, Desert Eagle, karambit, workshop mallet |
| `kit.py` | The shapes they are built from: beveled plates, turned parts, soft bodies, blades |
| `build.py` | Makes the `.glb` models and bakes their masks |
| `patterns.py` | Draws the finish artwork as vector art |
| `plaza.py` | Renders the sunlit plaza used for reflections and the backdrop |
| `page/data.js` | The roster, materials, finishes and wear tiers, as plain data |
| `page/finish.js` | The finish painter: base material, then finish, then wear, in one shader pass |
| `page/` | The approval page |

## Rules

- Real weapons, recognisable at a glance, modelled from scratch. Never copy another game's
  models or skin artwork. All patterns here are original.
- Shorter and fatter than real life, grips 1.4 to 1.5 times real thickness, brass on every weapon.
- At most 60,000 triangles each. The M4A1-S is the heaviest at 59,456.
- Every surface belongs to a zone: body, furniture, magazine, grip, steel, dark or accent. A finish
  says which zones it covers, so any finish fits any weapon.

## How a finish works

Models carry no colour of their own. They carry a zone per vertex and a mask texture (red: ambient
occlusion, green: worn edges, blue: creases). `finish.js` paints the full texture set for one
weapon, finish, wear number and pattern number whenever that combination changes. After that it is
an ordinary clear-coated metal and paint surface. Two families also shift colour with viewing
angle when drawn: candy coat and pearlescent.

Moving parts are separate nodes (`bolt`, `magazine`, `slide`, `pump`, `trigger` and so on), and
`socket-*` nodes mark the grip, support hand, muzzle, ejection port and sight.

## Build it

Needs Python 3.13, node, and Playwright for the stills. Everything lands in `build/`, which git
ignores.

```bash
pip install -r requirements.txt
python patterns.py
python build.py                       # or name the weapons you changed
python plaza.py env build/plaza.hdr
python plaza.py backdrop build/plaza.png
python page/assemble.py --stills      # the finished page is in build/page
```

Serve `build/page` with any static server to open it. Approvals only save on the shared page.

## Licences

Lilita One is under the SIL Open Font License and Permanent Marker under Apache 2.0. Both licences
are in `fonts/`. three.js (MIT) is downloaded when the page is assembled.
