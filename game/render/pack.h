// Packs a direction into 32 bits, and back. The shaders have the same two functions in common.h.
#pragma once
#include "core/math.h"

namespace ph {

// Folds the sphere of directions onto a square and stores each side in 16 bits. Off by less than 0.01 degrees.
inline uint32_t pack_direction(float3 d) {
    const float sum = abs(d.x) + abs(d.y) + abs(d.z);
    if (!(sum > 1e-12f)) d = {0, 0, 1};
    else d = d / sum;
    float x = d.x, y = d.y;
    if (d.z < 0) {
        x = (1 - abs(d.y)) * (d.x >= 0 ? 1.f : -1.f);
        y = (1 - abs(d.x)) * (d.y >= 0 ? 1.f : -1.f);
    }
    auto side = [](float v) { return uint32_t(uint16_t(int16_t(std::lround(clamp(v, -1, 1) * 32767)))); };
    return side(x) | side(y) << 16;
}

inline float3 unpack_direction(uint32_t p) {
    const float x = max(float(int16_t(p & 0xFFFF)) / 32767, -1.f), y = max(float(int16_t(p >> 16)) / 32767, -1.f);
    float3 d(x, y, 1 - abs(x) - abs(y));
    const float fold = saturate(-d.z);
    d.x += d.x >= 0 ? -fold : fold;
    d.y += d.y >= 0 ? -fold : fold;
    return normalize(d);
}

// A tangent, and whether cross(normal, tangent) points up the picture (1) or down it (-1).
inline uint32_t pack_tangent(float3 d, float side) { return (pack_direction(d) & ~1u) | (side < 0 ? 1u : 0u); }
inline float tangent_side(uint32_t p) { return p & 1 ? -1.f : 1.f; }

}  // namespace ph
