# Maps

A map begins as a layout in plain blocks. It is played and approved like that before any finished art is made.

| File | Holds |
| :--- | :--- |
| `<map>.py` | One map's layout: rooms, stairs, spots for objects, starting places, lamps, sounds and place names |
| `layout.py` | The parts every layout is made of, such as walls with openings, floors with holes, stairs and railings |
| `build.py` | Writes `content/maps/<map>/map.json`, the file the match rules read |
| `review/` | The page that shows a layout: a model to turn, its floors, escape routes, and a walk at eye level |

```bash
python3 art/maps/build.py village                               # after every change to the layout
build/game/map_check village content                            # can anyone get stuck, get out, or see too far?
build/game/bot_matches 6 4 0.5 village content                  # who wins?
python3 art/maps/review/pack.py village build /tmp/village-page # the page
```

## Rules for a layout

- Metres, +Y up, north is -Z, and the middle of the map at ground level is the origin.
- Doors are at least 1.1 m wide and 2.2 m high. Main routes are at least 1.7 m wide.
- A lip under 0.32 m is walked over, a jump clears 0.95 m, and a slope of up to 50 degrees can be climbed.
- The outer walls are at least 0.5 m thick, and the ground has no gaps.
- A wall not marked `seeThrough` hides what is behind it even on the server, so it must be drawn solid.
- Every shop and yard has at least two ways out.
- Aim for 300 to 380 objects in a round. More objects help the Props, and more than 400 has not been measured.
- Hunters should win 45 to 55 of 100 rounds between bots of skill 0.5.
