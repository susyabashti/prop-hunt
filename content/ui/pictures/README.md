# Pictures the interface shows

Weapons, weapon finishes and maps. They are renders of the project's own models and scenes. The maps
are copied from the approved [menu and match screens](https://claude.ai/artifact/JuBdiM7xqkWygUjtF5xpF1).
`python game_pictures.py` in `art/weapons` draws the weapons and finishes from the finished models. Run it
again when one changes, and put the sizes it prints into `game/ui/catalogue.cpp`.

They stand in until the game can draw its real models inside the menus. When it can, delete them and
fill the same slots with drawn models (`UiRenderer::set_picture`).

Pictures of the 57 Props are not kept here. The build draws them from the finished models in
`content/props`, so they always match what players see in a match. `platforms/macos/form_pictures`
does this. The portraits and gloves of the Hunters are drawn in the same way, by the app itself.

`hunter-place.jpg` is the square behind the Hunter who is being chosen, and `hunter-place-soft.jpg` the same place out of
focus. The light on the Hunter, in `content/ui/light`, belongs to that place.

Names follow the ids in `game/sim/prop_table.inc` and `game/sim/weapons.cpp`.
`game/ui/catalogue.cpp` lists every file.
