// What a Hunter's body does besides walking and sliding: going down on one knee, and running out of breath. Shared by
// the rules and by whatever shows or sounds like it.
#pragma once
#include "core/math.h"

namespace ph {

// On one knee, or walking with bent legs. A quick press goes down and the next one up again. Held for longer it lasts as
// long as the key is down.
struct Crouch {
    float eye = 1.10f;               // Metres above the ground. Standing it is kHunterEye.
    float tall = 1.25f;              // Metres of the body that bumps into things, in a slide too. So it fits under a table.
    float speed = 0.55f;             // Times walking. About 2.5 m/s.
    float step = 1.0f;               // Metres from one footstep to the next.
    float down = 0.20f, up = 0.25f;  // Seconds for the eye to get there and back.
    float held = 0.35f;              // Seconds after which letting go of the key stands up again.
    float spread = 0.7f;             // Shots scatter this much of what they do standing,
    float kick = 0.85f;              // and the weapon climbs this much.
};

// Everybody can run for a while and then has to walk. Call of Duty 4 let people run for 4 seconds. These maps are wider.
struct Breath {
    float lasts = 6;                 // Seconds of running.
    float back = 5;                  // Seconds of walking or standing until all of it is back.
    float enough = 0.5f;             // Whoever ran until nothing was left can run again with this much.
};

}  // namespace ph
