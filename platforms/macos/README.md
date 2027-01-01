# macOS (Apple silicon)

The native macOS app: AppKit for the window and menus, Metal for drawing. arm64 only, no wrapper.

| Folder | Holds |
| :--- | :--- |
| `app/` | Window, menu bar, keyboard, mouse and controller input, controller vibration, and the command-line modes below |
| `metal/` | The renderer and its shaders |
| `audio/` | Hands the sound that `game/audio` mixes to the Mac |
| `online/` | Sends requests to our servers over HTTPS |
| `form_pictures/` | Draws the menus' picture of every Prop from its model, during the build. Takes about 10 seconds, and only runs again when a model or the program changes |

The app needs macOS 26 or later. It has only been run on macOS 27.2 on an M3 Max.

## Graphics settings

What they mean is in `game/render/detail.h`, `display.h` and `motion.h`, so other platforms can do the same.

| Setting | What it does | Where it cannot |
| :--- | :--- | :--- |
| Quality | High is the approved look. Balanced and Ultra change how fine shadows, corners, smoke, far shapes and slanted surfaces are. Automatic is High, and Balanced only when the graphics chip falls behind even with fewer pixels | |
| Frame rate | Leaves out frames, evenly, on a display that is faster | A display that is slower shows what it can |
| Upscaling | Draws fewer pixels, and MetalFX makes them as many as the screen has. Quality does so only when the graphics chip falls behind, Speed always | Without MetalFX a sharp curve through the pixels does it |
| In-between frames | MetalFX makes every other frame from the two next to it. Only in matches. Aim follows a little later, about two frames | The settings page says so, and nothing changes |
| HDR | Sun, lamps, sparks and glints go up to four times brighter than white. Everything else stays exactly as it was | On a display that cannot go brighter it changes nothing, and the settings page says so |
| Motion blur | Streaks along the way things moved, as in a camera whose shutter is open for 1/120 of a second. Your own weapon stays sharp | |

## Command-line modes

The program is inside the app at `Contents/MacOS/A Fistful of Props`. Whatever needs no window stays out of the Dock.
The tests that need one open it behind what is on the screen, and only `--display-test` in front.

| Option | What it does |
| :--- | :--- |
| `--screenshot out.png` | Draws one picture without a window. Add `--at 0..1` for the place along the camera tour and `--size 1920x1200` |
| `--seconds 5` | With `--screenshot film.png`, films that long: 30 pictures for each second, `film-0000.jpg` and on |
| `--passer wine-barrel --way 0,0,6,4,0,6` | With `--map`, puts a Prop at the first of these points. In a film it runs along the others after a second, and brushes the cloth it passes |
| `--benchmark` | Times the camera tour without a window, or one turn on the spot with `--from-point`. Add `--report out.json`. `tools/benchmark.sh` wraps this |
| `--display-test 8` | Runs the tour in a real window for 8 seconds and reports late frames. The window must stay visible |
| `--input-test` | Sends key, mouse and resize events through the window, walks through the menus and checks the result |
| `--opening first` | Starts with all of the studio's film and the game's own logo, as after an install or an update. `later` shows only its end, as on every other launch, and `none` leaves it out. With `--screen main --seconds 9` and `--screenshot`, films the start of the game: the first two as a player sees them, `--rate 60` for as many pictures a second |
| `--opening-test` | Starts the game in a window with the film, silently, and checks that the menu comes and works. `--opening-test skip` presses a key in the middle |
| `--play-test` | Clicks through the menus into a real match, moves about as a Prop and leaves again, in real time. The sound and the voice that reads the menus run too, but only silence reaches the speakers |
| `--match-pictures folder --side prop` | Plays a fixed round without a window and saves pictures of it, as a `hunter` or a `prop`. Add `--no-hud` to leave out the interface, `--quick` to skip most of the frames in between, `--frames 5184,6560` for more pictures at these frames, and `--hunter-is nonna`, `--gloves id`, `--finish id` or `--wear 0.4` to dress for it |
| `--match-film folder --moves slide` | Films one Hunter who runs and slides, without a window: 30 pictures for each second. `--moves` can also be `run`, `slide-shoot`, `slide-jump`, `slide-crouch`, `slide-kneel`, `crouch`, `crouch-walk`, `swim` on the map `baths`, `reload`, `reload-fast`, `reload-rush`, each of these with `-empty` at the end, or `reload-look`, which looks down at the old magazine from `eyes`. `inspect` turns the weapon over and `show` opens it up. `--from` says where it is filmed from: `side`, `front`, `behind`, `still` or the Hunter's own `eyes`. `--sprint low` or `raised` keeps to one of the two ways to run with a long weapon. Choose with `--map`, `--weapon ak-47`, `--hunter-is`, `--gloves` and `--finish` |
| `--match-film folder --moves caught` | Films how a Hunter finds you, the replay of it and the last catch of the round, without a window: 30 pictures for each second. `--seed` picks another match, and `--map`, `--hunter-is`, `--gloves` and `--finish` work as above |
| `--match-benchmark --side prop` | Times that round, and each part of it. It says which frames are the slowest 1 in 100 and which steps took longer in them, lists the frames a player would notice, and which other programs used the graphics chip meanwhile: one long piece of their work holds up a frame of ours, so repeat a run that they were in |
| `--effects-pictures folder` | Saves a few moments of every effect: smoke, debris, splashes and the rest. With `--film form-change` it saves that scene alone, 60 pictures for each second |
| `--effects-benchmark` | Times the effects at their busiest, lists the slowest moments, and fails if they are over their budget. `--without clouds`, `puffs`, `marks` or `sparks` leaves those out, to see what they cost |
| `--hunters-check` | Draws the screen for choosing a Hunter with each of them on it, and checks that they are there. Add `--screenshots folder` to keep the pictures |
| `--skins-check` | The same for the closer look in the Loadout: every weapon in each of its skins, and in the player's hands |
| `--weapon ak-47 --finish emerald` | Puts a finished weapon in your hands, in the window or with `--screenshot`. `--gloves`, `--wear`, `--pattern` and `--hunter-is` choose the rest |
| `--lobby-service http://127.0.0.1:8080` | In the window, friends meet through this lobby service. Without it, through the one the build was given with `-DPH_LOBBY_SERVICE=`, or on the same network if there is none |
| `--all-skins` | In the window, lets you use every skin and Hunter, not only those you have earned. What you have earned stays as it is |
| `--quality ultra`, `--scale 0.67`, `--motion-blur` | With `--screenshot`, `--benchmark`, `--match-pictures` or `--match-benchmark`, draws as those graphics settings do. The quality is `balanced`, `high` or `ultra`, and the scale from 0.25 to 1. The approved look, `high` at full size, is what you get without them |
| `--every-pixel` | With `--screen`, draws the place behind the menus in full even where a screen shows it only blurred. The game draws fewer pixels there |
| `--menus-check` | Chooses other Hunters and weapons as the menus do and checks that each of them arrives behind the menus, also after one that cannot be drawn |
| `--memory-check` | Goes from the menus into a match and back twice, then loads another Hunter next to the one on show. Lists how much memory the game takes on the way, and fails if it is over the budget. `--map`, `--size`, `--quality`, `--scale`, `--motion-blur` and `--frames-between` choose what is measured |
| `--settings-check` | Draws the plaza with each of the graphics settings and checks that they do what they say, and that the world behind blurred menus looks the same with fewer pixels. It names what this graphics chip cannot do. Add `--screenshots folder` to keep the pictures |
| `--shader-check` | Builds every shader as the app does when it starts, and draws nothing |
| `--light-check` | Draws plain shapes at each time of day and compares their colours with the approved art book |
| `--load budget` | Uses the dense version of the scene with any of the above |
| `--phase hunt` | Uses the light of one phase: `hiding`, `hunt` or `frenzy` |
| `--screen lobby` | With `--screenshot`, draws one menu or in-match screen over the picture. `all` draws every screen into a folder, and `--hunter-is nonna` chooses who you are. `--weapon ak-47 --finish emerald` gives that weapon that finish, and opens Skins there. With `--benchmark`, times one, and with `--seconds 14`, films it, both with the place behind the menus. `--keys 1:H,2.5:F,2.7:F` says which keys a player presses in the film, and when. With `--benchmark`, those before 0 come before it measures. Without either, opens the window there |
| `--text-size 2`, `--solid`, `--controller` | With `--screen`, uses the largest text, panels that are not see-through, or controller hints |
| `--light-card` | With `--screenshot`, draws the plain shapes used by `--light-check` |
| `--from hunt --after 1.5` | With `--screenshot` and `--phase`, draws the change of light part way through |

In the window, the View menu switches between the three lights with Command 1, 2 and 3, and View > Screens
jumps to any screen of the interface.

Set `MTL_DEBUG_LAYER=1` to have Metal check every call.
