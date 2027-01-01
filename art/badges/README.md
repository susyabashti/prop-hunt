# Badges

Forty badges, one for each level: a sheriff's star that grows from plain iron to gold, in eight ranks of five. They are
modelled and drawn with Blender's Cycles. So are twenty horseshoes for the levels of the weapons, twelve badges for great
rounds, one for each series of barrels, and the badge of the year with five kinds of stones.

| File | What it is |
| --- | --- |
| `kit.py` | Metal, enamel and gem parts, and the light |
| `levels.py` | The forty badges |
| `mastery.py` | The twenty for weapons |
| `earned.py` | The twelve for great rounds. Some hold a weapon from `content/weapons` |
| `series.py` | One for each barrel of `content/rewards/barrels.json`, by its id. A mixed barrel has none |
| `year.py` | The badge of the year |
| `gifts.py` | The things that can fly out of a decoy, from `content/clutter`, and the barrel that tries them out |
| `seat.py` | The steel and brass that the badge of a new level is locked into |
| `light.py` | The light and the embers around it. Run by itself, it needs only numpy, scipy and pillow |
| `barrel.png` | The barrel from the [logo](../logo/), for the rewards screens |

```sh
pip install bpy==5.3.1 pillow
python run.py levels 800 96 out $(seq 1 40)   # Size, samples and folder. 800 is what the reveal of a new level needs.
python run.py mastery 360 96 out $(seq 1 20)
python run.py earned 440 96 out quick-draw posse bullseye close-shave old-school last-second bounty ghost last-standing nerves close-call fox
python run.py series 640 96 out deep market night gold
python run.py year 960 128 out 2027-1 2027-2 2027-3 2027-4 2027-5   # About a minute each.
python run.py seat 1000 96 out seat collar
python run.py gifts 640 96 out lemon button gull-feather toy-block small-cog apple marble seashell gold-leaf pencil cork clay-cup vine-leaf wood-shaving tin-mug gold-coin barrel
python run.py gifts 400 48 out $(seq -f barrel@%g 0 15)   # The barrel once around.
python pack.py out                            # Whatever is complete goes to content/ui/pictures.
```

The menus show a badge as small as 48 points, so look at a new one at that size too.
