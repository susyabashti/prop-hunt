# Wanted posters

Old paper with a nail in it, and the game's own Props in ink, like the engravings of the time. All of it is drawn from
the finished models with Blender's Cycles.

| File | What it is |
| --- | --- |
| `paper.py` | Four sheets of paper with the heading and the frame: three small ones and the big one |
| `portraits.py` | The Props: each is drawn with the light from one side, and then turned into lines that swell where it is dark |
| `pack.py` | The stamp, and all of it in one picture for the game |
| `rye.ttf` | The letters of the heading and the stamp: Rye by Sorkin Type, under the SIL Open Font License in `rye-license.txt` |

```sh
pip install bpy==5.3.1 pillow scipy
python paper.py out            # About a minute for each, and a few seconds for most portraits.
python portraits.py out
python pack.py out             # Writes content/ui/pictures/posters.webp.
```

A new poster needs a Prop in `WANTED` in `portraits.py`, in the order of the table in `game/progress/posters.cpp`.
