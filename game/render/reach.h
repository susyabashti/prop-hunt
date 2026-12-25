// How far the light of a muzzle flash or a bang gets in each direction, so that it does not shine through walls into
// the next room. The match casts a few rays when it goes off, and the shaders look the answer up. Compiled into both.
#pragma once
#include "render/gpu_types.h"

#ifdef __METAL_VERSION__
#define PH_IN_BUFFER constant
#else
#define PH_IN_BUFFER const
#endif

PH_SHARED_BEGIN

#define PH_REACH_NEAREST 0.2f  // Metres. Anything nearer than this counts as this far.

// All directions unfolded onto a square, from 0 to PH_REACH_SIDE - 1 both ways, with straight up in its middle.
PH_FN float2 reach_place(float3 d) {
    float all = abs(d.x) + abs(d.y) + abs(d.z), x = d.x / all, z = d.z / all;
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

// Each byte stands for 1 / distance, divided by the sum of the direction's three parts. Along a flat wall that changes evenly
// over the square, so a value between three rays is as good as a ray of its own. 0 is for nothing in the way.
PH_FN float reach_sum(float3 d) { return abs(d.x) + abs(d.y) + abs(d.z); }
PH_FN uint32_t reach_pack(float3 d, float distance) {
    return uint32_t(sqrt(PH_REACH_NEAREST / (reach_sum(d) * max(distance, PH_REACH_NEAREST))) * 255.f + 0.5f);
}
PH_FN float reach_ray(PH_IN_BUFFER GpuFlash& f, int x, int y) {
    int i = y * PH_REACH_SIDE + x;
    float v = float(f.reach[i / 4] >> uint32_t(i % 4 * 8) & 255u) / 255.f;
    return v * v;
}

// How much of a flash gets to a place `away` metres from it, in the direction `d` of length 1.
PH_FN float flash_passes(PH_IN_BUFFER GpuFlash& f, float3 d, float away) {
    float2 at = reach_place(d);
    int x = min(int(at.x), PH_REACH_SIDE - 2), y = min(int(at.y), PH_REACH_SIDE - 2), beside = x + 1, above = y + 1;
    float u = at.x - float(x), v = at.y - float(y);
    // Between three rays, never across the horizon or straight up and down, or a floor would end too early far away.
    if ((x < PH_REACH_SIDE / 2) != (y < PH_REACH_SIDE / 2)) {
        beside = x;
        x = x + 1;
        u = 1.f - u;
    }
    if (u + v > 1.f) {
        int old = x;
        x = beside;
        beside = old;
        old = y;
        y = above;
        above = old;
        u = 1.f - u;
        v = 1.f - v;
    }
    float corner = reach_ray(f, x, y);
    float near = corner + (reach_ray(f, beside, y) - corner) * u + (reach_ray(f, x, above) - corner) * v;
    near = near * reach_sum(d) / PH_REACH_NEAREST;  // 1 / distance.
    return 1.f - smoothstep((0.08f + 0.04f * away) * near, (0.25f + 0.10f * away) * near + 1e-4f, away * near - 1.f);
}

PH_SHARED_END
