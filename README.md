# A Fistful of Props

A multiplayer prop hunt game. Hunters stalk sunlit miniature dioramas with beautifully
finished weapons, and Props hide in plain sight as wine barrels, brass bells and wheels of
cheese. Matches are 4v4 to 6v6.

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
| [`art/`](art/) | Source art and the design system: the editable originals behind `content/` | Yes |
| [`tools/`](tools/) | Scripts that build, convert, check and measure | Yes |

The rule that keeps future platforms cheap: if a player could notice a change in how the
game looks or plays, it belongs in `game/` or `content/`, never in `platforms/`.

## Start here

- [Game design document](docs/spec/game-design-document.md): what we are building.
- [Docs index](docs/README.md): everything else that is written down.
- [Contributing](CONTRIBUTING.md): branches, worktrees, file naming and size limits.
