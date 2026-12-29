// Getting around in water that is too deep to stand in. Hunters and Props float up by themselves, dive for as long as the
// crouch key is down, and pull themselves out over the edge with the jump key. Shared by the rules and whatever shows it.
#pragma once
#include "core/math.h"

namespace ph {

struct Swim {
    float hunter = 0.74f, prop = 0.6f;  // How much of the body is under water when it floats.
    float speed = 2.7f, fast = 3.6f;    // Metres a second.
    float response = 5;                 // How quickly speed follows the stick.
    float dive = 2.2f, rise = 2.4f;     // Metres a second, down and up again.
    float lift = 4;                     // How quickly the water pushes up,
    float brake = 1.2f;                 // and how much more it does against each metre a second of a fall.
    float foothold = 0.21f;             // Metres below where it floats at which the feet still find the floor.
    float lip = 0.5f;                   // Metres above the water that it gets out over.
    float leaves = 2.8f;                // Metres a second upwards. Faster than that it is on its way out.
    float stroke = 1.3f;                // Metres from one stroke that can be heard to the next.
    float hushed = 0.5f;                // Metres deeper than where it floats, nobody hears them.

    // For whoever only sees them: whether the water carries a body this tall that stands `above` metres deep in it.
    bool carries(float above, float tall, float share, bool grounded, float upwards) const {
        const float deep = above - tall * share;
        return deep > (grounded ? foothold + 0.02f : -0.12f) && upwards < leaves;
    }
};

}  // namespace ph
