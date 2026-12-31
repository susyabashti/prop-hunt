// The world of the opening: a misty lake with painted hills, and the studio's logo lying on the water. Like shading.h, this
// header is compiled into the shaders and into the C++ tools. game/ui/opening.h says what happens when.
//
// Lengths in points are on a screen of 1440 x 900, those in the world in units of 100 points of the logo's drawing. The water is
// at height 0, the hills stand at the horizon, and the middle of the logo is at 0, 0.
#pragma once
#include "core/shader_compat.h"

PH_SHARED_BEGIN

#define PH_FILM_RINGS 10
#define PH_FILM_FOCAL 1400.f  // Points from the eye to the screen.
#define PH_FILM_LANE -15.f    // How far away the ninja runs.

struct GpuOpening {
    float4 seen;    // Left, top, width and height of what the screen shows, in points. 0, 0, 1440, 900 on one of that shape.
    float4 eye;     // Where the eye is, and how far it looks down, in radians.
    float4 world;   // Seconds, how far the hills have moved aside in points, their size, and how much out of focus they are.
    float4 runner;  // The height on the screen of the water at the ninja's feet, 0 for none. How far the red trail reaches. 1 to turn the colours round.
    float4 logo;    // 1 when it is there, 1 when its last stroke is too, how far it has gone from red to ivory, and its opacity on the ink.
    float4 rings[PH_FILM_RINGS];  // On the water: x, z, the second in which it began, and its strength. 2 and more is for the great one on the ink.
    float4 shade;   // The ninja's shadow: x, z, its size and its strength.
    float4 open;    // The hole in the dark through which the lake is seen first: its middle and radius in points.
    float4 ink;     // The ink that covers the lake.
    float4 gone;    // The hole through which the game is seen. w is the opacity of everything.
};

// One corner of what is drawn over the lake: the ninja, the splashes and the effects.
struct GpuFilmCorner {
#ifdef __METAL_VERSION__
    packed_float2 at;  // In points.
#else
    float2 at;
#endif
    uint colour;       // 0xAABBGGRR, as it is seen.
};

// A number from 0 to 1 for each whole x and y. In whole numbers, because graphics chips round fractions as they
// like: then two neighbours do not agree about the corner they share, and the ink gets hard edges.
PH_FN float film_hash(int32_t x, int32_t y) {
    uint32_t h = uint32_t(x) * 0x8da6b343u ^ uint32_t(y) * 0xd8163841u;
    h = (h ^ (h >> 15)) * 0x2c1b3c6du;
    h = (h ^ (h >> 12)) * 0x297a2d39u;
    return float((h ^ (h >> 15)) >> 8) * (1.f / 16777216);
}
PH_FN float film_noise_once(float x, float y) {
    const float left = floor(x), top = floor(y);
    const int32_t i = int32_t(left), j = int32_t(top);
    float u = x - left, v = y - top;
    u = u * u * (3 - 2 * u), v = v * v * (3 - 2 * v);
    return mix(mix(film_hash(i, j), film_hash(i + 1, j), u), mix(film_hash(i, j + 1), film_hash(i + 1, j + 1), u), v);
}
PH_FN float film_noise(float x, float y) {
    return (film_noise_once(x, y) + 0.55f * film_noise_once(x * 2.03f + 7, y * 2.03f + 7) + 0.3f * film_noise_once(x * 4.1f + 3, y * 4.1f + 3)) / 1.85f;
}

// How far a point is inside a blot of ink with a ragged edge, 0 to 1.
PH_FN float film_blot(float4 blot, float2 s) {
    if (blot.z <= 0) return 0;
    const float2 d = s - float2(blot.x, blot.y);
    const float far = length(d);
    const float2 a = d / max(far, 1.f);
    const float edge = (film_noise(a.x * 2.2f + 9 + blot.z * 0.002f, a.y * 2.2f + 9 + blot.z * 0.002f) - 0.5f) * min(90.f, blot.z * 0.4f) +
                       (film_noise(a.x * 17 + 30, a.y * 17 + 30) - 0.5f) * min(18.f, blot.z * 0.1f);
    return smoothstep(-1.2f, 1.2f, blot.z + edge - far);
}

// Where on the water, x and z, the eye looks through a point on the screen. Only below the horizon.
PH_FN float2 film_water(PH_IN GpuOpening& f, float2 s, float tilt, float level) {
    const float x = s.x - 720, y = 450 - s.y;
    const float down = max(PH_FILM_FOCAL * tilt - y * level, 1.f), far = f.eye.y / down;
    return float2(f.eye.x + x * far, f.eye.z - (PH_FILM_FOCAL * level + y * tilt) * far);
}

// `Pictures` has three: hills(place, blur) with the far ones in x and the near ones in y, logo(place, across, down) with all of
// it but the last stroke in x and that in y, where `across` and `down` are the steps to the next pixels, and ninja(place), what
// is drawn of the ninja so far, premultiplied.
template <class Pictures> PH_FN float film_hills(PH_IN GpuOpening& f, PH_THREAD const Pictures& look, float x, float y) {
    const float size = f.world.z;
    if (y < 0 || y * size > 558) return 0;
    const float u = x * size / 2880 + 0.5f, v = 1 - y * size / 560;
    return 1 - (1 - look.hills(float2(u + f.world.y * 0.5f / 2880, v), f.world.w).x) * (1 - look.hills(float2(u + f.world.y / 2880, v), f.world.w).y);
}
PH_FN float2 film_logo_place(float2 water) { return float2((water.x * 110 + 1024) / 2048, (water.y * 110 + 512) / 1024); }

// The colour at a point `s` of the screen, premultiplied. `pixel` is the size of a pixel in points.
template <class Pictures> PH_FN float4 film_colour(PH_IN GpuOpening& f, PH_THREAD const Pictures& look, float2 s, float pixel) {
    const float3 ivory = float3(255, 245, 225) / 255, red_ink = float3(216, 54, 32) / 255, black = float3(21, 20, 17) / 255;
    const float time = f.world.x, x = s.x - 720, y = 450 - s.y;
    const float grain = (film_hash(int32_t(floor(s.x * 1.5f)), int32_t(floor(s.y * 1.5f))) - 0.5f) * 0.035f + (film_noise(s.x * 0.05f, s.y * 0.9f) - 0.5f) * 0.035f;
    const float level = cos(f.eye.w), tilt = sin(f.eye.w);
    const float up = y * level - PH_FILM_FOCAL * tilt, ahead = PH_FILM_FOCAL * level + y * tilt;  // Of the direction to look in.
    const float2 w = film_water(f, s, tilt, level), wx = film_water(f, s + float2(pixel, 0), tilt, level), wy = film_water(f, s + float2(0, pixel), tilt, level);
    float dark = 0, red = 0;
    if (up >= 0) {
        dark = film_hills(f, look, PH_FILM_FOCAL * x / ahead, PH_FILM_FOCAL * up / ahead);
    } else {
        const float low = PH_FILM_FOCAL * -up / max(ahead, 1.f);
        const float down = length(wy - w);  // How much water a pixel shows from top to bottom.
        if (ahead > 0) {                                             // The hills, upside down.
            const float wave = film_noise(w.x * 1.2f, w.y * 2 + time * 0.7f) - 0.5f;
            const float hx = PH_FILM_FOCAL * x / ahead + wave * 28 * min(1.f, low / 90), hy = low + wave * 16 * min(1.f, low / 60);
            dark = max(film_hills(f, look, hx, hy), 0.7f * max(film_hills(f, look, hx, hy + 5), film_hills(f, look, hx, hy - 4))) * 0.5f * exp(-low / 420);
        }
        // Lines on the water, fewer where a pixel shows much of it.
        const float steep = smoothstep(0.1f, 0.8f, f.eye.w), calm = 1 / (1 + down * down * 30);
        const float line = film_noise(w.x * 0.35f + time * 0.10f, w.y * 2.6f + time * 0.05f), fine = film_noise(w.x * 0.35f * 3.7f - time * 0.2f, w.y * 2.6f * 3.7f + 4);
        dark = 1 - (1 - dark) * (1 - smoothstep(0.56f, 0.80f, line) * 0.24f * calm) * (1 - smoothstep(0.60f, 0.78f, fine) * 0.17f * calm) *
                       (1 - smoothstep(0.42f, 0.75f, film_noise(w.x * 0.10f + 3, w.y * 0.32f + 31)) * 0.20f * steep);
        dark = mix(dark, dark * 0.4f, exp(-low * low * 0.01f) * (1 - steep));
        for (int i = 0; i < PH_FILM_RINGS; ++i) {
            const float4 ring = f.rings[i];
            const float age = time - ring.z;
            if (age <= 0 || ring.w <= 0) continue;
            const float2 middle = float2(ring.x, ring.y);
            const float r = length(w - middle), g = max((abs(length(wx - middle) - r) + abs(length(wy - middle) - r)) * 0.9f, 0.012f);
            for (int k = 0; k < 3; ++k) {
                const float off = (r - (0.10f + age * 1.25f) * (1 - float(k) * 0.33f)) / g;
                dark = max(dark, ring.w * exp(-age * 1.9f) * (1 - 0.25f * float(k)) * exp(-off * off));
            }
        }
        const float sx = (w.x - f.shade.x) / f.shade.z, sy = (w.y - f.shade.y) / (f.shade.z * 0.5f);
        dark = max(dark, f.shade.w * exp(-(sx * sx + sy * sy)));
        // The sash paints the water, streaky as from a brush.
        if (f.runner.y > -90) {
            const float drift = (film_noise(w.x * 0.4f, time * 0.5f) - 0.5f) * 0.16f, off = abs(w.y - PH_FILM_LANE - drift), wide = 0.24f + 0.12f * film_noise_once(w.x * 0.8f, 1);
            red = (1 - smoothstep(wide - down, wide + down, off)) * (1 - smoothstep(f.runner.y - 0.25f, f.runner.y, w.x)) *
                  mix(1.f, 1 - smoothstep(0.50f, 0.72f, film_noise(w.x * 0.5f, w.y * 40)), 0.7f);
        }
        if (f.logo.x > 0) {
            const float hair = film_noise(w.x * 0.55f, w.y * 16) * 0.75f + film_noise(w.x * 1.6f, w.y * 34) * 0.25f, sway = 0.10f * (1 - f.logo.z) * (1 - f.ink.z / 2600);
            const float2 wave = float2(film_noise(w.x * 1.3f + time * 0.5f, w.y * 1.3f + time * 0.5f) - 0.5f, film_noise(w.x * 1.3f - time * 0.5f + 9, w.y * 1.3f - time * 0.5f + 9) - 0.5f) * sway;
            const float2 at = film_logo_place(w + wave), strokes = look.logo(at, film_logo_place(wx + wave) - at, film_logo_place(wy + wave) - at);
            red = max(red, f.logo.x * (strokes.x + strokes.y * f.logo.y) * mix(1.f, 1 - smoothstep(0.50f, 0.74f, hair), 0.85f));
        }
        if (f.runner.x > 0 && s.y > f.runner.x) {                    // The ninja, upside down.
            float cover = 0;
            const float wx1 = (film_noise(s.x * 0.004f, s.y * 0.11f + time * 3) - 0.5f) * 34, wy1 = (film_noise(s.y * 0.05f, time * 2) - 0.5f) * 10;
            for (int k = 0; k < 4; ++k) cover += look.ninja(float2((s.x + wx1 - f.seen.x) / f.seen.z, (2 * f.runner.x - s.y + float(k) * 4 - 6 + wy1 - f.seen.y) / f.seen.w)).w * 0.25f;
            dark = max(dark, cover * 0.36f * exp(-(s.y - f.runner.x) / 420));
        }
    }
    float3 colour = mix(mix(ivory, black, saturate(dark)), red_ink, red * 0.96f) * (1 + grain);
    const float4 ninja = look.ninja(float2((s.x - f.seen.x) / f.seen.z, (s.y - f.seen.y) / f.seen.w));
    colour = colour * (1 - ninja.w) + float3(ninja.x, ninja.y, ninja.z);
    if (f.runner.z > 0.5f) colour = mix(mix(ivory, black, smoothstep(0.15f, 0.75f, (colour.x + colour.y + colour.z) * 0.33f)), red_ink, smoothstep(0.2f, 0.45f, colour.x - colour.y));

    const float covered = film_blot(f.ink, s);
    if (covered > 0) {
        float3 b = black * (1 + grain * 2);
        for (int i = 0; i < PH_FILM_RINGS; ++i) {
            const float4 ring = f.rings[i];
            const float age = time - ring.z;
            if (ring.w < 2 || age <= 0) continue;
            const float2 middle = float2(ring.x, ring.y);
            const float r = length(w - middle), g = max((abs(length(wx - middle) - r) + abs(length(wy - middle) - r)) * 1.6f, 1e-4f);
            for (int k = 0; k < 4; ++k) {
                const float off = (r - (0.3f + age * 16) * (1 - 0.24f * float(k))) / g;
                b = mix(b, red_ink, 0.6f * exp(-age * 1.5f) * (1 - 0.18f * float(k)) * exp(-off * off));
            }
        }
        const float2 at = film_logo_place(w), strokes = look.logo(at, film_logo_place(wx) - at, film_logo_place(wy) - at);
        b = mix(b, mix(red_ink, ivory, f.logo.z), saturate(strokes.x + strokes.y) * f.logo.w);
        const float edge = covered * (1 - film_blot(float4(f.ink.x, f.ink.y, f.ink.z - 26, 0), s));
        colour = mix(colour, mix(b, red_ink, edge * (1 - f.logo.z)), covered);
    }
    if (f.open.z < 3000) colour = mix(black, colour, film_blot(f.open, s));
    if (f.gone.z <= 0) return float4(colour, 1) * f.gone.w;
    const float hole = film_blot(f.gone, s), rim = saturate(film_blot(float4(f.gone.x, f.gone.y, f.gone.z + 22, 0), s) - hole);
    return float4(mix(colour, red_ink, rim), 1) * ((1 - hole) * f.gone.w);
}

PH_SHARED_END
