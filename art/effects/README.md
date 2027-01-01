# Effects

The page where smoke, flashes, debris, splashes and grass are approved. It does not imitate the game: it runs the
game's own code, so what is approved there is what the game draws.

Smoke is the exception since December 2026. The page still shows the first smoke, as it was last published. The game's
smoke is now a cloud with depth (`game/play/smoke.h` and `game/render/cloud.h`), which the page cannot draw. Look at it
with `--effects-pictures` on a Mac. If you build the page again, form changes, pops and bangs have no smoke there.

| File | Holds |
| :--- | :--- |
| `build.sh` | Builds `page/engine.json` from `game/play/effects`, `game/play/pieces`, `game/render/sprites.h` and `game/render/grass.h` |
| `bridge.cpp` | What the page can ask of that code |
| `models.mjs` | Packs the approved props and weapons for the page |
| `pictures.mjs` | Stills of any moment of any effect, to look at a change without opening the page |
| `smoke_film.py` | Packs the cloud that the Loadout shows, from what `tools/smoke_film.cpp` draws with the game's own smoke |
| `page/` | The page. `shows.js` stages each effect, `stage.js` draws them, `app.js` is everything around the picture |

```bash
pip install ziglang
art/effects/build.sh                 # after every change to the shared code, then publish the page again
```

The page also shows five weapons (`ak-47`, `desert-eagle`, `m4a1-s`, `mp5` and `remington-870`). Those models still
wait for their own approval, so they are not in the repo. `node art/effects/models.mjs art/effects/page/models FILE.glb ...`
makes them from the weapons' own files. The page needs them only to be published again as a whole.

## Changing an effect

How an effect **moves** is in `game/play/effects.cpp`, and which pieces a Prop breaks into in `game/play/pieces.cpp`.
How the air in large smoke **moves** is in `game/play/smoke.cpp`, and how smoke **looks** in `game/render/cloud.h`.
How a square of flame, water or anything else **looks** is in `game/render/sprites.h`. That file and `game/render/grass.h` are
compiled as C++, as Metal and as the page's shader language, so use only words that all three have.

The Mac draws the same moments with `--effects-pictures FOLDER`, staged in `game/play/effects_stage.cpp`. Compare
those with the page after a change to either renderer.

## Rules that keep Props hidden

- A living Prop, a decoy and an ordinary object get exactly the same effects.
- Dust and splashes follow from what moves on screen, never from what the match reports.
- The warm rim of a hit is the only edge light a Prop ever gets.
