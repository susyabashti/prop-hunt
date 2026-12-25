// The material maths. This header is compiled into the shaders and into the C++ tests, so every
// platform shades a surface the same way and the tests check the code the GPU really runs.
#pragma once
#include "core/shader_compat.h"

PH_SHARED_BEGIN

struct Surface {
    float3 position;
    float3 normal;
    float3 tangent;
    float3 view;            // Towards the camera.
    float3 diffuse;         // Light scattered back from inside the surface.
    float3 f0;              // Mirror colour seen straight on.
    float roughness;
    float anisotropy;       // Positive stretches highlights along the tangent.
    float coat;
    float coat_roughness;
    float3 sheen;
    float sheen_roughness;
    float3 subsurface;
    float subsurface_strength;
};

PH_FN float sq(float x) { return x * x; }
PH_FN float fifth_power(float x) { return sq(sq(x)) * x; }
PH_FN float luminance(float3 c) { return dot(c, float3(0.2126f, 0.7152f, 0.0722f)); }

// GGX highlight shape.
PH_FN float ggx_distribution(float n_h, float a) {
    float a2 = a * a;
    float d = (n_h * a2 - n_h) * n_h + 1.f;
    return a2 / (3.14159265f * d * d + 1e-7f);
}

// How much the tiny bumps hide each other, height-correlated Smith.
PH_FN float ggx_visibility(float n_v, float n_l, float a) {
    float a2 = a * a;
    float gv = n_l * sqrt((-n_v * a2 + n_v) * n_v + a2);
    float gl = n_v * sqrt((-n_l * a2 + n_l) * n_l + a2);
    return 0.5f / (gv + gl + 1e-5f);
}

PH_FN float ggx_distribution_stretched(float n_h, float t_h, float b_h, float at, float ab) {
    float a2 = at * ab;
    float3 v = float3(ab * t_h, at * b_h, a2 * n_h);
    float w2 = a2 / (dot(v, v) + 1e-7f);
    return a2 * w2 * w2 * (1.f / 3.14159265f);
}

PH_FN float3 fresnel(float3 f0, float v_h) {
    float f = fifth_power(saturate(1.f - v_h));
    return f0 + (float3(1.f) - f0) * f;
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
PH_FN float3 shade_light(Surface s, float3 to_light, float3 light, float visible) {
    float3 n = s.normal;
    float n_l_raw = dot(n, to_light);
    bool skin = s.subsurface_strength > 0.01f;
    if (n_l_raw <= 0.f && !skin) return float3(0.f);
    float3 h = normalize(to_light + s.view);
    float n_l = saturate(n_l_raw);
    float n_v = max(abs(dot(n, s.view)), 1e-3f);
    float n_h = saturate(dot(n, h));
    float v_h = saturate(dot(s.view, h));

    // Diffuse. Skin lets light wrap past the shadow edge, red furthest, and glow through thin parts.
    float3 diffuse = s.diffuse * (n_l * visible);
    if (skin) {
        float3 wrap = s.subsurface * (0.5f * s.subsurface_strength);
        float3 wrapped = saturate((float3(n_l_raw) + wrap) / ((float3(1.f) + wrap) * (float3(1.f) + wrap)));
        float3 soft_visible = mix(float3(visible), float3(sqrt(visible)), 0.6f * s.subsurface_strength);
        float glow = saturate(dot(s.view, -normalize(to_light + n * 0.4f)));
        diffuse = s.diffuse * wrapped * soft_visible;
        diffuse = diffuse + s.subsurface * s.diffuse * (0.9f * glow * glow * glow * s.subsurface_strength * visible);
    }
    diffuse = diffuse * (1.f / 3.14159265f);

    // Main highlight.
    float a = max(s.roughness * s.roughness, 0.002f);
    float d;
    if (abs(s.anisotropy) > 0.01f) {
        float3 b = cross(n, s.tangent);
        float at = max(a * (1.f + s.anisotropy), 0.002f);
        float ab = max(a * (1.f - s.anisotropy), 0.002f);
        d = ggx_distribution_stretched(n_h, dot(s.tangent, h), dot(b, h), at, ab);
    } else {
        d = ggx_distribution(n_h, a);
    }
    // Skin has a second, tighter lobe that gives the fine sheen on cheekbones and nose.
    if (skin)
        d = mix(d, ggx_distribution(n_h, max(a * 0.35f, 0.002f)), 0.18f);
    float3 f = fresnel(s.f0, v_h);
    float3 specular = f * (d * ggx_visibility(n_v, n_l, a) * n_l * visible);
    float3 result = diffuse * (float3(1.f) - f) + specular;

    // Cloth fuzz.
    float sheen_amount = max(s.sheen.x, max(s.sheen.y, s.sheen.z));
    if (sheen_amount > 0.f) {
        float fuzz = sheen_distribution(n_h, s.sheen_roughness) * sheen_visibility(n_v, n_l) * n_l * visible;
        result = result * (1.f - 0.4f * sheen_amount) + s.sheen * fuzz;
    }

    // Clear varnish or glaze on top. What it reflects never reaches the layer below.
    if (s.coat > 0.f) {
        float ca = max(s.coat_roughness * s.coat_roughness, 0.002f);
        float cf = (0.04f + 0.96f * fifth_power(1.f - v_h)) * s.coat;
        float coat = cf * ggx_distribution(n_h, ca) * ggx_visibility(n_v, n_l, ca) * n_l * visible;
        result = result * (1.f - cf) + float3(coat);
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
