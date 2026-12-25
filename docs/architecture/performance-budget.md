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
| Particles, smoke, debris | 0.7 ms |
| **Total** | **7.0 ms** |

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

From the [latest measurement](measurements/2026-12-25-m3-max.md), made with the GPU otherwise quiet, at 3456 x 2234.
Every scene now meets the target, in its slowest frames too. The limit is 8.3 ms.

| Scene | Typical frame | Slowest 1 in 100 | GPU memory |
| :--- | ---: | ---: | ---: |
| Greybox plaza | 4.9 ms | 6.3 ms | 323 MB |
| The same plaza, made as dense as final art | 6.6 ms | 7.9 ms | 336 MB |
| Finished village with a prop in every spot | 6.1 ms | 7.0 ms | 637 MB |
| The same village, with 12 realistic Hunters and a detailed weapon in hand | 6.5 ms | 7.9 ms | 834 MB |

The two plaza scenes were timed four times and the village scenes three times. Runs of the same scene agreed within
0.1 ms, except one of the plaza, which took 9.9 ms (slowest 18.1) and is left out. Another app was probably using the
GPU. The village, the Hunters and the weapon are test models that are not approved or in the repo yet, and the weapon
has no pictures.

- **Effects, the HUD and a running match are not in these numbers.** The heaviest scene leaves only 0.4 ms for them in
  its slowest frames, so the planned work below is still needed.
- **Three parts are over their own budgets**, though the frame as a whole is not. In the heaviest scene the main pass
  takes 5.1 ms (budget 2.9), sun shadows 1.6 ms (0.8) and ambient occlusion 0.8 ms (0.5). The GPU overlaps the parts,
  so they add up to more than the frame.
- **Bending 12 realistic Hunters and a weapon** takes 0.28 ms, inside its budget of 0.5 ms.
- **A first-person weapon of 86,000 triangles costs no frame time.** The village took 5.9 ms with it and 6.2 ms
  without, because the weapon hides part of the scene. Its budget is now 90,000.
- **The CPU has plenty of room:** 0.3 ms to prepare a dense frame, against a budget of 1.2 ms.
- **Loading the village is over its target of 3 seconds.** It takes 5.2 s from start to first picture on a busy GPU, 2.7 s
  of it working out bounced light, and uses up to 1.8 GB of memory on the way.

What earlier work saved, each compared side by side on a GPU that other apps were using:

- **Far-away things and shadows use simpler shapes.** With a prop in each of the village's 182 spots, shadows went
  from 3.4 to 0.9 million triangles and from 1.74 to 1.18 ms. In the view that changed most, 0.05% of the picture's
  pixels differed by more than an eighth of full brightness.
- **Pictures are compressed** to a quarter of the memory, in the ASTC format that Apple GPUs read directly. With
  19 kinds of prop, the GPU's memory went from 924 to 479 MB. In three views, no more than 0.0004% of the picture's
  pixels changed by more than an eighth of full brightness.
- **Shadows of things that never move are kept.** An early comparison showed the dense scene's sun shadows dropping
  from 1.08 to 0.36 ms. Later runs do not repeat that: they take about 1.1 ms.

Planned work, in order:

1. Save the bounced light with each map instead of working it out at every start.
2. Run the material maths at half precision where that cannot be seen, which Apple GPUs do faster.
3. Lower the drawing resolution slightly and upscale with MetalFX when a frame runs long, so heavy
   moments cost a little sharpness instead of smoothness.
