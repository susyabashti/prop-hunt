# Level badges

Forty badges, one for each level: a sheriff's star that grows from plain iron to gold, in eight ranks of five. They are
modelled and drawn with Blender's Cycles.

| File | What it is |
| --- | --- |
| `kit.py` | Metal, enamel and gem parts, and the light |
| `levels.py` | The forty badges |
| `barrel.png` | The barrel from the [logo](../logo/), for the rewards screens |

```sh
pip install bpy==5.3.1 pillow
python run.py levels 640 96 out $(seq 1 40)   # Size, samples and folder. A few seconds for each badge.
python pack.py out                            # level-badges.webp and barrel.webp, in content/ui/pictures
```

The menus show a badge as small as 48 points, so look at a new one at that size too.
