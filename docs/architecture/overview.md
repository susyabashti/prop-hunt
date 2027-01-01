# Architecture overview

## Layers

```mermaid
flowchart TB
    subgraph shared["game/ (shared by every platform)"]
        sim["sim: rules, movement, props, weapons"]
        net["net: prediction, snapshots, rewind"]
        scene["scene: what is in the world"]
        look["render: lighting settings, material maths"]
        sim --> scene
        net --> sim
        look --> scene
    end
    subgraph mac["platforms/macos/ (this platform only)"]
        app["app: window, menus, input"]
        metal["metal: draws the scene"]
        audio["audio output"]
    end
    server["dedicated server: sim + net, no graphics"]
    app --> sim
    scene --> metal
    look --> metal
    server --> net
```

The shared code never calls the operating system. The platform layer calls into it, passes in
input and time, and reads back a description of what to draw and play. The same shared code,
built without graphics or sound, is the match server.

**The test for where code goes:** if changing it could change how the game looks or plays, it is
shared.

## Folders

| Folder | Purpose | State |
| :--- | :--- | :--- |
| `game/core` | Maths, reading JSON | First version |
| `game/assets` | Loads finished models from `.glb` files | First version |
| `game/anim` | Plays and blends animations | First version |
| `game/sim` | The rules, movement, weapons and bots, advanced in fixed steps | Complete match |
| `game/play` | One player's side of a match: what the app starts, feeds and draws, and their weapon and hands | First version |
| `game/scene` | Meshes, materials, lights, and the greybox test scene | First version |
| `game/render` | Lighting settings, camera, and the material maths shared with the GPU | First version |
| `game/net` | Online play: server, player side, and what each player may know | First version |
| `game/audio` | [Which sounds play, where, and how they are mixed](audio.md) | First version |
| `platforms/common` | What every platform shares but has to call the operating system: sockets, invite codes | First version |
| `platforms/server` | `prop-server`, a match server without a screen | First version |
| `services/lobby` | Lets friends in different homes meet, and keeps the accounts: see [Online lobbies](online-lobbies.md) and [Accounts](accounts.md) | First version, not running anywhere yet |
| `platforms/macos/app` | Window, menus, keyboard, mouse and controller input | First version |
| `platforms/macos/metal` | Metal renderer and shaders | First version |
| `platforms/macos/audio` | Hands the mixed sound to the Mac, listens to the microphone, and reads the menus aloud | First version |

## Two clocks

- **The simulation** advances in fixed steps of 1/60 second. Rules, movement and hits only ever
  happen here, so the game plays the same at any frame rate and on any machine.
- **The display** draws as often as the screen refreshes, up to 120 times a second, and blends
  between the last two simulation steps. Looking around uses the newest mouse movement directly,
  so aiming never waits for a simulation step.

**The same input gives the same match on every system.** Three habits keep it that way: shared code uses
`sin`, `exp` and the like from `core/math.h` and never those of `std::`, which round differently from
system to system. The compiler may not fuse a multiplication and an addition into one step. And random
numbers are drawn one at a time, never as arguments of the same call. `ctest` prints a number for a match
between bots, which has to be the same everywhere.

## From the menus into a match

| Part | What it does |
| :--- | :--- |
| `game/ui/opening` | The studio's film at the start of the game: what it shows at each moment, how it waits for the game, and how a key skips it. `game/render/opening.h` paints its lake. See [art/opening](../../art/opening/) |
| `game/ui/match_flow` | Answers what the player asks for in the menus, runs the session, and fills in the two states the interface shows |
| `game/play/session` | One player's side of a match. The app hands it what the player did and reads back what to draw |
| `game/play/playback` | Shows a replay of a catch, a moment at a time. The session then answers for that Hunter instead of for you, so the scene and the sounds go on as usual |
| `game/play/guest_hands` | That Hunter's arms and gloves, put on the bones of your own hands |
| `game/play/match_scene` | Keeps a scene in step with the session: objects, Hunters, the weapon in hand, effects and light |
| `game/play/hunter_figures` | The Hunters in sight: who has which model, which weapon is in their hands, and where its shots leave |
| `game/play/painted_weapons` | The finishes on the weapons they carry, painted before anyone comes into sight |
| `game/play/clutter` | The small loose things that scatter: apples, coins, leaves. Only for the eye |
| `game/play/magazines` | The old magazines that Hunters let go of. They fall among the clutter and lie there until the round is over |
| `game/play/jolts` | What a player feels: how the camera shakes and what a controller's motors do. The middle of the picture never moves, so shots still go where the crosshair is |
| `game/play/aim_help` | Slows a controller's stick near small things. It treats every object alike, so it gives no Prop away |
| `game/play/hunter_motion` | How a Hunter moves: picks and blends the clips and keeps the feet on the ground |
| `platforms/common/network/services` | Opens a match to friends and reaches theirs, on the same network or through the [lobby service](online-lobbies.md) |
| `platforms/macos/app/match_world` | Makes the map's scene and renderer in the background, while the menus stay on screen |

Nobody has to play before their map is there. Until then the player counts as not ready, and the lobby
stays open.

**A new Hunter needs no code.** Put the model and `<id>-moves.glb` in `content/characters/`, and name the Hunter in
`hunters.json` there. A Hunter without movements is shown with stand-in shapes.

**There can be any number of Hunters and finishes, because only those of the round have their large pictures in
memory.** Every match loads the shapes of all Hunters, about 5 MB each, because anyone may join with any. A Hunter's
pictures take 40 MB, and those of a weapon 16 to 67 MB.

- A model that nobody will see for now rests: `rest_model()`. The renderer then needs only small versions of its
  pictures, and gets the large ones in the background when it wakes.
- Everyone who hunts in this round is awake, and between rounds everyone who hunts next. So they are ready before
  anybody sees them. The weapons in your own hands are awake while you hunt.
- `Scene::repainted` goes up when any of this changes. `Renderer::in_full()` says what has arrived.

## One frame

| Order | Pass | What it does | Where the look is defined |
| :--- | :--- | :--- | :--- |
| 1 | Bending | Works out this frame's shape for Hunters, gloved hands and faces that are about to be drawn | The model's bones and expressions |
| 2 | Sun shadows | Four cascades with edges that soften with distance. Shadows of everything at rest are kept, and only what moves is redrawn | `game/render` settings |
| 3 | Depth and normals | Surface positions at half size, for the next pass | |
| 4 | Ambient occlusion | Grounds every object, including locked Props | Settings |
| 5 | Sunlit air | God rays and depth haze, worked out on a coarse 3D grid | Settings |
| 6 | Smoke | Smoke and wide soft light, into a smaller picture. Left out when there is none | `game/render/cloud.h`, `game/render/sprites.h` |
| 7 | Main pass | Smoke that hides everything, then all surfaces, lit in one go with 4x anti-aliasing, then thinner smoke, sparks and splashes over them | Shared material maths, `game/render/sprites.h` |
| 8 | Motion | How far everything moved since the last picture. Only for motion blur, which follows here, and frames in between | `game/render/motion.h` |
| 9 | Bloom | Soft glow on bright glints and lamps | Settings |
| 10 | Tone mapping | ACES filmic curve, then the display | Shared maths, `game/render/display.h` |
| 11 | Enlarging, frames in between | Only when the player's settings, or a slow moment, ask for them. The interface goes on top afterwards, at full size | `game/render/detail.h` |

### Choices behind this order

- **One lit pass with 4x anti-aliasing, not deferred shading with temporal anti-aliasing.** The
  look rests on bevels catching thin highlights, and temporal methods smear exactly those when
  things move. Apple GPUs keep the extra samples in on-chip memory, so this costs little. It also
  lets skin, clearcoat, cloth and glass each use their own shading.
- **Bounced light is calculated by tracing rays, then stored.** A grid of points through the map
  records the light arriving there, including colour picked up from awnings and walls. Moving
  objects read from the same grid. The build calculates it once for every map and keeps it in
  `packed-light`, named after everything it depends on, so it is redone only when the map or its shaders
  change. A scene without a stored copy, such as the greybox, calculates it while loading. Other platforms can
  read the same files, even without ray tracing hardware. There is one saved version for each phase of
  a match (Hiding, Active Hunt, Final Frenzy), and a change of phase blends between them over about
  four seconds.
- **Rays can also be traced without hardware for it,** by ordinary shaders that look through a list of boxes
  (`game/render/ray_tree.h`). GitHub's Macs need this. It is far slower, so a build with `PH_RAY_TRACING` off follows
  fewer rays. Everywhere else the hardware does it, and none of this is in the app.
- **The sky lights surfaces with one set of colours and is drawn with another.** The approved shade is
  warm and bright, while the sky the player sees is blue. `game/render/look.cpp` holds both.
- **The picture brightens indoors, as eyes do.** How much depends on the stored light where the player stands, next to
  that of the open air at the same time of day, and not on what is on screen, so turning around never makes it pump.
  The open air keeps the approved look exactly. Two players in the same place see the same brightness, and no corner
  is ever pure black. `game/render/eye.cpp` holds the numbers.
- **Scenery beyond the map takes its light from the open sky.** Light is only stored where players can go.
- **Hanging cloth is a still thing that moves.** It leaves its stored light as it was, hanging straight down, but it is
  drawn with the moving things in every shadow, so that it never dips into the shadow of its own rest shape.
  `game/render/cloth.h` has the wind and the swing after someone went past, and `game/play/cloth_brushes` decides who
  brushes it: whatever moves on screen, never something that stands still, or cloth would point at a Prop.
- **Kept shadows cover a little more than the view.** Each one stays good until the camera has moved
  through that margin, and at most one is redrawn early in a frame, so the work is spread out. A prop that has lain
  still for a quarter of a second is drawn into them too. When something touches it, the maps that show it are
  corrected one per frame, nearest first.
- **Blocks of four pixels share what they find out about a soft shadow.** Each pixel looks at the shadow map in eight
  places, the four look in different ones, and then they compare. That gives smoother edges than the 16 looks each
  that it replaces, for less time. Where an edge really is sharp they keep their own answers.
- **Anything can fade out of the picture.** `Instance::fade` below 1 draws only part of an object, in a pattern of
  dots finer than a pixel. It is for things between the camera and a Prop. The object keeps its shadow.
- **Material maths uses 16-bit numbers** (`mediump`) wherever that cannot be seen. The shape of a highlight stays at
  32 bits.
- **Bending happens once a frame, before anything is drawn.** Shadows, depth and the main pass all read
  the same result, so a Hunter's shadow always matches the Hunter.
- **The player's own weapon and hands have their own field of view and their own depth range.** They are
  not stretched at the edges of the screen and never sink into a wall. They do not cast shadows yet.
- **Only Hunters get a rim light.** Props never do, because it would give them away. The one exception is the brief
  warm rim of a hit, which a living Prop, a decoy and an ordinary object all get in the same way.
- **Small smoke is flat squares that are shaded as balls.** Shared code moves them, sorts them and says how each one looks.
  The renderer only gathers the light on them and fades them where they meet something solid, using the depth from
  pass 3. Pieces that fall and bounce are ordinary objects.
- **Large smoke is a cloud of moving air, not a set of squares.** `game/play/smoke.cpp` works out the air around each
  burst on a grid of at most 40,000 cells, 60 times a second: it swells, rolls up at its edges, rises, and goes round
  walls. The next step is worked out ahead on another thread. If it is not ready in time it is waited for, so a cloud
  always looks the same. The renderer gets two small 3D pictures for each cloud, one with the smoke and how far the air
  has moved, and one with how much light gets there. `game/render/cloud.h` follows a ray through them, and a noise that
  moves along with the air adds the billows. Only Hunters and bullets stir a cloud. A Prop never does, because that would
  show where it runs.
- **Thick smoke saves work instead of costing it.** A bang close by covers every pixel many times over. That happens in
  a picture with fewer points, 2 to 8 times fewer across and down, the nearest smoke first. Where that picture hides
  everything, it goes into the main pass before all surfaces, and nothing behind it is drawn. That step has a cost
  of its own, so it is left out when it would hide less than a twentieth of the screen. `game/render/billow.h` sorts
  the sprites for this, so other platforms can do the same.
- **What stands in smoke keeps clean edges,** although the smoke has fewer points than the screen. The smaller picture
  also knows how far away its smoke is, and the depth test of the main pass cuts grass and outlines out of it at full
  size. Smoke behind something thin is worked out as if the thin thing were not there. Where most of the smoke is in
  front of it, the smoke covers it whole.
- **Muzzle flashes and bangs light everything near them for a few frames.** At most four at once, and those
  close together count as one. They stop at walls, or a bang would light the room next door and show who is there.
  The match casts 289 rays when one goes off, and the shaders look up which surfaces stop the light on its way to
  each place (`game/render/reach.h`). The edges of those shadows are soft, because there are so few rays. Objects,
  decoys and Props cast no shadows from them.
- **A shot looks the same in a dark room as in the open.** Where the picture brightens for a dim room, the fire, its
  sparks and its light on the walls are made darker by as much. A wall right in front of the muzzle gets no more light
  than the sun would give it. Otherwise each shot indoors would be a white screen. A bang may give six times as much,
  but no more than a shot for players who chose "Soften flashes".
- **Bullet marks are as large as real ones.** `game/play/effects.cpp` knows how wide each gun's bullet is, and how far
  each material breaks away around it. Blades and the mallet leave no hole.
- **Bullet marks lie on what is drawn.** What is solid follows the art within a few centimetres, and a mark behind the
  surface could not be seen. So `game/play/seen_surface.h` keeps the map's triangles, about 50 MB, and moves each mark
  along the shot to the surface that the shooter sees. Who hits what is still decided by the solids alone.
- **The graphics settings start from the approved look.** Quality High, all pixels and no motion blur give exactly the
  picture that was approved. With HDR on a display that can go brighter, only light more than about four times as
  strong as white gets brighter, such as the sun, lamps and sparks.
- **Slow moments cost sharpness, not smoothness.** `SteadyPicture` watches how long the graphics chip takes. When too
  many frames are late it draws fewer pixels, in small steps, and goes back when there is room again.
- **The world behind a blurred menu has a quarter of the pixels.** `Painter::least_blur` knows when nothing on the screen
  shows more than small blurred copies of it. Those are then made from a scene of half the width and height, and look the
  same. `--settings-check` compares them.
- **With frames in between, the game draws one picture ahead.** So each picture has two frames' time, and is ready when
  it has to be shown. The interface is drawn on every frame, and is never a mix of two.
- **Lamps are few and local.** At most 32. Each object carries a note of which lamps reach it, so a
  surface only pays for those. Lamps do not cast shadows yet.

## Keeping other platforms identical

1. Lighting numbers live in one shared settings file.
2. Material maths lives in one shared header that compiles both as C++ and as GPU code. Unit tests
   run it on the CPU.
3. Reference colours read from the approved art book are in `game/scene/light_card.h`. A platform draws
   the same shapes and must match them within a small tolerance. On the Mac this is the `mac_light` test.
   Reference images of whole scenes come later.

## What the greybox stands in for

The first scene is a placeholder village plaza with one example of each material family in the spec.
These parts are temporary and will be replaced:

| Today | Later |
| :--- | :--- |
| Shapes built in code (`game/scene/mesh_builder`) | Maps and models loaded from `content/` |
| Surface detail drawn by the shader | The pictures inside each model |
| Skin that wraps light past the shadow edge | The same idea, tuned to the approved characters |
| Glass that reflects but does not bend what is behind it | Refraction |
| Simple box collision in `game/sim/player` | Jolt Physics |
| Bounced light worked out at each launch | Worked out once and saved with the map |
