// How a sound somewhere in the world reaches the player's ears: how loud, from which side, how much of
// it the walls let through. Only maths and questions to the map, so every platform hears the same.
#pragma once
#include "audio/mixer.h"
#include "audio/reach.h"
#include "sim/solids.h"

namespace ph {

struct Ears {
    float3 at;
    float yaw = 0, pitch = 0;
    bool spatial = true;      // Full 3D for headphones: a small delay, the shadow of the head, and the shape of the ear.
    bool speakers = false;    // Two loudspeakers: only louder on one side.
};

// `blocked` runs from 0, nothing in the way, to 1, behind thick walls.
Placement hear(const Ears& ears, float3 source, const Reach& reach, float blocked);

// How much of the map stands between the two. Loose objects do not count, so a barrel never tells by its
// sound whether it is only a barrel. Changes gently around corners and through doorways.
float blocked_between(const Solids& solids, float3 ear, float3 source);

// What the ground is made of below a point.
Material ground_under(const Solids& solids, float3 at);

}  // namespace ph
