# Sounds and music

Everything the player hears, written as code: recordings that anyone may use, cut, layered and shaped in
Python. Change a line and render again. No sound is edited by hand. They were all
approved by ear on 25 December 2026, except for the slides, which came later.

| Path | Holds |
| :--- | :--- |
| `whistles.py` | The six whistles that all maps share |
| `weapons.py` | Shots, reloads, cases and near misses |
| `impacts.py`, `movement.py`, `actions.py` | What bullets hit, steps and moving Props, decoys, flashes and the clock |
| `slides.py` | A Hunter slides: going down, scraping along and getting up, on every kind of ground |
| `interface.py`, `places.py`, `music.py` | Menus, the sound of each place, and the score |
| `kit/` | Filters, echo and levels, struck materials, the small orchestra, and where recordings come from |
| `review/` | The page where the sounds are approved |

## Make them

```sh
pip install numpy scipy            # and ffmpeg
python3 art/audio/build.py                  # all of them into content/audio, about three minutes
python3 art/audio/build.py weapons/ak-47    # only what starts with this name
```

The first run downloads the recordings. The same code always makes the same samples.

## Rules

- **Only recordings in the public domain.** This repo is public and the game will be sold. `kit/sources.py`
  names every library with its licence and a fixed version, and the build writes them to
  [`content/audio/CREDITS.md`](../../content/audio/). `made.json` says which recordings each sound was made from.
- **All whistles are equally loud**, so that no Prop is easier to find than another.
- **No music in a match whistles.** Players listen for whistles.
- **A match runs at 120 beats a minute.** One second is two beats, and 15 bars are the 30 seconds of the
  Hiding phase and of the Final Frenzy.
- **The mix is part of the sound.** `loud` in `@sound` is how loud it is up close. `game/audio` does the
  distance, the walls and the echo, so sounds in the world are dry.
