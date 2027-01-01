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

At 3456 x 2234 on the M3 Max, 26 to 30 December 2026. Everything meets the target, in its slowest frames too. The limit
is 8.3 ms. Some were measured on battery and most on mains power. Two places and a whole match were measured both ways
and took the same time.

| Finished maps, with cloth moving in the wind | Typical frame | Slowest 1 in 100 |
| :--- | ---: | ---: |
| Workshop, great hall | 5.9 ms | 6.4 ms |
| Harbor, quay | 5.0 ms | 6.8 ms |
| Village, plaza | 5.3 ms | 6.2 ms |
| Village, plaza, with 12 mixed Hunters | 5.6 ms | 7.6 ms |
| Kitchen, from the floor in front of the fridge | 4.7 ms | 5.4 ms |
| Kitchen, from the long shelf | 4.9 ms | 5.6 ms |
| Redrock Gulch, main street from above | 4.7 ms | 6.1 ms |
| Redrock Gulch, along the street to the east | 5.0 ms | 5.8 ms |
| Redrock Gulch, yard north of the hotel | 4.8 ms | 6.1 ms |

Each is one turn on the spot with a prop in every place, without a weapon, effects or HUD. The best of two or three runs.
Memory on the GPU is 675 to 886 MB. The [older measurement](measurements/2026-12-25-m3-max.md) has the two greybox scenes.

| Whole matches, with effects, HUD and moving cloth | Average frame | Slowest 1 in 100 |
| :--- | ---: | ---: |
| Kitchen, as a Prop | 5.4 ms | 6.4 ms |
| Kitchen, as a Hunter | 3.9 ms | 6.0 ms |
| Workshop, as a Prop | 6.7 ms | 8.1 ms |
| Workshop, as a Hunter | 3.9 ms | 6.4 ms |
| Harbor, as a Prop | 6.1 ms | 7.5 ms |
| Harbor, as a Hunter | 4.2 ms | 6.5 ms |
| Village, as a Prop | 5.5 ms | 7.3 ms |
| Village, as a Hunter | 4.1 ms | 6.4 ms |
| Redrock Gulch, as a Prop | 5.3 ms | 7.5 ms |
| Redrock Gulch, as a Hunter | 3.8 ms | 6.3 ms |
| Rivals' Baths, as a Prop | 5.9 ms | 7.0 ms |
| Rivals' Baths, as a Hunter | 4.8 ms | 7.5 ms |
| Frozen Layover, as a Prop | 5.2 ms | 8.3 ms |
| Frozen Layover, as a Hunter | 4.2 ms | 6.8 ms |
| Coral Lido, as a Prop | 5.9 ms | 7.1 ms |
| Coral Lido, as a Hunter | 4.5 ms | 6.9 ms |

All these maps as a Prop, and the village, the baths and Frozen Layover as a Hunter, were measured on 30 December, after
the maps' solid shapes had changed, and the Coral Lido on 31 December. The players in the measured match walk other ways
since then, so a number can change although drawing takes as long as before. The other rows for a Hunter are from the
days before.

- **See-through things are the slowest moments of a Prop.** When you look around, whatever comes between the camera and
  you turns see-through, and a barrel or a jar right in front of the camera fills the picture. Often there are several
  behind one another. Each was lit in full, and the slowest 1 in 100 frames took 9.0 to 9.2 ms in the kitchen and the
  village. Now a first step finds out which one is nearest and only that one is lit, which looks the same. Fast turns
  also bring the sun's shadows up to date, which is the rest of these moments: 2 ms instead of 0.6.
- **The largest map is not the slowest.** Redrock Gulch has the most pieces, but its five widest views draw 0.8 to
  1.05 million triangles, and the harbor's quay draws 1.26 million.
- **Heat does not slow it down.** 40 matches as a Prop, back to back for 30 minutes, ended as fast as they began, and
  macOS reported normal heat all the time. No frame took over 20 ms. A long session on battery is not tested.
- **Frozen Layover and the workshop have the least room as a Prop:** under 0.1 and 0.2 ms in their slowest 1 in 100
  frames. In the workshop that is while the time of day changes, when several shadow maps are drawn again at once. On
  Frozen Layover it was partly the measured match itself: it flipped the Prop's view from side to side in every frame,
  which no person can do. It no longer does. What is left there is the main pass, 6 ms instead of 3.5.
- **Sometimes the whole Mac is 7 to 13% slower for a few minutes**, on every map tried and without another program on
  the graphics chip. The Coral Lido then takes 7.7 to 8.3 ms as a Hunter and 7.6 to 8.2 ms as a Prop in its slowest 1 in
  100 frames. The cause is not known. A low battery is not it: it also happened at 83%. So time a known match, such as the
  village as a Hunter, before and after the one in question, and only trust runs between two that are as fast as here.
- **Frames of 60 ms or more came from another program.** Every run with one overlapped with it, and none of the others
  did. `--match-benchmark` lists slow frames and who else used the graphics chip.
- **Cloth that moves costs 0.1 to 0.2 ms**, because it is drawn into the sun's shadows every frame.
- **Loading a match takes 1.0 to 1.7 seconds** and 1.4 to 1.8 GB of the GPU's memory.

- **Effects take 0.87 ms at their busiest**, just over their budget of 0.8 ms. On 26 December it was 0.77, and what made
  the difference is not known yet. That is the time they add in the slowest 5 of 100 frames while a bang goes off right
  in front of the player, three things pop and six guns fire. The first version took 6.8 ms. Standing behind or in the
  smoke of a bang adds nothing: thick smoke goes in first, and what it hides is never drawn. `--effects-benchmark`
  measures all three and lists the slowest frames. It compares frames with and without smoke, sparks and the light of
  flashes, so the pieces that fly around, bending grass and the glow of a hit are not in this number. Neither is the
  CPU's part. Measured in the finished village with the final muzzle flash.
- **The effects' budget was 0.7 ms until 26 December 2026.** Their slowest frames come when the smoke of the bang has
  thinned out and hides nothing any more, while six guns still fire through it. About a third of the time is the light
  of the flashes, the rest smoke and sparks. Drawing large smoke with fewer points was tried and did not help: 0.76 to
  0.78 ms. That whole frame takes 6.7 ms, and over the two seconds of the scene the effects save more time than they
  take, 0.77 ms a frame. So there is room to give them 0.8 ms.
- **Clouds of moving air cost about as much as the flat smoke before them** (31 December 2026, two runs each, in turns).
  The busiest scene takes 0.89 to 0.92 ms, and 0.85 to 0.86 with the old smoke. So both are a little over the budget of
  0.8 ms, but that whole frame takes 7.1 ms of the 8.3. Nobody has found out yet what added 0.1 ms to the old smoke since
  26 December. A form change right in front of the player takes 0.2 ms. Behind and in the smoke of a bang, frames are 0.5
  and 2.4 ms faster than before. The first version took 4 ms in the busiest
  scene. Fewer and cheaper looks into each cloud saved 2.2 ms. Another 0.9 ms went when the sunlight on a cloud moved
  from a vertex shader to a compute pass, and smoothing the smoke from full size to before it is enlarged.
- **On the CPU, all effects together take 0.4 to 0.7 ms a frame** with clouds in them, before anything is drawn. The
  frame in which a cloud begins takes about 3 ms, and 4 to 4.6 when several are there already.
  `--without clouds`, `puffs`, `marks` or `sparks` shows what each part costs the GPU.

**The start of the game** until the first picture of the menus:

| | Before | After |
| :--- | ---: | ---: |
| The first launch ever, and the first after an update of macOS or the game | 3.3 s | 1.5 s |
| Every other launch | 0.8 s | 0.7 s |

- **All shaders are ready before the first picture.** Nothing is compiled during play. macOS turns them into what the chip
  runs once and keeps that. All cores share that work now, which takes 0.7 s instead of 2.4.
- **While a map loads behind the menus,** 5 to 12 of their pictures come late, by up to 40 ms, because loading keeps every
  core busy. Giving the loading a lower priority halved that, but loading took 1.5 to 2 times as long, so it stays as it is.
- `--hitch-check` measures both, and the first seconds of a match, where 0 to 2 pictures come late.

**Things hidden behind walls** are drawn, and that is all right. From about 20 places on each of four maps, 40 to 57% of the
triangles belonged to objects that nobody could see. Leaving exactly those out saved 0.05 to 0.09 ms of a 4.7 to 5.3 ms
frame, and 0.41 ms at most, because the chip does not colour hidden pixels anyway. Finding them would cost time too.

**The whole game's memory**, with a map loaded and the menus behind it, at 3456 x 2234. `--memory-check` measures it:

| | In a match | At most, while another Hunter loads |
| :--- | ---: | ---: |
| Village | 2.2 GB | 2.7 GB |
| Redrock Gulch | 2.5 GB | 3.0 GB |
| Rivals' Baths | 2.5 GB | 2.9 GB |
| Frozen Layover | 2.5 GB | 3.0 GB |
| Coral Lido | 2.5 GB | 2.9 GB |
| Rats' Kitchen | 2.4 GB | 2.9 GB |
| Toy Workshop | 2.3 GB | 2.8 GB |
| Harbor Tavern | 2.4 GB | 2.8 GB |

- **It was 3.7 GB in the village.** The menus' own pictures are compressed now, and one that the menus and the map both
  show is loaded once. Models' files are looked at in place instead of copied, and shapes are let go of once the
  graphics chip has them. The Hunters' movements take half the room, and no bone is a millimetre from where it was. The menus give back all surfaces as large as the screen during a match, and the match does
  so in the menus. Going in or out still takes 0.03 to 0.05 s until the first picture.
- **Solid shapes that match what is drawn** first added 0.28 GB in Redrock Gulch, and now add 0.08. The match,
  its sound and its loose things share one set of them, two copies of a map share one tree for bullet marks, and a map's
  own model lets go of its triangles once they are in the scene. Redrock Gulch and Frozen
  Layover are the closest to the budget, with 49 MB to spare.
- **With Ultra, motion blur and frames in between together it is over the budget:** 3.2 GB in Redrock Gulch and
  Rivals' Baths, and 3.0 GB in the village. Frames in between take 0.6 GB of that, most of it inside MetalFX. They are off
  unless a player turns them on.
- **No Mac with 8 GB has been tried.** Its screen has fewer pixels, so it needs a little less.

Older results, on the greybox, a test model of the village and a plain stand-in for it:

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

**A sweep on 30 December 2026** compared each change with the version before it, on an M3 Max on battery:

| | Before | After |
| :--- | ---: | ---: |
| All pictures of the models, on disk | 2,697 MB | 1,300 MB |
| Corners worked out for each triangle | 1.65 | 1.0 |
| Whole frame on Frozen Layover, with all four shadow maps drawn | 6.65 ms | 6.40 ms |
| Whole frame in the workshop while the sun moves, slowest 1 in 100 | 8.40 ms | 8.13 ms |
| Sun shadows in the slowest 1 in 100 frames, Frozen Layover | 1.4 ms | 1.0 ms |
| Sun shadows in the slowest 1 in 100 frames, workshop | 3.3 ms | 2.3 ms |

- **The two whole-frame rows switch between old and new every few frames of one run.** Separate runs of the same version
  differ by up to 0.8 ms in their slowest 1 in 100 frames, which is more than these changes save. So whole matches do not
  show a clear difference: one round came out 0.2 to 0.3 ms faster and the next one 0.4 slower to even.
- **Memory did not change:** 2,915 and 2,919 MB at most in Redrock Gulch, 2,850 and 2,868 in Rivals' Baths. Loading takes
  0.05 to 0.09 s longer, because the pictures are unpacked.
- **The solid shapes of props are made while a map loads.** As a Prop, that took 1 to 2.3 ms in
  one frame at the start of a round, on six of the seven maps.
- **Tried and dropped:** leaving out what lies outside the view by its box as well as its ball. It saved 2% of the
  triangles and no time.
- **What a round's start still costs** is on the match's own thread, not the one that draws: 6 to 17 ms in one frame.
  `tools/frame_cost.cpp` lists it.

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
