// A Hunter's slide: out of a run, down on one hip, and carried on by nothing but the speed that was there. It follows
// what happens to a real body. Going down turns height into a little speed, clothes and boots on the ground take it
// away again, a slope downhill gives some back and one uphill takes more. Shared by the rules and by whatever shows
// a slide, so that both agree on how long it takes.
#pragma once
#include "core/math.h"

namespace ph {

struct Slide {
    float push = 1.55f;            // The fastest it gets on flat ground, times walking speed.
    float drop = 0.14f;            // Seconds from the last stride until the hip is on the ground. It gains speed until then.
    float friction = 0.55f;        // Cloth and leather on stone.
    float ends = 3.2f;             // Metres per second. Any slower and the Hunter gets up.
    float fastest = 9.f;           // Downhill.
    float steer = radians(40);     // How far it can turn in a second.

    float needs = 1.15f;           // Times walking speed. Whoever is no faster than that has nothing to slide on.
    float asked = 0.25f;           // Seconds a press waits for its moment, such as the end of a jump.
    float rest = 0.6f;             // Seconds on the ground before the next one.
    float shortest = 0.25f;        // Seconds before a second press ends it.

    float eye = 0.95f;             // Metres above the ground. Standing it is kHunterEye.
    float down = 0.15f, up = 0.28f;  // Seconds for the eye to get there and back.
};

// The speed after one step of a slide that has gone on for `seconds`: `across` metres over the ground and `rise` metres up,
// or down if below 0. `walking` is how fast the same Hunter walks.
float slid(const Slide& slide, float speed, float walking, float seconds, float across, float rise);

// Turns the way it slides a little towards where the player steers. Both on the ground plane. Holds the speed.
float3 steered(const Slide& slide, float3 velocity, float3 towards);

}  // namespace ph
