// The material maths. This header is compiled into the shaders and into the C++ tests, so every
// platform shades a surface the same way and the tests check the code the GPU really runs.
#pragma once
#include "core/shader_compat.h"

PH_SHARED_BEGIN

struct Surface {
    float3 position;
    float3 normal;
    float3 coat_normal;     // The clear coat's own, because varnish fills what is fine and lies smooth over it.
    float3 tangent;
    float3 view;            // Towards the camera.
    mediump3 diffuse;       // Light scattered back from inside the surface.
    mediump3 f0;            // Mirror colour seen straight on.
    mediump roughness;
    mediump anisotropy;     // Positive stretches highlights along the tangent.
    mediump coat;
    mediump coat_roughness;
    mediump3 sheen;
    mediump sheen_roughness;
    mediump3 subsurface;
    mediump subsurface_strength;
};

PH_FN float sq(float x) { return x * x; }
PH_FN float fifth_power(float x) { return sq(sq(x)) * x; }
PH_FN float luminance(float3 c) { return dot(c, float3(0.2126f, 0.7152f, 0.0722f)); }
// What part of a light to keep so that it never gets above `most`. Up to half of that it changes next to nothing.
PH_FN float held_back(float light, float most) {
    float over = sq(light / max(most, 1e-4f));
    return 1.f / sqrt(sqrt(1.f + sq(over)));
}

// GGX highlight shape.
PH_FN float ggx_distribution(float n_h, float a) {
    float a2 = a * a;
    float d = (n_h * a2 - n_h) * n_h + 1.f;
    return a2 / (3.14159265f * d * d + 1e-7f);
}

// How much the tiny bumps hide each other, height-correlated Smith. Times n_l, which keeps it small enough for 16 bits.
PH_FN mediump ggx_visibility(mediump n_v, mediump n_l, mediump a) {
    mediump a2 = max(mediump(a * a), mediump(2e-4f)), one = 1;
    mediump gv = sqrt(n_v * n_v * (one - a2) + a2);
    mediump gl = sqrt(n_l * n_l * (one - a2) + a2);
    return mediump(0.5f) * n_l / max(mediump(n_l * gv + n_v * gl), mediump(1e-4f));
}

PH_FN float ggx_distribution_stretched(float n_h, float t_h, float b_h, float at, float ab) {
    float a2 = at * ab;
    float3 v = float3(ab * t_h, at * b_h, a2 * n_h);
    float w2 = a2 / (dot(v, v) + 1e-7f);
    return a2 * w2 * w2 * (1.f / 3.14159265f);
}

PH_FN mediump3 fresnel(mediump3 f0, mediump v_h) {
    mediump m = saturate(mediump(1) - v_h), m2 = m * m, f = m2 * m2 * m;
    return f0 + (mediump3(1) - f0) * f;
}

// Soft fuzz at grazing angles, for velvet and burlap.
PH_FN float sheen_distribution(float n_h, float roughness) {
    float inv = 1.f / max(roughness * roughness, 0.01f);
    float s2 = max(1.f - n_h * n_h, 0.0078125f);
    return (2.f + inv) * pow(s2, inv * 0.5f) / (2.f * 3.14159265f);
}
PH_FN float sheen_visibility(float n_v, float n_l) {
    return 1.f / (4.f * (n_l + n_v - n_l * n_v) + 1e-4f);
}

// How much light from all around the fuzz on cloth sends to the camera. The same fit that browser viewers
// use, so cloth looks here as it did when it was approved. Fits roughness from 0.25 up.
PH_FN float sheen_response(float roughness, float n_v) {
    float r = max(roughness, 0.25f);
    float a = -8.48f * r * r + 14.3f * r - 9.95f, b = 1.97f * r * r - 3.27f * r + 0.72f;
    return saturate(exp(a * n_v + b) + 0.1f * (r - 0.25f));
}

// How much of the surroundings a surface reflects overall, split into scale and offset on f0.
PH_FN float2 environment_response(float roughness, float n_v) {
    float rx = 1.f - roughness;
    float ry = -0.0275f * roughness + 0.0425f;
    float rz = -0.572f * roughness + 1.04f;
    float rw = 0.022f * roughness - 0.04f;
    float a = min(rx * rx, exp2(-9.28f * n_v)) * rx + ry;
    return float2(-1.04f * a + rz, 1.04f * a + rw);
}

// Light arriving from one direction and leaving towards the camera.
// `visible` is 1 in full light and 0 in full shadow.
// Only the shape of the highlight needs full precision: on a polished surface it is a thousand times brighter in
// the middle than next to it.
PH_FN float3 shade_light(Surface s, float3 to_light, float3 light, float visible) {
    float3 n = s.normal;
    float n_l_raw = dot(n, to_light);
    bool skin = s.subsurface_strength > mediump(0.01f);
    if (n_l_raw <= 0.f && !skin) return float3(0.f);
    float3 h = normalize(to_light + s.view);
    float n_h = saturate(dot(n, h));
    mediump one = 1, seen = mediump(visible);
    mediump n_l = mediump(saturate(n_l_raw));
    mediump n_v = max(mediump(abs(dot(n, s.view))), mediump(1e-3f));
    mediump v_h = mediump(saturate(dot(s.view, h)));

    // Diffuse. Skin lets light wrap past the shadow edge, red furthest, and glow through thin parts.
    mediump3 diffuse = s.diffuse * (n_l * seen);
    if (skin) {
        mediump3 wrap = s.subsurface * (mediump(0.5f) * s.subsurface_strength);
        mediump3 wrapped = saturate((mediump3(mediump(n_l_raw)) + wrap) / ((mediump3(1) + wrap) * (mediump3(1) + wrap)));
        mediump3 soft_visible = mix(mediump3(seen), mediump3(sqrt(seen)), mediump(0.6f) * s.subsurface_strength);
        mediump glow = mediump(saturate(dot(s.view, -normalize(to_light + n * 0.4f))));
        diffuse = s.diffuse * wrapped * soft_visible;
        diffuse = diffuse + s.subsurface * s.diffuse * (mediump(0.9f) * glow * glow * glow * s.subsurface_strength * seen);
    }
    diffuse = diffuse * mediump(1.f / 3.14159265f);

    // Main highlight.
    float a = max(float(s.roughness) * float(s.roughness), 0.002f);
    float d;
    if (abs(s.anisotropy) > mediump(0.01f)) {
        float3 b = cross(n, s.tangent);
        float at = max(a * (1.f + float(s.anisotropy)), 0.002f);
        float ab = max(a * (1.f - float(s.anisotropy)), 0.002f);
        d = ggx_distribution_stretched(n_h, dot(s.tangent, h), dot(b, h), at, ab);
    } else {
        d = ggx_distribution(n_h, a);
    }
    // Skin has a second, tighter lobe that gives the fine sheen on cheekbones and nose.
    if (skin) d = mix(d, ggx_distribution(n_h, max(a * 0.35f, 0.002f)), 0.18f);
    mediump3 f = fresnel(s.f0, v_h);
    float strength = d * float(ggx_visibility(n_v, n_l, mediump(a)) * seen);
    float3 result = float3(diffuse * (mediump3(1) - f)) + float3(f) * strength;

    // Cloth fuzz.
    mediump sheen_amount = max(s.sheen.x, max(s.sheen.y, s.sheen.z));
    if (sheen_amount > mediump(0)) {
        float fuzz = sheen_distribution(n_h, s.sheen_roughness) * sheen_visibility(n_v, n_l) * float(n_l * seen);
        result = result * (1.f - 0.4f * float(sheen_amount)) + float3(s.sheen) * fuzz;
    }

    // Clear varnish or glaze on top. What it reflects never reaches the layer below.
    if (s.coat > mediump(0)) {
        const float3 cn = s.coat_normal;
        mediump c_l = mediump(saturate(dot(cn, to_light))), c_v = max(mediump(abs(dot(cn, s.view))), mediump(1e-3f));
        float ca = max(float(s.coat_roughness) * float(s.coat_roughness), 0.002f);
        mediump m = one - v_h, m2 = m * m;
        mediump cf = (mediump(0.04f) + mediump(0.96f) * m2 * m2 * m) * s.coat;
        float coat = ggx_distribution(saturate(dot(cn, h)), ca) * float(cf * ggx_visibility(c_v, c_l, mediump(ca)) * seen);
        result = result * float(one - cf) + float3(coat);
    }
    return result * light;
}

// Light reaching a surface from `direction`, as the approved art book has it: blue above, pale lower
// down, warm at the horizon, and brighter near the sun.
PH_FN float3 fill_light(float3 direction, float3 sun_direction, float3 zenith, float3 middle, float3 horizon,
                        float3 ground, float3 glow) {
    float up = direction.y;
    float3 c = mix(horizon, middle, smoothstep(0.f, 0.28f, up));
    c = mix(c, zenith, smoothstep(0.22f, 0.85f, up));
    c = mix(ground, c, smoothstep(-0.10f, 0.04f, up));
    float s = saturate(dot(direction, sun_direction));
    return c + glow * (0.5f * pow(s, 6.f) + 2.2f * pow(s, 60.f));
}

// The same light arriving at a surface that faces `n`, with nothing in the way. Divided by pi.
PH_FN float3 open_light(float3 n, float3 sun_direction, float3 zenith, float3 middle, float3 horizon, float3 ground, float3 glow) {
    const float3 none = float3(0.f);
    const float3 average = (zenith + ground + 4 * fill_light(float3(1, 0, 0), sun_direction, zenith, middle, horizon, ground, none)) / 6.f;
    const float3 side = fill_light(n, sun_direction, zenith, middle, horizon, ground, none);
    return mix(average, side, 0.67f) + glow * (0.22f * saturate(dot(n, sun_direction)));
}

// How much more of its bounced light a room shows than it really would, as a painter lights a room, so that a corner is
// moody but never too dark to play in. `around` is how bright it is there and `open` how bright it is out in a street.
PH_FN float room_lift(float around, float open) { return clamp(sqrt(0.45f * open / max(around, 1e-4f)), 1.f, 4.f); }

// What the weapon in your own hands mirrors at least, in parts of the light out of doors: a wide soft light above, and
// little from below. Without it black steel would be a hole in the picture wherever it is dim. `up` is how far the
// mirrored direction points upwards.
PH_FN float light_on_weapon(float up) { return 0.6f + 3.2f * smoothstep(-0.1f, 0.9f, up); }

PH_FN float3 open_average(float3 sun_direction, float3 zenith, float3 middle, float3 horizon, float3 ground, float3 glow) {
    return (zenith + ground + 4 * fill_light(float3(1, 0, 0), sun_direction, zenith, middle, horizon, ground, float3(0.f))) / 6.f + glow * 0.055f;
}

// The sky as the player sees it: the spec's blues, with warm haze low down and around the sun.
PH_FN float3 visible_sky(float3 direction, float3 sun_direction, float3 sun_colour, float3 top, float3 low, float3 haze) {
    float up = max(direction.y, 0.f);
    float3 c = mix(haze, low, smoothstep(0.f, 0.30f, up));
    c = mix(c, top, smoothstep(0.20f, 0.90f, up));
    float s = saturate(dot(direction, sun_direction));
    return c + sun_colour * (0.05f * pow(s, 8.f) + 0.35f * pow(s, 180.f));
}

// ACES filmic curve: Stephen Hill's fit of the reference transform. Input and output are linear sRGB.
PH_FN float3 aces_filmic(float3 c) {
    float3 v = float3(dot(float3(0.59719f, 0.35458f, 0.04823f), c),
                      dot(float3(0.07600f, 0.90834f, 0.01566f), c),
                      dot(float3(0.02840f, 0.13383f, 0.83777f), c));
    float3 a = v * (v + float3(0.0245786f)) - float3(0.000090537f);
    float3 b = v * (v * 0.983729f + float3(0.4329510f)) + float3(0.238081f);
    v = a / b;
    return saturate(float3(dot(float3(1.60475f, -0.53108f, -0.07367f), v),
                           dot(float3(-0.10208f, 1.10813f, -0.00605f), v),
                           dot(float3(-0.00327f, -0.07276f, 1.07602f), v)));
}

PH_SHARED_END
