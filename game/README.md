# Game code (shared)

Code that runs on every platform: match rules, player and prop movement, weapons, networking,
animation, the menus and in-match screens, and the parts of rendering that decide how the game looks.

| Folder | Holds |
| :--- | :--- |
| `core/`, `assets/` | Maths, small helpers, and reading models |
| `sim/` | The rules: maps, movement, weapons, forms, bots |
| `net/` | Online play |
| `play/` | A match as the app sees it: `session.h` runs one, `hud_state.h` is what the screen shows |
| `scene/`, `anim/`, `render/` | What is in the picture, how it moves and how it is lit |
| `audio/` | What the player hears, down to the last sample. `game_audio.h` is the way in |
| `input/` | Keys, mouse and controller turned into what the player wants to do, and key changes |
| `ui/` | Every menu and in-match screen |

## The interface

`ui/interface.h` is the way in. Each frame it is given two states to show, `ui/menu_state.h` and
`play/hud_state.h`, and gives back a list of shapes to draw and a list of `Request`s, such as "find a
match". It never changes the match itself. `ui/sample_match.h` is a pretend match that fills both
states, for trying the screens and for taking pictures of them.

Sizes are those of the approved designs in `art/screens`, drawn for a 1440 by 900 window and scaled
to fit. `ui/theme.h` has the colours and `ui/ui.h` the buttons, sliders and other shared parts.

Behind the menus is a corner of the village, cut out of the whole map by `play/menu_scene.h` and drawn live. The chosen
Hunter stands in it with their main weapon, at ease (`play/at_ease.h`). The large Hunter on the screen for choosing one is a small scene of its own. `play/hunter_stage.h` poses them,
`render/stage.h` lights them, and `ui/hunter_show.h` loads whoever is wanted and fades between them. A platform only
draws that scene into the picture `kHunterOnShow`, once a frame.

Nothing in here may include an operating system header or call a platform API directly.
