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
| Sun shadows, four cascades | 0.8 ms |
| Depth and normals | 0.5 ms |
| Ambient occlusion | 0.5 ms |
| Main pass | 2.9 ms |
| Sunlit air | 0.4 ms |
| Bloom | 0.3 ms |
| Tone mapping, HUD | 0.4 ms |
| Particles, smoke, debris | 0.7 ms |
| **Total** | **6.5 ms** |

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
