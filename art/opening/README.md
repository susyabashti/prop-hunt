# The opening

What a player sees first: the film of the studio, **Gokui**. A stick ninja in a kasa storms across a misty lake, and the red
sash writes the studio's logo on the water, all but one stroke. The ninja leaps, comes down from above, and lands as the missing
stroke. Then the film opens onto the game. It takes the place of a loading screen: the game loads behind it, and the film waits
on the logo if it is not ready.

- **The first launch after an install or an update** plays all of it, 6.6 seconds, and then the game's own logo introduces itself
  before the main menu comes in, 1.8 seconds.
- **Every other launch** starts at the leap, 2.9 seconds.
- **Any key, click or controller button** skips it, as soon as the game is loaded.
- **Reduce motion** shows only the logo, fading in and out, in silence. **Soften flashes** leaves out the two moments in which all
  colours turn round. There are never more than those two, 1.5 seconds apart, because quicker flashes can hurt people.

Approved on 31 December 2026 as a film on a page. The game draws it anew at any size, from the time alone.

| Where | What |
| :--- | :--- |
| `pictures.py` | Makes `content/ui/opening/hills.webp` and `logo.webp`. `logo.json` holds the outlines from the studio's kit |
| `sound.py` | Makes `film.ogg` and `opens.ogg` there |
| [`game/ui/opening.h`](../../game/ui/opening.h) | What happens when, waiting, skipping |
| `game/ui/opening_film.cpp`, `film_pen.*` | The ninja, the effects and the camera, as triangles |
| [`game/render/opening.h`](../../game/render/opening.h) | The lake, the hills, the ink and the logo on the water, for the shaders of every platform |
| `game/ui/arrival.cpp` | The game's own logo afterwards. `art/logo/make.py` cuts it into its parts |
| `platforms/macos/app/opening_view.*`, `metal/opening_film.*` | Puts it on the screen of a Mac, on a thread of its own |

The logo and its three colours, ivory `#FFF5E1`, vermilion `#D83620` and ink `#151411`, belong to the studio's kit. The two
characters always stay together at their own proportions.

## The recordings

All are in the public domain (CC0 1.0). `sound.py` has the exact files. The wind and the drop of water are made by code, the drop
around a recording.

- Drums, claves, gong and bells: Versilian Community Sample Library, by Versilian Studios and contributors.
- Blades and swings: micro packs *Organic Wooshes* and *Kitchen Knives* by Ben Burnes (Abstraction).
- Water: *100 CC0 SFX* by rubberduck, from OpenGameArt.
- The sword: The Free Firearm Sound Library, by Ben Jaszczak, Brian Nelson, Kevin Heras and Matthew Nanney.
