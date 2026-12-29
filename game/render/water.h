// Water that is deep enough to swim in: its waves, the light they gather on the floor, and how colours fade in it. Like
// cloth.h, this is compiled into the shaders and the C++ tests.
//
// The waves are a sum of plain ones, so everything else follows from them exactly: which way the surface leans, and how it
// is curved. A curved surface works as a lens. Where it gathers the sun, the floor shows the bright net that everybody
// knows from swimming baths.
#pragma once
#include "core/shader_compat.h"

PH_SHARED_BEGIN

#define PH_WATER_WAVES 8
#define PH_WATER_MIRRORS 0.02f  // How much of the light water throws back when it is looked at from straight above.
#define PH_WATER_NET 0.55f      // The net is drawn as it lies this deep, times what a beam turns, and no sharper further down.

// How the surface leans at a place, in x and y, and how it is curved: along x, along z, and across, in z, w and `twist`.
PH_FN float4 water_shape(float2 at, float seconds, PH_THREAD float& twist) {
    // For each wave: x and z of its direction times 2 pi / its length, how high it is, and how fast it goes on. They are
    // 1.9 m to 0.56 m long, and none runs along another, so that no pattern comes back.
    const float4 waves[PH_WATER_WAVES] = {
        float4(3.0459f, 1.2878f, 0.07448f, 3.133f),
        float4(-3.7093f, 1.3189f, 0.05348f, 3.418f),
        float4(2.1955f, -4.1407f, 0.03840f, 3.729f),
        float4(1.4025f, 5.4003f, 0.02757f, 4.069f),
        float4(-5.5738f, -3.6126f, 0.01980f, 4.440f),
        float4(7.7979f, -1.3110f, 0.01421f, 4.844f),
        float4(-5.7908f, 7.4216f, 0.01021f, 5.285f),
        float4(-0.8848f, -11.1715f, 0.00733f, 5.767f),
    };
    float4 sum = float4(0.f, 0.f, 0.f, 0.f);
    twist = 0.f;
    // A slow push to and fro, which takes the last straight lines out of it.
    float2 p = float2(at.x + sin(at.y * 0.83f + seconds * 0.31f) * 0.2f, at.y + sin(at.x * 0.71f - seconds * 0.27f) * 0.2f);
    for (int i = 0; i < PH_WATER_WAVES; ++i) {
        float4 w = waves[i];
        float on = p.x * w.x + p.y * w.y - seconds * w.w + float(i) * 1.7f;
        float c = cos(on) * w.z, s = sin(on) * w.z;
        sum = sum + float4(w.x * c, w.y * c, -w.x * w.x * s, -w.y * w.y * s);
        twist -= w.x * w.y * s;
    }
    return sum;
}

// How much brighter than still water the sun makes a place that lies `deep` metres down. About 1 on average.
//
// A beam that comes in where the surface leans lands somewhere else. So this first looks for the place where the beam
// that lands here came in, by trying a few times, and then for how much the beams around it were drawn together.
PH_FN float water_net(float2 at, float seconds, float deep) {
    float d = PH_WATER_NET * (1.f - exp(-0.55f * deep));
    float twist;
    float2 from = at;
    for (int i = 0; i < 3; ++i) {
        float4 s = water_shape(from, seconds, twist);
        from = float2(from.x * 0.3f + 0.7f * (at.x - d * s.x), from.y * 0.3f + 0.7f * (at.y - d * s.y));
    }
    float4 s = water_shape(from, seconds, twist);
    float spread = abs((1.f + d * s.z) * (1.f + d * s.w) - d * d * twist * twist);
    return min(1.f / (spread + 0.12f), 5.f);
}

// How much of each colour is left after so many metres. Red goes first.
PH_FN float3 water_leaves(float metres) { return float3(exp(-0.42f * metres), exp(-0.065f * metres), exp(-0.045f * metres)); }

// How many metres of the way between two places lie in a box of water.
PH_FN float water_between(float3 from, float3 to, float3 lo, float3 hi) {
    float3 way = to - from;
    float3 safe = float3(abs(way.x) < 1e-5f ? 1e-5f : way.x, abs(way.y) < 1e-5f ? 1e-5f : way.y, abs(way.z) < 1e-5f ? 1e-5f : way.z);
    float3 a = (lo - from) / safe, b = (hi - from) / safe;
    float3 first = min(a, b), last = max(a, b);
    float in = max(max(first.x, first.y), max(first.z, 0.f)), out = min(min(last.x, last.y), min(last.z, 1.f));
    return max(out - in, 0.f) * length(way);
}

// How much of the light the surface mirrors, for how straight it is looked at from above, or from below through water.
PH_FN float water_mirrors(float straight, bool from_below) {
    float c = clamp(straight, 0.f, 1.f);
    if (from_below) {
        float bent = 1.777f * (1.f - c * c);
        if (bent >= 1.f) return 1.f;  // Everything but a round window overhead is a mirror.
        c = sqrt(1.f - bent);
    }
    float m = 1.f - c;
    return PH_WATER_MIRRORS + (1.f - PH_WATER_MIRRORS) * m * m * m * m * m;
}

PH_SHARED_END
