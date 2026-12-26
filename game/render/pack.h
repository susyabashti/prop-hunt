// Packs a direction into 32 bits, and back. The shaders have the same two functions in common.h.
#pragma once
#include <cstring>

#include "core/math.h"
#include "core/shader_compat.h"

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

// How loose cloth hangs, see render/cloth.h, takes the place of the lowest bits of its tangent, which turn that by less
// than 0.1 degrees. 8 bits for up to 2 metres, and one that says whether it hangs against a wall.
inline uint32_t pack_slack(uint32_t tangent, float slack) {
    const uint32_t s = uint32_t(clamp(abs(slack) * 127.5f, 0, 255) + 0.5f);
    return (tangent & ~0x001F001Eu) | (s & 15) << 1 | (s >> 4) << 16 | (slack < 0 ? 1u << 20 : 0u);
}
inline float unpack_slack(uint32_t tangent) {
    const float s = float((tangent >> 1 & 15) | (tangent >> 16 & 15) << 4) / 127.5f;
    return tangent >> 20 & 1 ? -s : s;
}

// Numbers of 16 bits, as graphics chips store them. For values up to 65,000. Those under 0.00006 become 0.
inline uint16_t pack_half(float v) {
    uint32_t b;
    std::memcpy(&b, &v, 4);
    const uint32_t sign = b >> 16 & 0x8000;
    b = (b & 0x7FFFFFFF) + 0x1000;  // Rounds to the nearest.
    if (b < 0x38800000) return uint16_t(sign);
    b = (b - 0x38000000) >> 13;
    return uint16_t(sign | (b < 0x7BFF ? b : 0x7BFF));
}
inline float unpack_half(uint16_t h) {
    const uint32_t size = h & 0x7FFF, b = uint32_t(h & 0x8000) << 16 | (size ? (size << 13) + 0x38000000 : 0);
    float v;
    std::memcpy(&v, &b, 4);
    return v;
}
inline packed_half4x16 pack_half4(float4 v) { return {pack_half(v.x), pack_half(v.y), pack_half(v.z), pack_half(v.w)}; }
inline float4 unpack_half4(packed_half4x16 v) { return {unpack_half(v.x), unpack_half(v.y), unpack_half(v.z), unpack_half(v.w)}; }

}  // namespace ph
