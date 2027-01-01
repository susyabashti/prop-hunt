# The page "Items"

Everything a player can own on one page: each weapon with its own skins, gloves, Hunters, rewards for Props and badges. It can be
searched, filtered by type, weapon and rarity, and sorted. New skins are approved on it, and the answers are kept with the page in
the collection `reviews`, under the id of the skin.

| File | Does |
| :--- | :--- |
| `../../tools/item_list.cpp` | Writes `items.json` out of the game's own tables, so the page shows what the game does |
| `page/` | The page. `ASKED` in `items.js` lists the skins that still need a yes |
| `stills.mjs` | Draws every weapon in each of its skins, with the code of `art/weapons/page` |
| `hunters/` | Pictures of the Hunters, cut from the renders they were approved with |
| `planned.json` | The five rarities and the barrels that are proposed but not in the game yet. Delete it, and `as_planned` in `assemble.py`, once the game has them |
| `assemble.py` | Puts all of it together in `build/`: see the top of the file |

After a change to the skins, their rarity or how they are earned: build the game, run `assemble.py`, and publish `items.json` and
the new pictures again. A new skin needs `--stills`, and a place in `ASKED`.
