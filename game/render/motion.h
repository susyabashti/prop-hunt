// Where things were in the picture before. Motion blur needs it, and so do frames in between.
#pragma once
#include "core/shader_compat.h"

PH_SHARED_BEGIN

#define PH_BLUR_LOOKS 14
#define PH_HAND_DEPTH 0.5f  // What the player holds is nearer than this. See make_frame().

struct GpuMotion {
    float4x4 before;       // From where something was in the world to where that was in the picture before.
    float4x4 hand_before;  // The same for what the player holds.
    float4x4 still;        // From a place in this picture to where it was in the one before, for what does not move.
    float4 blur;           // x how much of the time between two pictures the shutter is open, y the longest streak in pixels
};

// Where a point is on the screen, from 0 at the top left to 1.
PH_FN float2 place_of(float4 p) { return float2(p.x / p.w * 0.5f + 0.5f, 0.5f - p.y / p.w * 0.5f); }

// From where something is to where it was, in screens. Nothing if it was behind the camera.
PH_FN float2 way_back(float2 now, float4 before) { return before.w > 1e-6f ? place_of(before) - now : float2(0.f, 0.f); }

// No longer than `most`.
PH_FN float2 at_most(float2 v, float most) {
    const float l = length(v);
    return l > most ? v * (most / l) : v;
}

// How far away a depth is, in metres. What the player holds comes out nearer than anything else.
PH_FN float metres_away(float depth, float near_plane) { return min(near_plane / max(depth, 1e-6f), 1000.f); }

// How much one point's colour counts at another, `apart` pixels away. After McGuire et al. 2012: whichever is in front
// smears over the other, as far as it moves itself. `here` and `there` are the lengths of their streaks.
PH_FN float smears(float apart, float here, float there, float metres_here, float metres_there) {
    const float soft = 0.05f * min(metres_here, metres_there) + 0.01f;
    const float in_front = saturate(1 - (metres_there - metres_here) / soft), behind = saturate(1 - (metres_here - metres_there) / soft);
    const float reaches = saturate(1 - apart / max(there, 1e-3f)), uncovers = saturate(1 - apart / max(here, 1e-3f));
    const float both = (1 - smoothstep(0.95f * there, 1.05f * there + 1e-3f, apart)) * (1 - smoothstep(0.95f * here, 1.05f * here + 1e-3f, apart));
    return in_front * reaches + behind * uncovers + 2 * both;
}

PH_SHARED_END
