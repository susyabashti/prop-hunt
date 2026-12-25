# 0003: Mix the sound ourselves

**Status:** decided, December 2026. Settles the open row in [0001](0001-engine.md), which named
miniaudio and Steam Audio.

## What we decided

The game works out every sample itself, in `game/audio`. A platform only opens its sound output and asks
`GameAudio::render()` for the next samples. Sounds are Ogg Vorbis files, read with
[stb_vorbis](https://github.com/nothings/stb) (one file, public domain).

## Why

Hearing decides matches here: a Hunter finds a whistling Prop by ear, through walls. So every platform
has to give the same answer, and the answer has to be one we can test.

| | Our own mixer | miniaudio | Steam Audio | Apple's spatial audio |
| :--- | :--- | :--- | :--- | :--- |
| Sounds the same everywhere | Yes | Yes | Yes | No, Apple only |
| Walls | Asks the map the match already uses | We would write it | Its own copy of the map and its own ray tracer | Simple, set by hand |
| Room echo | One small design for each place | We would write it | Worked out from the map, at a cost | A few presets |
| Tested without a sound card | Yes, in `game/tests/audio_tests.cpp` | Partly | Partly | No |
| Adds | About 2,000 lines of ours | One large file | A library to ship for each platform | Nothing |

What miniaudio would give us is mainly the output for each platform, which is about 60 lines on a Mac.

## What this means

- One simple model of a head stands in for everybody's. It has the delay between the ears, the shadow of
  the head, and a hint of the shape of the ear. It tells left from right very well, and front from back
  and above from below less well than a measured head would.
- The rooms are designed by ear and by the spec, not worked out from the shape of the map.

## What would change our minds

Players who cannot tell whether a whistle is upstairs or downstairs, after we have tuned what we have.
Then a measured set of heads would replace `hear()` in `game/audio/hearing.cpp`, and nothing else.
