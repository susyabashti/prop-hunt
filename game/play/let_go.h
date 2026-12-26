// An old magazine at the moment the hand or the gun lets go of it.
#pragma once
#include "core/math.h"

namespace ph {

struct LetGo {
    float4x4 at;            // Where its shape is, seen from whatever holds it.
    float3 velocity, spin;  // Of that shape's origin, in metres and radians a second.
    bool rounds = false;    // Some are left in it.
};

// From when on the hand really holds the next magazine. In many clips it still flies there from the old one's place for some
// hundredths of a second after `pouch` or `spare` at `from`. Shown like that, it is a second magazine that flashes up.
// at: where it is at a time, seen from the hand. step: seconds between two looks.
template <class At>
float held_from(float from, float step, const At& at) {
    constexpr float kSoon = 0.1f, kThere = 0.04f;
    const float3 there = at(from + kSoon);
    float since = from + kSoon;
    for (float time = since; time >= from; time -= step) {
        if (length(at(time) - there) >= kThere) return since;
        since = time;
    }
    return from;
}

}  // namespace ph
