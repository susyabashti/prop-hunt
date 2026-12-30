# A Fistful of Props

A multiplayer prop hunt game. Hunters stalk sunlit miniature dioramas with beautifully
finished weapons, and Props hide in plain sight as wine barrels, brass bells and wheels of
cheese. Matches are 4v4 to 6v6.

> **Not open source. All rights reserved.** You may look at this project and try it privately on your own
> computer. You may not use it commercially, change it, share it, or take any part of it, code or art, into
> another project. The [license](LICENSE) has the exact terms.

The game is being built first as a native macOS app for Apple silicon. Other platforms come
later and must look and play the same, so everything that decides how the game looks and
behaves is shared, and only a thin layer is written per platform.

## Where things live

| Folder | What goes in it | Shared by every platform? |
| :--- | :--- | :--- |
| [`docs/`](docs/) | The spec, the decisions behind the project, and how it is built | Yes |
| [`game/`](game/) | Game code: rules, movement, networking, rendering logic | Yes |
| [`content/`](content/) | Game-ready content the app loads: maps, props, characters, weapons, audio, UI | Yes |
| [`platforms/`](platforms/) | The app shell for each platform. Today that is `platforms/macos` | No |
| [`services/`](services/) | What runs on our servers: the [lobby service](services/lobby/) that brings friends into a match | Yes |
| [`art/`](art/) | Source art and the design system: the editable originals behind `content/` | Yes |
| [`tools/`](tools/) | Scripts that build, convert, check and measure | Yes |

The rule that keeps future platforms cheap: if a player could notice a change in how the
game looks or plays, it belongs in `game/` or `content/`, never in `platforms/`.

## Build and run

Needs a Mac with Apple silicon, macOS 26 or later, Xcode with the Metal toolchain, CMake and Ninja.
The first build downloads two
libraries, Jolt Physics and netcode, at fixed versions. There are no other dependencies.

```bash
cmake -S . -B build -G Ninja && cmake --build build
```

```bash
open "build/platforms/macos/A Fistful of Props.app"
```

Click the window to look around and press Esc to let go of the mouse. Move with WASD or the arrow
keys, sprint with Shift, jump with Space. Game controllers work too. The title bar shows the frame
rate. This is a placeholder scene that proves the lighting and speed, not the final art.

| To | Run |
| :--- | :--- |
| Run the tests | `ctest --test-dir build` |
| Measure frame times | `tools/benchmark.sh` |
| Run a match server | `build/platforms/server/prop-server` |
| Watch bots play each other, for balance | `build/game/bot_matches 4 4 0.5` |

## Start here

- [Game design document](docs/spec/game-design-document.md): what we are building.
- [Docs index](docs/README.md): everything else that is written down.
- [Contributing](CONTRIBUTING.md): branches, worktrees, checks on pull requests, file naming and size limits.

## License

Copyright (c) 2026 Eran Mazur. All rights reserved. See the [license](LICENSE). Libraries, fonts and recordings
made by others keep [their own licenses](content/licences/licences.json).
