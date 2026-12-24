# 0001: Build our own native engine, with a Metal renderer first

**Status:** decided, December 2026. The owner left the engine choice open.

## What we decided

The game is written from scratch as a real native app, in two layers:

- **Shared C++20 code** in `game/` holds everything a player could notice: rules, movement,
  networking, scene, lighting settings and the material maths.
- **A thin native layer** in `platforms/macos/` holds the window, input and a renderer written
  directly on Metal. It is arm64 only, with no wrapper and no translation layer.

We do not write everything ourselves. Solved problems with good open source answers are used as
libraries, listed below.

## Why, in short

The spec asks for a small, very polished game: three compact maps, five weapons, about 60 props
and at most 12 players. That is small enough for a focused renderer to be both faster and better
looking on Apple silicon than a general-purpose engine, and it gives the instant launch, small
download and native window behaviour that "Apple-level feel" means in practice.

It is also the option we can build and check ourselves. Everything is text in this repo, builds
from one command, and can be run, screenshotted and timed on the M3 Max without an editor.

## What we compared

| | Own engine on Metal | Unreal Engine 5.8 | Godot 4.7 | Unity 6 |
| :--- | :--- | :--- | :--- | :--- |
| Native on Apple silicon | Yes, written for it | Yes, through Unreal's own Metal layer | Yes, has a Metal renderer | Yes, through Unity's Metal layer |
| The spec's lighting and materials | We build exactly what the spec lists | Strongest out of the box | Good, but the custom skin, wet stone and finish shaders would still be ours | Good, similar caveat |
| Apple-specific speed | Full access: tile memory, hardware ray tracing, MetalFX | Partial. Epic lists Nanite as beta and hardware-ray-traced Lumen as experimental on Apple silicon | Limited | Partial |
| 4v4 to 6v6 multiplayer | We build it on a proven transport library | Built in, strongest | Basic, we would build prediction and rewind | Add-on packages |
| Build and test it ourselves here | Yes, everything needed is already installed | Not reliably today, see below | Yes | Needs an account and licence |
| Several threads working at once | Text files, easy to merge | Binary asset files that do not merge | Text files | Mostly text |
| Cost | None | [5% royalty][ue-lic] above $1 million in revenue | None | [Paid plan][unity] above $200,000 in yearly revenue and funding |
| Later platforms | We write one renderer backend each | Built in, strongest | Desktop and mobile built in | Built in |

### Why not Unreal

Unreal was the serious alternative, and it has more ready-made features than anything we will
write. Four things ruled it out here:

1. **It does not reliably package games on this Mac.** The machine runs macOS 27.2 with Xcode
   27.2. [Epic's requirements page][ue-req] recommends macOS 15 and Xcode 26.1.1 for 5.8.
   [Developers on macOS 27 report][ue-27] that 5.8.1 and 5.8.2 fail at the step that produces the
   finished app. Epic says a fix is in its main branch. We could not confirm that a released
   version contains it.
2. **It does not fit.** Typical installs are 40 to 60 GB, and the Mac has 51 GB free.
3. **It is driven through an editor.** Maps and materials are binary files made by hand in that
   editor, which is slow for us to produce, review and merge.
4. **Its best features are the least mature on the Mac**, and they are built for huge open scenes
   that this game does not have.

## What this costs us

We take on work an engine would have given us. The main items are character animation, a particle
system, a map format with some way to edit it, and one new renderer backend for each later
platform. The multiplayer code is ours either way for lag compensation and hidden-prop rules.

The renderer backend is the largest future cost. It is contained by keeping the lighting settings
and material maths in shared code, and by comparing each new platform against reference images
rendered from the same scenes.

## Libraries we plan to use

None are added yet. Each is open source and works on every platform we care about.

| Need | Library | Notes |
| :--- | :--- | :--- |
| Physics | [Jolt Physics][jolt] | Characters, debris, ragdolls. Actively released through 2026 |
| Network transport | [GameNetworkingSockets][gns] | Valve's encrypted, reliable UDP. Updated in 2026 after a long gap |
| Model loading | cgltf | One small file |
| Textures | KTX 2 | Compressed once, unpacked to each GPU's own format |
| Audio | miniaudio or Steam Audio | To be decided with the audio work, because occlusion through walls matters most |

Shaders are written in Metal's own language for now. The portable alternative, Slang, still
[lists its Metal output as experimental][slang], so we keep the maths that defines the look in
one shared header and revisit Slang when the second platform starts.

## What would change our minds

- The renderer misses its [performance budget](../architecture/performance-budget.md) or the look
  approved in the design system, and we cannot see how to close the gap.
- A second platform becomes urgent before the first one is finished.

If we did move, the shared game code and the glTF content would move with us. The renderer would
not.

[ue-req]: https://dev.epicgames.com/documentation/unreal-engine/macos-development-requirements-for-unreal-engine
[ue-27]: https://forums.unrealengine.com/t/ue5-8-unable-to-build-game-on-macos-27/2746676
[ue-lic]: https://www.unrealengine.com/license
[unity]: https://unity.com/products/unity-personal
[jolt]: https://github.com/jrouwe/JoltPhysics/releases
[gns]: https://github.com/ValveSoftware/GameNetworkingSockets
[slang]: https://shader-slang.org/slang/user-guide/targets.html
