# macOS (Apple silicon)

The native macOS app: AppKit for the window and menus, Metal for drawing. arm64 only, no wrapper.

| Folder | Holds |
| :--- | :--- |
| `app/` | Window, menu bar, keyboard, mouse and controller input, and the command-line modes below |
| `metal/` | The renderer and its shaders |

The app needs macOS 26 or later. It has only been run on macOS 27.2 on an M3 Max.

## Command-line modes

The program is inside the app at `Contents/MacOS/A Fistful of Props`.

| Option | What it does |
| :--- | :--- |
| `--screenshot out.png` | Draws one picture without a window. Add `--at 0..1` for the place along the camera tour and `--size 1920x1200` |
| `--benchmark` | Times the camera tour without a window. Add `--report out.json`. `tools/benchmark.sh` wraps this |
| `--display-test 8` | Runs the tour in a real window for 8 seconds and reports late frames. The window must stay visible |
| `--input-test` | Sends key, mouse and resize events through the window and checks the result |
| `--load budget` | Uses the dense version of the scene with any of the above |

Set `MTL_DEBUG_LAYER=1` to have Metal check every call.
