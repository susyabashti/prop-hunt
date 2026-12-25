# macOS (Apple silicon)

The native macOS app: AppKit for the window and menus, Metal for drawing. arm64 only, no wrapper.

| Folder | Holds |
| :--- | :--- |
| `app/` | Window, menu bar, keyboard, mouse and controller input, controller vibration, and the command-line modes below |
| `metal/` | The renderer and its shaders |
| `audio/` | Hands the sound that `game/audio` mixes to the Mac |
| `form_pictures/` | Draws the menus' picture of every Prop from its model, during the build. Takes about 10 seconds, and only runs again when a model or the program changes |

The app needs macOS 26 or later. It has only been run on macOS 27.2 on an M3 Max.

## Command-line modes

The program is inside the app at `Contents/MacOS/A Fistful of Props`.

| Option | What it does |
| :--- | :--- |
| `--screenshot out.png` | Draws one picture without a window. Add `--at 0..1` for the place along the camera tour and `--size 1920x1200` |
| `--benchmark` | Times the camera tour without a window. Add `--report out.json`. `tools/benchmark.sh` wraps this |
| `--display-test 8` | Runs the tour in a real window for 8 seconds and reports late frames. The window must stay visible |
| `--input-test` | Sends key, mouse and resize events through the window, walks through the menus and checks the result |
| `--play-test` | Clicks through the menus into a real match, moves about as a Prop and leaves again, in real time. The sound runs too, but only silence reaches the speakers |
| `--match-pictures folder --side prop` | Plays a fixed round without a window and saves pictures of it, as a `hunter` or a `prop`. Add `--no-hud` to leave out the interface, `--quick` to skip most of the frames in between, and `--hunter-is nonna`, `--gloves id`, `--finish id` or `--wear 0.4` to dress for it |
| `--match-film folder --moves slide` | Films one Hunter who runs and slides, without a window: 30 pictures for each second. `--moves` can also be `run`, `slide-shoot` or `slide-jump`, and `--from` where it is filmed from: `side`, `front`, `behind`, `still` or the Hunter's own `eyes`. `--sprint low` or `raised` keeps to one of the two ways to run with a long weapon. Choose with `--map`, `--weapon ak-47`, `--hunter-is`, `--gloves` and `--finish` |
| `--match-benchmark --side prop` | Times that round |
| `--effects-pictures folder` | Saves a few moments of every effect: smoke, debris, splashes and the rest |
| `--effects-benchmark` | Times the effects at their busiest, and fails if they are over their budget |
| `--hunters-check` | Draws the screen for choosing a Hunter with each of them on it, and checks that they are there. Add `--screenshots folder` to keep the pictures |
| `--weapon ak-47 --finish ruby` | Puts a finished weapon in your hands, in the window or with `--screenshot`. `--gloves`, `--wear`, `--pattern` and `--hunter-is` choose the rest |
| `--shader-check` | Builds every shader as the app does when it starts, and draws nothing |
| `--light-check` | Draws plain shapes at each time of day and compares their colours with the approved art book |
| `--load budget` | Uses the dense version of the scene with any of the above |
| `--phase hunt` | Uses the light of one phase: `hiding`, `hunt` or `frenzy` |
| `--screen lobby` | With `--screenshot`, draws one menu or in-match screen over the picture. `all` draws every screen into a folder, and `--hunter-is nonna` chooses who you are. With `--benchmark`, times one. Without either, opens the window there |
| `--text-size 2`, `--solid`, `--controller` | With `--screen`, uses the largest text, panels that are not see-through, or controller hints |
| `--light-card` | With `--screenshot`, draws the plain shapes used by `--light-check` |
| `--from hunt --after 1.5` | With `--screenshot` and `--phase`, draws the change of light part way through |

In the window, the View menu switches between the three lights with Command 1, 2 and 3, and View > Screens
jumps to any screen of the interface.

Set `MTL_DEBUG_LAYER=1` to have Metal check every call.
