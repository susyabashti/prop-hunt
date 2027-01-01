# Pictures the interface shows

Weapons, weapon finishes, gloves and maps. They are renders of the project's own
models and scenes. The maps are from the approved
[menu and match screens](https://claude.ai/artifact/JuBdiM7xqkWygUjtF5xpF1). `python game_pictures.py` in
`art/weapons` draws the weapons, finishes and gloves from the finished models. Run it again when one changes, and
put the sizes it prints into `game/ui/catalogue.cpp`.

| Files | What they show |
| --- | --- |
| `pair-<id>.webp` | A pair of gloves on their own |
| `pair-own-<hunter>.webp` | The pair a Hunter wears when the player has not picked one |
| `hands-<hunter>-<id>.webp` | A pair around a weapon, with this Hunter's arms. `own` stands for their own pair. The arms and the stock are cut off at the bottom and right edges |

The last two kinds exist for every Hunter named in `kPicturedHunters` in `game/ui/catalogue.cpp`, and the game only loads
those of the chosen Hunter. For any other Hunter, the menus show a smaller picture of the own pair that the build draws.

`skins-<barrel>.webp` has the skins of one barrel, each on its weapon, and `skins-plain.webp` the weapons without one.
`skin-sheets.json` says which picture is where, and the game reads it. `game_pictures.py` writes both, from
[`content/rewards/skins.json`](../../rewards/skins.json). A skin that changes its barrel moves to the other sheet. They are for tiles,
and wherever a weapon is small. The large weapon in the Loadout is drawn live, and its still picture only shows until the live one is there.

Pictures of the Props are not kept here. The build draws them from the finished models in
`content/props`, so they always match what players see in a match. `platforms/macos/form_pictures`
does this. The portraits and gloves of the Hunters are drawn in the same way, by the app itself.

There is no picture of what lies behind the menus: the game draws a corner of the village live, with the chosen Hunter
in it (`game/play/menu_scene.h`).

`level-badges.webp` has the badges of the forty levels, eight in a row, `level-1.webp` to `level-40.webp` the same ones large, for the moment a level is reached, and `barrel.webp` the barrel of the logo.
`barrels.webp` has every barrel of [`content/rewards/barrels.json`](../../rewards/barrels.json), four in a row and in that order. [`art/barrels`](../../../art/barrels/) makes it.
`barrel-badges.webp` has the badges for having had everything in one, in the same places. The place of a mixed barrel is empty.
`earned-badges.webp` has the twelve for great rounds, `weapon-badges.webp` the twenty for the levels of the weapons, and
`year-badges-2027.webp` the badge of that year, once for each kind of stone.
`smoke-film.webp` is the cloud of a new disguise on that barrel, white, 30 pictures for each second, and a small one for lists. [`tools/smoke_film.cpp`](../../../tools/smoke_film.cpp) draws it with the game's own smoke.
`prop-gifts.webp` has the things that can fly out of a decoy, and the barrel that tries them out, `barrel-spin.webp` that barrel once around its axis. `level-seat.webp` is what the badge of a new level is locked into, `light.webp` the light around it. [`art/badges`](../../../art/badges/) makes them all.

`posters.webp` has the paper of the wanted posters, a portrait of each Prop on them and the stamp. [`art/posters`](../../../art/posters/) makes it.

`logo.webp` is the logo on the main menu. `python make.py` in [`art/logo`](../../../art/logo/) makes it.

`hunter-place.jpg` is the square behind the Hunter who is being chosen, and `hunter-place-soft.jpg` the same place out of
focus. The light on the Hunter, in `content/ui/light`, belongs to that place.

Names follow the ids in `game/sim/prop_table.inc`, `game/sim/weapons.cpp` and `game/ui/catalogue.cpp`,
which also lists every file.
