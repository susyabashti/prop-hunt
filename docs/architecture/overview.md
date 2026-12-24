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
| `game/core` | Maths and small utilities | First version |
| `game/sim` | The world, advanced in fixed steps | First version: walking and collision |
| `game/scene` | Meshes, materials, lights, and the greybox test scene | First version |
| `game/render` | Lighting settings, camera, and the material maths shared with the GPU | First version |
| `game/net` | Client and server networking | Designed, not started |
| `game/audio` | Which sounds play, where, and how they are filtered | Not started |
| `platforms/macos/app` | Window, menus, keyboard, mouse and controller input | First version |
| `platforms/macos/metal` | Metal renderer and shaders | First version |

## Two clocks

- **The simulation** advances in fixed steps of 1/60 second. Rules, movement and hits only ever
  happen here, so the game plays the same at any frame rate and on any machine.
- **The display** draws as often as the screen refreshes, up to 120 times a second, and blends
  between the last two simulation steps. Looking around uses the newest mouse movement directly,
  so aiming never waits for a simulation step.

## One frame

| Order | Pass | What it does | Where the look is defined |
| :--- | :--- | :--- | :--- |
| 1 | Sun shadows | Four cascades with soft edges | `game/render` settings |
| 2 | Depth and normals | Surface positions for the next two passes | |
| 3 | Ambient occlusion | Grounds every object, including locked Props | Settings |
| 4 | Main pass | All surfaces, lit in one go with 4x anti-aliasing | Shared material maths |
| 5 | Sunlit air | God rays and depth haze | Settings |
| 6 | Bloom | Soft glow on bright glints and lamps | Settings |
| 7 | Tone mapping | ACES filmic curve, then the display | Shared maths |

### Choices behind this order

- **One lit pass with 4x anti-aliasing, not deferred shading with temporal anti-aliasing.** The
  look rests on bevels catching thin highlights, and temporal methods smear exactly those when
  things move. Apple GPUs keep the extra samples in on-chip memory, so this costs little. It also
  lets skin, clearcoat, cloth and glass each use their own shading.
- **Bounced light is calculated by tracing rays, then stored.** A grid of points through the map
  records the light arriving there, including colour picked up from awnings and walls. Moving
  objects read from the same grid. In the greybox it is calculated when the scene loads. For
  shipped maps it will be calculated once and saved with the map, so every platform shows
  identical lighting even without ray tracing hardware. The Final Frenzy light change blends
  between two saved versions.
- **Lamps are few and local.** Tens per map, not thousands, so the main pass reads them from a
  short list.

## Keeping other platforms identical

1. Lighting numbers live in one shared settings file.
2. Material maths lives in one shared header that compiles both as C++ and as GPU code. Unit tests
   run it on the CPU.
3. Reference images are rendered from fixed cameras. A new platform is accepted when its images
   match within a small tolerance.
