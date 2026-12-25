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

From the [latest measurement](measurements/2026-12-24-m3-max.md). It replaces the first one, which was too
fast: a fault left everything beyond five metres in shade, so the renderer skipped work it should have done.

- **Typical frames meet the target in both scenes** at full resolution: 5.4 ms in the greybox plaza and
  6.9 ms in the dense scene, about 185 and 144 frames per second.
- **The slowest frames just miss it.** The slowest 1 in 100 take 8.7 ms in the plaza and 9.2 ms in the
  dense scene, against a limit of 8.3 ms. The main pass and sun shadows are both over their budgets.
- The CPU has plenty of room: about 0.6 ms to prepare a frame, against a budget of 1.2 ms.

Other apps on the same Mac use the GPU too, so runs differ. One run of the same drawing code gave 8.3 ms for a
typical dense frame, and four runs straight after this one gave 6.8 to 7.1 ms.

### Since that measurement

There is no full measurement of the work below yet, because other apps kept the GPU about 70% busy.

- **Shadows of things that never move are kept.** Compared side by side with the version before it, in the
  dense scene, sun shadows went from 1.08 to 0.36 ms and a typical frame from 7.27 to 7.01 ms.
- **Surfaces can carry pictures, and shapes can bend.** Support for both made a typical dense frame about
  0.3 to 0.4 ms slower, before anything uses them.
- **Twelve bending Hunters and a first-person weapon** took about 1.3 ms to bend on a busy GPU, over the budget
  of 0.5 ms. The test Hunter has every expression switched on by mistake, which is the most work it can be.
  This needs measuring again with the final Hunters. Playing their animations took 0.05 ms of CPU time.

- **Far-away things and shadows use simpler shapes.** With a prop in each of the village's 182 spots, shadows went
  from 3.4 to 0.9 million triangles and from 1.74 to 1.18 ms, on a GPU that other apps kept about 98% busy. The
  same map without props took 0.81 ms. In the view that changed most, 0.05% of the picture's pixels differed by
  more than an eighth of full brightness.
- **Pictures are compressed** to a quarter of the memory, in the ASTC format that Apple GPUs read directly. With
  the village's 19 props, the GPU's memory went from 924 to 479 MB. In three views, no more than 0.0004% of the
  picture's pixels changed by more than an eighth of full brightness.

Planned work, in order:

1. Run the material maths at half precision where that cannot be seen, which Apple GPUs do faster.
2. Lower the drawing resolution slightly and upscale with MetalFX when a frame runs long, so heavy
   moments cost a little sharpness instead of smoothness.
