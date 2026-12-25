# Effects

The page where smoke, flashes, debris, splashes and grass are approved. It does not imitate the game: it runs the
game's own code, so what is approved there is what the game draws.

| File | Holds |
| :--- | :--- |
| `build.sh` | Builds `page/engine.json` from `game/play/effects`, `game/play/pieces`, `game/render/sprites.h` and `game/render/grass.h` |
| `bridge.cpp` | What the page can ask of that code |
| `models.mjs` | Packs the approved props and weapons for the page |
| `pictures.mjs` | Stills of any moment of any effect, to look at a change without opening the page |
| `page/` | The page. `shows.js` stages each effect, `stage.js` draws them, `app.js` is everything around the picture |

```bash
pip install ziglang
art/effects/build.sh                 # after every change to the shared code, then publish the page again
```

## Changing an effect

How an effect **moves** is in `game/play/effects.cpp`, and which pieces a Prop breaks into in `game/play/pieces.cpp`.
How a square of smoke, flame or water **looks** is in `game/render/sprites.h`. That file and `game/render/grass.h` are
compiled as C++, as Metal and as the page's shader language, so use only words that all three have.

The Mac draws the same moments with `--effects-pictures FOLDER`, staged in `game/play/effects_stage.cpp`. Compare
those with the page after a change to either renderer.

## Rules that keep Props hidden

- A living Prop, a decoy and an ordinary object get exactly the same effects.
- Dust and splashes follow from what moves on screen, never from what the match reports.
- The warm rim of a hit is the only edge light a Prop ever gets.
