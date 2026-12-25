// Helpers used by several shaders.
#pragma once
#include "render/gpu_types.h"
#include "render/shading.h"

constant constexpr float kAirNear = 0.3f;

// Fine, even noise that hides banding (Jimenez 2014).
inline float screen_noise(float2 pixel) { return fract(52.9829189f * fract(dot(pixel, float2(0.06711056f, 0.00583715f)))); }

inline float2 spiral_point(int i, int count, float turn) {
    float r = sqrt((float(i) + 0.5f) / float(count)), a = float(i) * 2.39996323f + turn;
    return r * float2(cos(a), sin(a));
}

// Where opposite directions blend to nothing, any direction will do. Dividing by zero would spread black
// across the picture.
inline float3 unit_or(float3 v, float3 otherwise) {
    float d = dot(v, v);
    return d > 1e-12f ? v * rsqrt(d) : otherwise;
}
// How a direction turns with its object, which may be stretched more one way than another.
inline float3 turn_normal(float4x4 m, float3 n) {
    return m[0].xyz * (n.x / dot(m[0].xyz, m[0].xyz)) + m[1].xyz * (n.y / dot(m[1].xyz, m[1].xyz)) + m[2].xyz * (n.z / dot(m[2].xyz, m[2].xyz));
}

inline float2 octahedral_encode(float3 n) {
    n /= abs(n.x) + abs(n.y) + abs(n.z);
    float2 s = select(float2(-1), float2(1), n.xy >= 0);
    return n.z >= 0 ? n.xy : (1 - abs(n.yx)) * s;
}
inline float3 octahedral_decode(float2 e) {
    float3 n = float3(e, 1 - abs(e.x) - abs(e.y));
    float t = saturate(-n.z);
    n.xy += select(float2(t), float2(-t), n.xy >= 0);
    return normalize(n);
}

// The same functions are in render/pack.h.
inline float3 unpack_direction(uint p) { return octahedral_decode(unpack_snorm2x16_to_float(p)); }
inline uint pack_direction(float3 d) { return pack_float_to_snorm2x16(octahedral_encode(d)); }
inline uint pack_tangent(float3 d, uint side_bit) { return (pack_direction(d) & ~1u) | side_bit; }
inline float tangent_side(uint p) { return p & 1 ? -1.f : 1.f; }

// A list of pictures that any surface can pick from.
struct Picture {
    texture2d<float> image;
};
constexpr sampler kPictureSampler(filter::linear, mip_filter::linear, address::repeat, max_anisotropy(8));

// --- Stored bounce light ---
// Three small volumes, one for each colour. Each point holds the average light (x) and the
// direction it mostly comes from (yzw).
struct BounceLight {
    texture3d<float> red, green, blue;
};

inline float bounce_channel(float4 c, float3 n) {
    float average = max(c.x, 1e-5f);
    float strength = min(length(c.yzw), average * 0.98f);
    float3 d = strength > 1e-6f ? normalize(c.yzw) : n;
    float ratio = strength / average;
    float q = saturate(0.5f * (1 + dot(d, n))), p = 1 + 2 * ratio, a = (1 - ratio) / (1 + ratio);
    return average * (a + (1 - a) * (p + 1) * pow(q, p));
}

inline float3 bounce_position(float3 p, constant GpuFrame& f) {
    return ((p - f.gi_origin_spacing.xyz) / f.gi_origin_spacing.w + 0.5f) / f.gi_size.xyz;
}

// 0 where light is stored, rising to 1 three metres beyond. Distant hills are out in the open, and must not take
// their light from whatever stands at the edge of the map.
inline float in_the_open(float3 at, constant GpuFrame& f) {
    float3 past = max(max(-at, at - 1), 0.f) * f.gi_size.xyz * f.gi_origin_spacing.w;
    return saturate(max(past.x, max(past.y, past.z)) / 3);
}

// Diffuse light arriving at a surface facing `n`, already divided by pi.
inline float3 bounce_light(BounceLight v, float3 p, float3 n, constant GpuFrame& f) {
    constexpr sampler s(filter::linear, address::clamp_to_edge);
    float3 at = bounce_position(p + n * (0.6f * f.gi_origin_spacing.w), f);
    float3 light = float3(bounce_channel(v.red.sample(s, at, level(0)), n), bounce_channel(v.green.sample(s, at, level(0)), n),
                          bounce_channel(v.blue.sample(s, at, level(0)), n));
    float open = in_the_open(at, f);
    if (open > 0) light = mix(light, open_light(n, f.sun_direction.xyz, f.fill_zenith.xyz, f.fill_middle.xyz, f.fill_horizon.xyz, f.fill_ground.xyz, f.fill_glow.xyz), open);
    return light;
}
inline float3 bounce_average(BounceLight v, float3 p, constant GpuFrame& f) {
    constexpr sampler s(filter::linear, address::clamp_to_edge);
    float3 at = bounce_position(p, f);
    float3 light = float3(v.red.sample(s, at, level(0)).x, v.green.sample(s, at, level(0)).x, v.blue.sample(s, at, level(0)).x);
    float open = in_the_open(at, f);
    if (open > 0) light = mix(light, f.open_average.xyz, open);
    return light;
}

// --- Sun shadows ---
inline int cascade_for(float view_distance, constant GpuFrame& f) {
    for (int i = 0; i < PH_CASCADES; ++i)
        if (view_distance < f.cascade_far[i]) return i;
    return PH_CASCADES;
}

inline float sun_visible_hard(float3 p, float view_distance, depth2d_array<float> map, constant GpuFrame& f) {
    constexpr sampler s(filter::linear, address::clamp_to_edge, compare_func::less_equal);
    int c = cascade_for(view_distance, f);
    if (c == PH_CASCADES) return 1;
    float3 q = (f.shadow_matrix[c] * float4(p, 1)).xyz;
    return map.sample_compare(s, float2(q.x, -q.y) * 0.5f + 0.5f, uint(c), q.z, level(0));
}

// Soft edges that widen with distance from whatever casts the shadow.
inline float sun_visible_in(int c, float3 p, float3 n, float turn, depth2d_array<float> map, constant GpuFrame& f) {
    constexpr sampler compare(filter::linear, address::clamp_to_edge, compare_func::less_equal);
    constexpr sampler nearest(filter::nearest, address::clamp_to_edge);
    float texel = f.cascade_texel[c];
    float slope = 1 - saturate(dot(n, f.sun_direction.xyz));
    float3 lifted = p + n * texel * (0.8f + 2.2f * slope);
    float4x4 m = f.shadow_matrix[c];
    float3 q = (m * float4(lifted, 1)).xyz;
    float2 uv = float2(q.x, -q.y) * 0.5f + 0.5f;
    float to_uv = 1.f / (texel * 2048.f);
    float range = 1.f / length(float3(m[0][2], m[1][2], m[2][2]));
    float bias = texel * 0.6f / range;

    if (c >= 2) {  // This far away the changing softness cannot be seen, so use a fixed one.
        float lit = 0;
        for (int i = 0; i < 6; ++i)
            lit += map.sample_compare(compare, uv + spiral_point(i, 6, turn) * (1.6f * texel * to_uv), uint(c), q.z - bias, level(0));
        return lit / 6;
    }
    float search = max(0.16f, 3 * texel) * to_uv, total = 0, blockers = 0;
    for (int i = 0; i < 8; ++i) {
        // The first look is at the point itself, or the shadow of something thin, like a hat's brim, has bright specks in it.
        float d = map.sample(nearest, uv + (i ? spiral_point(i, 8, turn) * search : float2(0)), uint(c), level(0));
        if (d < q.z - bias) { total += d; ++blockers; }
    }
    if (blockers == 0) return 1;
    float gap = (q.z - total / blockers) * range;
    float width = clamp(gap * f.sun_direction.w, 1.3f * texel, 0.22f) * to_uv;
    if (blockers == 8) {
        // Almost certainly deep in shade. Four looks make sure, because a narrow gap can let the sun through.
        float any = 0;
        for (int i = 2; i < 16; i += 4)
            any += map.sample_compare(compare, uv + spiral_point(i, 16, turn) * width, uint(c), q.z - bias, level(0));
        if (any == 0) return 0;
    }
    float lit = 0;
    for (int i = 0; i < 16; ++i)
        lit += map.sample_compare(compare, uv + spiral_point(i, 16, turn) * width, uint(c), q.z - bias, level(0));
    return lit / 16;
}

inline float sun_visible(float3 p, float3 n, float view_distance, float2 pixel, depth2d_array<float> map, constant GpuFrame& f) {
    int c = cascade_for(view_distance, f);
    if (c == PH_CASCADES) return 1;
    float turn = screen_noise(pixel) * 6.2831853f;
    float lit = sun_visible_in(c, p, n, turn, map, f);
    // Fade into the next cascade over the last tenth, so there is no visible line.
    float edge = saturate((view_distance / f.cascade_far[c] - 0.9f) * 10);
    if (edge > 0 && c + 1 < PH_CASCADES) lit = mix(lit, sun_visible_in(c + 1, p, n, turn, map, f), edge);
    return lit;
}

// --- Sunlit air ---
inline float air_slice(float distance, constant GpuFrame& f) { return log(max(distance, kAirNear) / kAirNear) / log(f.air.w / kAirNear); }
inline float air_distance(float slice, constant GpuFrame& f) { return kAirNear * pow(f.air.w / kAirNear, slice); }

inline float3 through_air(float3 colour, float2 uv, float distance, texture3d<float> air, constant GpuFrame& f) {
    constexpr sampler s(filter::linear, address::clamp_to_edge);
    float4 a = air.sample(s, float3(uv, saturate(air_slice(distance, f))), level(0));
    return colour * a.w + a.xyz;
}

// The light surfaces get from the sky, and the sky the player sees. They are not the same picture.
inline float3 fill(float3 d, constant GpuFrame& f) {
    return fill_light(d, f.sun_direction.xyz, f.fill_zenith.xyz, f.fill_middle.xyz, f.fill_horizon.xyz, f.fill_ground.xyz, f.fill_glow.xyz);
}
inline float3 sky(float3 d, constant GpuFrame& f) {
    return visible_sky(d, f.sun_direction.xyz, f.sun_colour.xyz, f.sky_top.xyz, f.sky_low.xyz, f.sky_haze.xyz);
}

inline float3 lamp_light(GpuLight lamp, float3 p, thread float3& to_lamp) {
    float3 d = lamp.position_radius.xyz - p;
    float far2 = lamp.position_radius.w * lamp.position_radius.w, d2 = dot(d, d);
    if (d2 > far2) return 0;
    to_lamp = d / sqrt(max(d2, 1e-6f));
    float window = sq(saturate(1 - sq(d2 / far2)));
    return lamp.colour.xyz * (window / (d2 + 0.02f));
}
