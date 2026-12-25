// How far the light of a muzzle flash or a bang gets in each direction, so that it does not shine through walls into
// the next room. The match casts a few rays when it goes off, and the shaders look the answer up. Compiled into both.
#pragma once
#include "render/gpu_types.h"

#ifdef __METAL_VERSION__
#define PH_IN_BUFFER constant
#else
#define PH_IN_BUFFER const
#include "render/pack.h"
#endif

PH_SHARED_BEGIN

// All directions unfolded onto a square, from 0 to PH_REACH_SIDE - 1 both ways, with straight up in its middle.
PH_FN float2 reach_place(float3 d) {
    float one = 1.f / (abs(d.x) + abs(d.y) + abs(d.z)), x = d.x * one, z = d.z * one;
    if (d.y < 0.f) {
        float over = (1.f - abs(z)) * (x >= 0.f ? 1.f : -1.f);
        z = (1.f - abs(x)) * (z >= 0.f ? 1.f : -1.f);
        x = over;
    }
    return float2((x * 0.5f + 0.5f) * float(PH_REACH_SIDE - 1), (z * 0.5f + 0.5f) * float(PH_REACH_SIDE - 1));
}
PH_FN float3 reach_direction(float2 place) {
    float x = place.x / float(PH_REACH_SIDE - 1) * 2.f - 1.f, z = place.y / float(PH_REACH_SIDE - 1) * 2.f - 1.f;
    float y = 1.f - abs(x) - abs(z);
    if (y < 0.f) {
        float over = (1.f - abs(z)) * (x >= 0.f ? 1.f : -1.f);
        z = (1.f - abs(x)) * (z >= 0.f ? 1.f : -1.f);
        x = over;
    }
    return normalize(float3(x, y, z));
}

// Each ray keeps the flat surface that it met: xyz points into it, and w is how far it is from the flash. A place is in
// the dark when it is behind that surface. So a wall never shades itself, however few rays meet it. All zero is for
// nothing in the way. `way` leads from the flash to the place, with -1 in w.
PH_FN mediump reach_lit(PH_IN_BUFFER GpuFlash& f, int ray, mediump4 way) {
    mediump behind = dot(way, unpack_half4(f.reach[ray]));
    return mediump(1.f) - saturate((behind - mediump(0.08f)) * mediump(5.f));
}

// How much of a flash gets to a place that is `way` from it, and never at the flash itself. Smooth from ray to ray.
PH_FN mediump flash_passes(PH_IN_BUFFER GpuFlash& f, mediump3 way) {
    float2 at = reach_place(float3(way));
    int x = min(int(at.x), PH_REACH_SIDE - 2), y = min(int(at.y), PH_REACH_SIDE - 2), ray = y * PH_REACH_SIDE + x;
    mediump u = mediump(at.x - float(x)), v = mediump(at.y - float(y));
    mediump4 to = mediump4(way, mediump(-1.f));
    mediump lit = mix(mix(reach_lit(f, ray, to), reach_lit(f, ray + 1, to), u),
                      mix(reach_lit(f, ray + PH_REACH_SIDE, to), reach_lit(f, ray + PH_REACH_SIDE + 1, to), u), v);
    // The faintest part is what slips past the foot of a wall, between a ray to the floor and one to the wall.
    return saturate(lit * mediump(1.25f) - mediump(0.25f));
}

PH_SHARED_END
