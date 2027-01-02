# Barrels

The barrel of the [logo](../logo/) in other colours and with an emblem on it, once for each entry of
[`content/rewards/barrels.json`](../../content/rewards/barrels.json). The look was approved on 2027-01-01.

| File | What it is |
| --- | --- |
| `paint.json` | The colours of each, by its id: dark, middle and light for the hat, the wood and the bands |
| `emblems/<id>.svg` | What is painted on its front. `node emblems.cjs` turns them into pictures |
| `parts.png` | Which part of `art/badges/barrel.png` is hat, wood or band |
| `make.py` | Paints them all: `content/ui/pictures/barrels.webp` |

For a new one, add its colours and its emblem, then run both. Each should be known by its colours alone, in a list where it is
40 points wide, and no two should have the same hat.
