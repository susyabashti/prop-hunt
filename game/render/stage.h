// The light and the view for one Hunter in front of a painted backdrop, as on the screen for choosing one. This header
// is compiled into the shaders and into the C++ code, so the picture is the same on every platform.
#pragma once
#include "render/shading.h"

#ifdef __METAL_VERSION__
#define PH_XYZ(v) (v).xyz
#else
#define PH_XYZ(v) (v).xyz()
#endif

PH_SHARED_BEGIN

#define PH_STAGE_LIGHTS 3
#define PH_STAGE_ROUGHNESSES 6  // Copies of the surroundings, from a mirror's to what a wholly rough surface reflects.

struct GpuStage {
    float4x4 view_projection;            // Depth 1 close by, falling to 0 far away.
    float4x4 shadow;                     // To a place in the shadow picture: x and y from 0 to 1, z from 0 near the sun to 1.
    float4 eye;                          // xyz the camera, w how bright the surroundings are, times their picture
    float4 to_light[PH_STAGE_LIGHTS];    // xyz towards each light. Only the first one casts shadows.
    float4 light[PH_STAGE_LIGHTS];       // rgb
    float4 around[9];                    // rgb the light from all around, as spherical harmonics. For matt surfaces.
    float4 feet[2];                      // xyz the middle of each sole, on the ground
    float4 facing;                       // xz the way the Hunter faces
    float4 across;                       // xz to the right of the camera, which looks level
};

// Light arriving from all around at a surface that faces `n`, divided by pi.
PH_FN float3 stage_around(PH_IN GpuStage& g, float3 n) {
    float3 c = PH_XYZ(g.around[0]) + PH_XYZ(g.around[1]) * n.y + PH_XYZ(g.around[2]) * n.z + PH_XYZ(g.around[3]) * n.x;
    c += PH_XYZ(g.around[4]) * (n.x * n.y) + PH_XYZ(g.around[5]) * (n.y * n.z) + PH_XYZ(g.around[6]) * (3.f * n.z * n.z - 1.f);
    c += PH_XYZ(g.around[7]) * (n.x * n.z) + PH_XYZ(g.around[8]) * (n.x * n.x - n.y * n.y);
    return max(c, float3(0.f));
}

// Where a direction is in the picture of the surroundings, from 0 to 1 both ways. Straight up is at the top.
PH_FN float2 stage_place(float3 d) {
    return float2(atan2(d.z, d.x) * (0.5f / 3.14159265f) + 0.5f, 0.5f - asin(clamp(d.y, -1.f, 1.f)) / 3.14159265f);
}

// Everything that reaches the camera from one point. `sunlit` is 1 in the first light and 0 in its shadow, and
// `crevice` is the stored occlusion. `mirrored` and `coat_mirrored` are the surroundings, as the surface and as its
// varnish reflect them.
PH_FN float3 stage_colour(Surface s, PH_IN GpuStage& g, float sunlit, float crevice, float3 mirrored, float3 coat_mirrored) {
    float3 colour = float3(0.f);
    for (int i = 0; i < PH_STAGE_LIGHTS; ++i) colour += shade_light(s, PH_XYZ(g.to_light[i]), PH_XYZ(g.light[i]), i == 0 ? sunlit : 1.f);
    float n_v = max(dot(s.normal, s.view), 1e-3f);
    float3 around = stage_around(g, s.normal);
    float3 ambient = around * float3(s.diffuse) * crevice;
    float2 response = environment_response(float(s.roughness), n_v);
    float open = saturate(pow(n_v + crevice, exp2(-16.f * float(s.roughness) - 1.f)) - 1.f + crevice);
    ambient += mirrored * (g.eye.w * open) * (float3(s.f0) * response.x + float3(response.y));
    float sheen_amount = max(float(s.sheen.x), max(float(s.sheen.y), float(s.sheen.z)));
    if (sheen_amount > 0.f) ambient += float3(s.sheen) * around * (sheen_response(float(s.sheen_roughness), n_v) * crevice);
    if (float(s.coat) > 0.f) {
        float cf = (0.04f + 0.96f * fifth_power(1.f - max(dot(s.coat_normal, s.view), 1e-3f))) * float(s.coat);
        ambient = ambient * (1.f - cf) + coat_mirrored * (cf * open * g.eye.w);
    }
    return colour + ambient;
}

PH_FN float stage_srgb(float v) { return v < 0.0031308f ? v * 12.92f : 1.055f * pow(v, 1.f / 2.4f) - 0.055f; }
// From light to what a display shows, from 0 to 1. The film curve expects a little more light than the lamps above give.
PH_FN float3 stage_display(float3 c) {
    c = aces_filmic(c / 0.6f);
    return float3(stage_srgb(c.x), stage_srgb(c.y), stage_srgb(c.z));
}

// Points spread evenly over a circle of size 1.
PH_FN float2 stage_spread(int i, int count, float spin) {
    float a = (float(i) + 0.5f) * 2.3999632f + spin, r = sqrt((float(i) + 0.5f) / float(count));
    return float2(cos(a) * r, sin(a) * r);
}
// How far to look around each point of the ground in the shadow picture: sharp at the soles, softer away from them.
#define PH_STAGE_GROUND_POINTS 40
PH_FN float stage_ground_blur(float3 at) { return mix(0.004f, 0.05f, smoothstep(0.08f, 1.1f, length(float2(at.x, at.z)))); }

// How much of the backdrop the shadow on the ground covers. `sunlit` is the share of light that arrives there.
PH_FN float stage_ground(PH_IN GpuStage& g, float3 at, float sunlit) {
    float shade = 0.6f * (1.f - sunlit) * (1.f - smoothstep(0.45f, 1.5f, length(float2(at.x, at.z))));
    // Right under each sole it is darker still.
    for (int i = 0; i < 2; ++i) {
        float x = at.x - g.feet[i].x, z = at.z - g.feet[i].z;
        float r = length(float2((x * g.facing.z - z * g.facing.x) / 0.135f, (x * g.facing.x + z * g.facing.z) / 0.23f));
        float sole = r < 0.45f ? mix(0.95f, 0.55f, r / 0.45f) : 0.55f * saturate((1.f - r) / 0.55f);
        shade = 1.f - (1.f - shade) * (1.f - 0.8f * sole);
    }
    return shade;
}
// Its colour, as a display shows it.
PH_FN float3 stage_ground_colour() { return float3(0.0706f, 0.0392f, 0.0314f); }

PH_SHARED_END
