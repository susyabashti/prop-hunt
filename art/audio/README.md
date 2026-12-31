# Sounds and music

Everything the player hears, written as code: recordings that anyone may use, cut, layered and shaped in
Python. Change a line and render again. No sound is edited by hand. They were all
approved by ear on 25 December 2026, except for the slides and everything a weapon does, which came later.

| Path | Holds |
| :--- | :--- |
| `whistles.py` | The six whistles that all maps share |
| `guns.py` | The shots: how they are put together from recordings of real ones, and their echo |
| `handling.py` | Magazines, bolts, pumps and triggers, each with the moment it lands |
| `weapons.py` | Cases, near misses, the karambit and the mallet |
| `struck.py` | Everything that is hit or breaks, for each material |
| `impacts.py`, `movement.py`, `actions.py` | What a Hunter hears when a shot hits a Prop, steps and moving Props, decoys, flashes and the clock |
| `slides.py` | A Hunter slides: going down, scraping along and getting up, on every kind of ground |
| `breathing.py` | A Hunter out of breath, one breath at a time |
| `interface.py`, `places.py`, `music.py` | Menus, the sound of each place, and the score |
| `signature.py` | The game's seven notes, the big theme built on them, and the celebration of a new level. Its hits are the ones in `game/ui/level_up.cpp` |
| `players.py` | Who plays the music: every instrument by its short name |
| `kit/` | Filters, echo and levels, struck materials, the small orchestra, and where recordings come from |
| `review/` | The page where the sounds are approved |

## Make them

```sh
pip install numpy scipy            # and ffmpeg
python3 art/audio/build.py                  # all of them into content/audio, about three minutes
python3 art/audio/build.py weapons/ak-47    # only what starts with this name
```

The first run downloads the recordings, about 4 GB. The same code always makes the same samples.

## Rules

- **Only recordings that may be published and sold: public domain or CC BY.** This repo is public and the game will
  be sold. `kit/sources.py` names every library with its licence and a fixed version, and the build writes them to
  [`content/audio/CREDITS.md`](../../content/audio/). `made.json` says which recordings each sound was made from.
  A library under CC BY also needs an entry in `content/licences/licences.json`, which the game's Credits page shows.
- **Weapons are recordings of real weapons, and nothing else.** No tones or noise are added to a shot. Compare a change
  with real recordings, and listen to it in the game: `shooting_range` (in `tools`) writes what a player hears.
- **All whistles are equally loud**, so that no Prop is easier to find than another.
- **No music in a match whistles.** Players listen for whistles.
- **A match runs at 120 beats a minute.** One second is two beats, and 15 bars are the 30 seconds of the
  Hiding phase and of the Final Frenzy.
- **The mix is part of the sound.** `loud` in `@sound` is how loud it is up close. `game/audio` does the
  distance, the walls and the echo, so sounds in the world are dry.
