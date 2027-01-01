# Content (shared, game-ready)

What the app actually loads. Files here are exported from [`art/`](../art/) and are the same on
every platform.

| Folder | Holds |
| :--- | :--- |
| `characters/` | Hunters: models, textures, animations |
| `props/<map>/` | Props by map: `village`, `workshop`, `harbor`, `kitchen`, `gulch`, `baths`, `layover`, `lido` |
| `weapons/` | Weapons with their animations, gloves, Hunters' arms, and `looks.json` with every finish |
| `rewards/` | `skins.json`, the list of every skin and pair of gloves a player can have |
| `materials/` | The shared material library used by all of the above |
| `maps/` | Map layouts, lighting and sound zones |
| `ui/` | Menu and HUD art, fonts, icons |
| `audio/` | Sound effects, whistles and music, with `sounds.json` as the list |

Create a folder when its first file lands. Conventions for all models: glTF 2.0 binary (`.glb`),
metres, +Y up, one model per file, origin at the centre of the base so an object sits flat on
the floor. Textures use the glTF metallic-roughness layout.
