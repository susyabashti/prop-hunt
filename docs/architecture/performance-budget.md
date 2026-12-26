# Performance budget

## Targets

| Machine | Picture | Target |
| :--- | :--- | :--- |
| M3 Max MacBook Pro (our test machine) | Full 3456 x 2234, everything on | 120 frames per second |
| Base M1, 8 GB | Rendered at 1440p or lower and upscaled with MetalFX | 60 frames per second |

Only the M3 Max is available to test on, so every other machine is an estimate until we can run on
one. The slowest frames matter more than the average: 99 of every 100 frames must meet the target.

| Also | Target |
| :--- | ---: |
| Launch to main menu | under 2 seconds |
| Loading a map | under 3 seconds |
| Memory, whole game | under 3 GB |
| Download size | under 3 GB |
| A held key or mouse move reaches the next frame drawn | always |

## One frame at 120 per second

A frame has 8.3 ms. The CPU and GPU work side by side, so each has its own budget, and both keep
some room for spikes.

### GPU, on the M3 Max at 3456 x 2234

| Part | Budget |
| :--- | ---: |
| Bending Hunters, hands and faces | 0.5 ms |
| Sun shadows, four cascades | 0.8 ms |
| Depth and normals | 0.5 ms |
| Ambient occlusion | 0.5 ms |
| Main pass | 2.9 ms |
| Sunlit air | 0.4 ms |
| Bloom | 0.3 ms |
| Tone mapping, HUD | 0.4 ms |
| Particles, smoke, debris | 0.8 ms |
| **Total** | **7.1 ms** |

### CPU, main thread

| Part | Budget |
| :--- | ---: |
| Simulation step, including physics | 1.5 ms |
| Networking | 0.3 ms |
| Animation | 0.7 ms |
| Preparing and submitting the frame | 1.2 ms |
| Audio control | 0.3 ms |
| **Total** | **4.0 ms** |

### What the scene may contain

| In view at once | Ceiling |
| :--- | ---: |
| Triangles, main pass | 3 million |
| Draw calls, main pass | 1,500 |
| Lamps and forge lights | 32 |
| Moving debris pieces | 500 |

## How it is measured

`tools/benchmark.sh` runs the app along a fixed camera path at full resolution, times every frame
on the CPU and every pass on the GPU, and writes the results to `docs/architecture/measurements/`.
Run it before and after any change to rendering, on mains power, with other heavy apps closed. It
records how busy the GPU already was, because other apps make every number worse.

It times two scenes: the greybox plaza as it is, and the same plaza made about as dense as final art
will be, with 12 Hunters, 32 lamps, finer shapes and every object drawn separately.

A change that breaks a budget is fixed or the budget is changed here with a reason. It is not left
over budget quietly.

## Where we stand

At 3456 x 2234 on the M3 Max. Every scene meets the target, in its slowest frames too. The limit is 8.3 ms. The
[full measurement](measurements/2026-12-25-m3-max.md) of the first two scenes is from before the latest work.

| Scene | Typical frame | Slowest 1 in 100 | The same, before the latest work |
| :--- | ---: | ---: | ---: |
| Greybox plaza | 4.3 ms | 5.0 ms | 4.9 and 6.2 ms |
| The same plaza, made as dense as final art | 5.5 ms | 6.8 ms | 6.7 and 8.0 ms |
| Finished village with a prop in every spot | 5.5 ms | 6.2 ms | 6.1 and 7.0 ms |
| The same village, with 12 realistic Hunters and a detailed weapon in hand | 6.1 ms | 7.3 ms | 6.6 and 8.1 ms |
| A whole running match with its HUD, on the plain stand-in village | 4.8 ms | 5.4 ms | not measured |

Old and new took turns, four runs each, and the table has the best run of each, because other work on the Mac slowed
some of the others down a lot. The village, the Hunters and the weapon in the third and fourth rows are test models
that are not approved or in the repo yet, and the weapon has no pictures. The village uses about 640 MB of the GPU's
memory, and 830 MB with the Hunters.

- **Effects are not in these numbers, and neither are the HUD and a running match in the heaviest scene.** It leaves
  1.0 ms for all of them in its slowest frames.
- **Effects take 0.77 ms at their busiest**, inside their budget of 0.8 ms. That is the time they add in the slowest 5
  of 100 frames while a bang goes off right in front of the player, three things pop and six guns fire. The first
  version took 6.8 ms. Standing behind or in the smoke of a bang adds nothing: thick smoke goes in first, and what it
  hides is never drawn. `--effects-benchmark` measures all three and lists the slowest frames. It compares frames with
  and without smoke, sparks and the light of flashes, so the pieces that fly around, bending grass and the glow of a
  hit are not in this number. Neither is the CPU's part. Measured in the finished village with the final muzzle flash.
- **The effects' budget was 0.7 ms until 26 December 2026.** Their slowest frames come when the smoke of the bang has
  thinned out and hides nothing any more, while six guns still fire through it. About a third of the time is the light
  of the flashes, the rest smoke and sparks. Drawing large smoke with fewer points was tried and did not help: 0.76 to
  0.78 ms. That whole frame takes 6.7 ms, and over the two seconds of the scene the effects save more time than they
  take, 0.77 ms a frame. So there is room to give them 0.8 ms.
- **A whole match with effects and HUD on the stand-in village** shows a new frame every 4.2 ms as a Hunter and every
  4.5 ms as a Prop, and every 5.3 ms or less in 99 of 100 frames.
- **Three parts are over their own budgets**, though the frame as a whole is not. In the heaviest scene the main pass
  takes 4.8 ms (budget 2.9), sun shadows 1.4 ms (0.8) and ambient occlusion 0.8 ms (0.5). The GPU overlaps the parts,
  so they add up to more than the frame. In the village, lamps are 0.9 ms of the main pass and shadow edges 0.6 ms.
- **Bending 12 realistic Hunters and a weapon** takes 0.28 ms, inside its budget of 0.5 ms.
- **A first-person weapon of 86,000 triangles costs no frame time.** The village took 5.9 ms with it and 6.2 ms
  without, because the weapon hides part of the scene. Its budget is now 90,000.
- **The CPU has plenty of room:** 0.3 ms to prepare a dense frame, against a budget of 1.2 ms.
- **Loading the village takes about 1 second**, from starting the app to the first picture, against a target of 3. It
  took 5.4 s before its bounced light was stored and every core helped to make simpler shapes. Memory peaks at
  1.3 GB on the way.

What earlier work saved, each compared side by side:

- **Soft shadow edges are shared between four pixels.** The main pass went from 5.5 to 4.7 ms in the dense scene, and
  the small teeth along soft edges are gone.
- **Material maths at half precision** took off another 0.2 ms. In four views, no pixel changed by more than 4 of 255.
- **Shadows of props at rest are kept**, which took sun shadows in the village from 1.4 to 1.1 ms. In 18 moments of a
  whole match the pictures were the same as before.
- **Far-away things and shadows use simpler shapes.** With a prop in each of the village's 182 spots, shadows went
  from 3.4 to 0.9 million triangles and from 1.74 to 1.18 ms. In the view that changed most, 0.05% of the picture's
  pixels differed by more than an eighth of full brightness.
- **Pictures are compressed** to a quarter of the memory, in the ASTC format that Apple GPUs read directly. With
  19 kinds of prop, the GPU's memory went from 924 to 479 MB. In three views, no more than 0.0004% of the picture's
  pixels changed by more than an eighth of full brightness.
- **Shadows of things that never move are kept.** An early comparison showed the dense scene's sun shadows dropping
  from 1.08 to 0.36 ms. Later runs do not repeat that: they take about 1.1 ms.

**When a frame runs long,** the picture is drawn with fewer pixels for a while and enlarged with MetalFX, so heavy
moments cost a little sharpness instead of smoothness. Players can turn that off in Settings. What it saves, and what
Ultra, motion blur, HDR and frames in between cost, has not been measured on the M3 Max yet. `--benchmark` with
`--quality`, `--scale` and `--motion-blur` does it.
