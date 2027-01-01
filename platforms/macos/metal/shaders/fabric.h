// The threads of cloth and the grain of leather on a Hunter's clothes, too fine for their own pictures. One small picture
// for each sheet of clothes says which fabric is where, and a set of squares that repeat holds the fabrics. Both are made
// in art/fabrics, where sheet.py says what the numbers mean. Change page.js there together with this.
#pragma once
#include "common.h"

struct Threads {
    float2 slope = 0;  // How steep they are, to the right and up on the sheet.
    float light = 1;   // How much lighter they are than the cloth.
};

inline Threads threads_at(float2 uv, texture2d<float> where, texture2d_array<float> squares, sampler repeating) {
    constexpr sampler exact(filter::nearest, address::repeat);
    const float2 dx = dfdx(uv), dy = dfdy(uv);
    const float3 q = round(where.sample(exact, uv, level(0)).xyz * 255);
    const float kind = floor(q.x / 8);
    if (kind < 1) return {};
    const float turn = q.y * (2 * M_PI_F / 256), strong = (q.x - kind * 8) / 7;
    const float2x2 round_it(float2(cos(turn), sin(turn)), float2(-sin(turn), cos(turn))), to = round_it * (q.z * 0.5f);
    const float3 s = squares.sample(repeating, to * uv, uint(kind) - 1, gradient2d(to * dx, to * dy)).xyz * 2 - 1;
    return {round_it * s.xy * strong, 1 + s.z * strong};
}
