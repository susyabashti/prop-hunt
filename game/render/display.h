// From light to what a display shows. Used by the shaders and by the tests.
#pragma once
#include "render/shading.h"

PH_SHARED_BEGIN

#define PH_MOST_HEADROOM 4.f  // Times as bright as white. More than that would only dazzle.

struct GpuDisplay {
    float4 how;  // x how many times brighter than white it can go, y how to scale what is kept for later, z 1 if that has to be made larger
};

PH_FN float3 encode_srgb(float3 c) {
    return float3(c.x <= 0.0031308f ? c.x * 12.92f : 1.055f * pow(c.x, 1.f / 2.4f) - 0.055f,
                  c.y <= 0.0031308f ? c.y * 12.92f : 1.055f * pow(c.y, 1.f / 2.4f) - 0.055f,
                  c.z <= 0.0031308f ? c.z * 12.92f : 1.055f * pow(c.z, 1.f / 2.4f) - 0.055f);
}

// How much brighter than usual a display with `headroom` shows this light, after exposure. Only what is far brighter
// than sunlit white gains: the sun, glints, flames and lamps. Everything else looks as on any other display.
PH_FN float highlight_gain(float3 light, float headroom) {
    const float most = max(light.x, max(light.y, light.z));
    return 1.f + (headroom - 1.f) * smoothstep(2.f, 6.f, log2(max(most, 1.f)));
}

// Linear, with white at 1.
PH_FN float3 display_colour(float3 light, float headroom) { return aces_filmic(light) * highlight_gain(light, headroom); }

PH_SHARED_END
