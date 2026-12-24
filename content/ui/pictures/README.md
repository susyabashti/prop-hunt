# Pictures the interface shows

Forms, weapons, weapon finishes and maps, copied from the approved
[menu and match screens](https://claude.ai/artifact/JuBdiM7xqkWygUjtF5xpF1). They are renders of the
project's own models and scenes.

They stand in until the game can draw its real models inside the menus. When it can, delete them and
fill the same slots with drawn models (`UiRenderer::set_picture`).

A form without a picture shows the Prop icon. Names follow the ids in `game/sim/prop_table.inc` and
`game/sim/weapons.cpp`. `game/ui/catalogue.cpp` lists every file.
