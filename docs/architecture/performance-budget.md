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

## Where we stand

From the [latest measurement](measurements/2026-12-24-m3-max.md). It replaces the first one, which was too
fast: a fault left everything beyond five metres in shade, so the renderer skipped work it should have done.

- **The greybox plaza meets the target** at full resolution. Its slowest frames take 8.3 ms, right at the
  limit.
- **The dense scene does not yet.** A typical frame takes 9.0 ms, about 111 frames per second, and the
  slowest 1 in 100 take 12.0 ms. The main pass costs more than twice its budget and sun shadows are also
  over.
- The CPU has plenty of room: about 0.4 ms to prepare a frame, against a budget of 1.2 ms.

Repeated runs of the dense scene gave typical frames between 8.5 and 9.9 ms, because other apps on the same
Mac use the GPU too. Treat a difference smaller than that as noise.

The main pass was tested piece by piece before the fault was fixed. Lamps cost the most, about 1.9 ms with 32 of them, followed by
soft shadow edges at about 1.0 ms. Planned work, in order:

1. Keep shadows of things that never move, and redraw only what does.
2. Run the material maths at half precision where that cannot be seen, which Apple GPUs do faster.
3. Lower the drawing resolution slightly and upscale with MetalFX when a frame runs long, so heavy
   moments cost a little sharpness instead of smoothness.
