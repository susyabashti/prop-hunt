// An old magazine at the moment the hand or the gun lets go of it.
#pragma once
#include "core/math.h"

namespace ph {

struct LetGo {
    float4x4 at;            // Where its shape is, seen from whatever holds it.
    float3 velocity, spin;  // Of that shape's origin, in metres and radians a second.
    bool rounds = false;    // Some are left in it.
};

}  // namespace ph
