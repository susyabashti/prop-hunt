# Tools

Scripts that build, convert, check and measure. Each one explains itself with `--help`.

`pictures.sh` draws pictures of the game without a window: the usual ones, or a list of your own.

`frame_cost.cpp` plays a whole match without drawing it and times the processor's work in every frame. It lists the
slowest frames and how often each asks for memory. The number after `shown` stands for everything a player would have
seen, so it must be the same before and after a change that only makes the game faster. For example:
`build/game/frame_cost village prop 3`.

`players_copy.py` makes the copy of the Mac app that players get, from a finished build. It has everything inside and leaves
out what no player's Mac would read, above all the original pictures in the models. For example:
`tools/players_copy.py "build/platforms/macos/A Fistful of Props.app" build/players`. It also gives the copy's id, which a
server with `-copies` has to know: see [Accounts](../docs/architecture/accounts.md).

`ui_atlas/` runs during the build. It packs the letters and icons of the interface into one file.
