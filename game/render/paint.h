// How weapons and gloves are painted. A finish is not a picture for one weapon: these rules work out every
// point of it from the bare material, the finish, how worn it is and its pattern number. The graphics chip
// runs them once for each texel when a weapon is loaded, and the tests run the same code.
//
// Drawing a painted surface takes these steps for each texel its triangles cover in the texture layout:
//   1. paint_spot() with the point, the marks and the detail pictures there. Read both at paint_level().
//   2. Read the artwork at paint_art_place(), and paint_engraving_at() for engraved finishes, all at paint_art_level().
//   3. paint() gives the surface, and paint_normal() its fine relief from how `chip` changes to the next texel.
//   4. Store it as three pictures, laid out as Painted says.
//   5. Texels no triangle covers take the nearest covered one within 6, so no seams show from far away.
#pragma once
#include "core/shader_compat.h"
#ifndef __METAL_VERSION__
#include <cstdint>
#endif

PH_SHARED_BEGIN

#define PH_ZONES 9        // A weapon or a pair of gloves has this many areas with a material of their own.
#define PH_FADE_COLOURS 4

// What an area is made of.
#define PH_STUFF_STEEL 0
#define PH_STUFF_POLYMER 1
#define PH_STUFF_LEATHER 2
#define PH_STUFF_BRASS 3
#define PH_STUFF_DARK 4
#define PH_STUFF_RUBBER 5
#define PH_STUFF_BLUED 6      // Steel blackened in hot oil.
#define PH_STUFF_LAMINATE 7   // Plywood.
#define PH_STUFF_BAKELITE 8
#define PH_STUFF_PHOSPHATE 9  // The grey, dull coat of military steel.
#define PH_STUFF_ANODIZED 10
#define PH_STUFF_HIDE 11      // Grained leather.
#define PH_STUFF_SUEDE 12
#define PH_STUFF_NYLON 13
#define PH_STUFF_SKIN 14
#define PH_STUFF_NAIL 15
#define PH_STUFF_THREAD 16
#define PH_STUFF_CHROME 17
#define PH_STUFF_WALNUT 18

#define PH_FINISH_NONE 0
#define PH_FINISH_MURAL 1
#define PH_FINISH_CANDY 2     // Clear colour over polished metal.
#define PH_FINISH_PEARL 3     // Colour that depends on the angle.
#define PH_FINISH_PATINA 4
#define PH_FINISH_ENGRAVED 5
#define PH_FINISH_HYDRO 6     // Printed film.

#define PH_PATINA_HEAT 0
#define PH_PATINA_COPPER 1
#define PH_PATINA_RIPPLE 2

#define PH_FLIES 3            // Copies of its artwork on each weapon.
#define PH_PEARL_CHROME 1     // Coloured mirror chrome with lit artwork. Its shape.z and shape.w are the two lines below.
#define PH_CHROME_GAIN 2.0f   // It throws back more than plain metal would, which is what makes it look wet.
#define PH_CHROME_GLOW 0.55f  // How much of its own colour its artwork gives off.

// Lengths are millimetres and colours linear. On a weapon x runs along the barrel to the muzzle, y up and z
// to the side the empty cases fly to. On a glove x runs to the fingertips, y across the hand and z out of its back.
struct PaintRules {
    float4 axis[3];                    // From a vertex, in metres, to x, y and z.
    float4 zone_colour[PH_ZONES];      // rgb, and 1 where the finish covers the area.
    float4 fade[PH_FADE_COLOURS];      // rgb. The finish's own colours.
    float4 art;                        // How wide the artwork is and where its middle lies: x, y. Then 1 to mirror it on the far side, for words.
    float4 shape;                      // Where the muzzle is, half the thickness, and where the fade starts and ends.
                                       // For coloured chrome instead: above which height the body stays black, behind where the stock is chrome.
    float4 choice;                     // Wear from 0 to 1, the pattern, 1 for artwork made of tiles, 1 when it points to the fingertips.
    float4 flies[PH_FLIES];            // Coloured chrome: where each copy of the artwork goes (x, y), how far across, how it is turned in degrees.
    uint32_t zone_stuff[PH_ZONES];
    uint32_t finish, variant, glove, soot;  // `glove` and `soot` are 0 or 1.
    uint32_t unused[3];
};

struct PaintSpot {
    float3 at, normal;
    float2 uv;
    float3 step_right, step_up;  // To the next texel to the right, and to the next one up.
    int zone;
    float open;                  // 0 where light cannot reach.
    float edge, crevice;         // Rounded edges that hands rub are 1. Creases that hold dirt are 0.
    float2 cut;                  // The slope of engraved letters, pins and seams.
    float deep;                  // How far down in them this is.
};

// What the artwork shows at a spot. `engraved` is how deep it is cut there, one texel to the right, and one up.
struct PaintArt {
    float3 colour;
    float3 engraved;
};

// The finished surface. Three pictures hold it:
//   colour (sRGB): rgb, and in alpha how much the colour depends on the angle, see shifted_colour()
//   surface: red open, green rough, blue metal, alpha coat
//   normal: rgb the direction from paint_normal(), at half size plus a half, and in alpha coat_rough
struct Painted {
    float3 colour;
    float shift;
    float open, rough, metal;
    float coat, coat_rough;
    float chip;  // Where the finish has come off.
    float glow;  // How much light it gives off by itself. Coloured chrome keeps it in the colour's alpha, see shifted_glow().
};

// --- Small tools ---
PH_FN float3 paint_rgb(float4 v) { return float3(v.x, v.y, v.z); }
PH_FN float paint_fract(float v) { return v - floor(v); }
PH_FN float3 paint_fract(float3 v) { return float3(paint_fract(v.x), paint_fract(v.y), paint_fract(v.z)); }
PH_FN float3 paint_floor(float3 v) { return float3(floor(v.x), floor(v.y), floor(v.z)); }

// Evenly spread numbers from 0 to 1. No sine, because every graphics chip rounds large ones differently.
PH_FN float paint_hash(float3 p) {
    p = paint_fract(p * 0.3183099f + float3(0.71f, 0.113f, 0.419f)) * 17.f;
    return paint_fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
PH_FN float2 paint_hash2(float2 p) { return float2(paint_hash(float3(p.x, p.y, 0.5f)), paint_hash(float3(p.y, p.x, 7.5f))); }

PH_FN float paint_noise(float3 x) {
    float3 i = paint_floor(x), f = x - i;
    f = f * f * f * (f * (f * 6.f - float3(15.f)) + float3(10.f));
    float low = mix(mix(paint_hash(i), paint_hash(i + float3(1, 0, 0)), f.x), mix(paint_hash(i + float3(0, 1, 0)), paint_hash(i + float3(1, 1, 0)), f.x), f.y);
    float high = mix(mix(paint_hash(i + float3(0, 0, 1)), paint_hash(i + float3(1, 0, 1)), f.x), mix(paint_hash(i + float3(0, 1, 1)), paint_hash(i + float3(1, 1, 1)), f.x), f.y);
    return mix(low, high, f.z);
}
PH_FN float paint_clouds(float3 p) {
    float a = 0.5f, sum = 0;
    for (int i = 0; i < 5; ++i) {
        sum += a * paint_noise(p);
        p = p * 2.03f + float3(11.7f);
        a *= 0.5f;
    }
    return sum;
}
// The distance to the nearest of many scattered dots, such as pores or hammer blows. 0 in the middle of one.
PH_FN float paint_dent(float3 p) {
    float3 i = paint_floor(p), f = p - i;
    float nearest = 1;
    for (int x = -1; x <= 1; ++x)
        for (int y = -1; y <= 1; ++y)
            for (int z = -1; z <= 1; ++z) {
                float3 g = float3(float(x), float(y), float(z)), c = i + g;
                float3 dot_at = float3(paint_hash(c), paint_hash(c + float3(7.3f)), paint_hash(c + float3(3.9f))) * 0.7f + float3(0.15f);
                nearest = min(nearest, length(g + dot_at - f));
            }
    return nearest;
}

// --- Where things go ---
// Wraps the weapon like a sheet: flat on the sides, carried over the top and under the belly.
PH_FN float2 paint_sheet(PH_IN PaintRules& rules, float3 p, float3 n) {
    float side = n.y > 0.f ? 1.f : n.y < 0.f ? -1.f : 0.f;
    return float2(p.x, p.y + smoothstep(0.35f, 0.8f, abs(n.y)) * side * max(0.f, rules.shape.y - abs(p.z)));
}
PH_FN bool paint_is_chrome(PH_IN PaintRules& rules) { return rules.finish == PH_FINISH_PEARL && rules.variant == PH_PEARL_CHROME; }
// Where to read the artwork, from the bottom left, 0 to 1. Beyond that it repeats. Coloured chrome instead has a few
// copies of its own on flat sides, and reads the picture's bare corner everywhere else.
PH_FN float2 paint_art_place_up(PH_IN PaintRules& rules, float3 p, float3 n) {
    if (paint_is_chrome(rules)) {
        if (abs(n.z) > 0.6f)
            for (int i = 0; i < PH_FLIES; ++i) {
                const float4 f = rules.flies[i];
                const float high = f.z * 1.1636f, turn = f.w * 0.017453293f, c = cos(turn), s = sin(turn), x = p.x - f.x, y = p.y - f.y;
                const float2 q = float2(c * x - s * y, s * x + c * y);
                if (high > 0.f && max(abs(q.x), abs(q.y)) < high * 0.5f) return float2(q.x / (2.f * high) + 0.5f, q.y / high + 0.5f);
            }
        return float2(0.002f, 0.002f);
    }
    float2 q = paint_sheet(rules, p, n);
    if (rules.choice.w > 0.5f) q = float2(-q.y, q.x);
    q = float2(q.x - rules.art.y, q.y - rules.art.z);
    if (rules.art.w > 0.5f && p.z < 0.f) q.x = -q.x;
    return float2(q.x / rules.art.x + 0.5f, q.y / (rules.art.x * 0.5f) + 0.5f);
}
// The same from the top left, as pictures are stored.
PH_FN float2 paint_art_place(PH_IN PaintRules& rules, float3 p, float3 n) {
    float2 q = paint_art_place_up(rules, p, n);
    return float2(q.x, 1.f - q.y);
}
// Which of the three places for PaintArt::engraved: 0 the spot, 1 the texel to the right, 2 the one up.
PH_FN float2 paint_engraving_at(PH_IN PaintRules& rules, PaintSpot s, int which) {
    return paint_art_place(rules, which == 1 ? s.at + s.step_right : which == 2 ? s.at + s.step_up : s.at, s.normal);
}
// Which of a picture's smaller versions to read, so that fine lines are not skipped. 0 is the picture itself.
// `texels` is how many it has across, and `wanted` how many the painting has.
PH_FN float paint_level(float texels, float wanted) { return log2(max(texels / wanted, 1.f)); }
PH_FN float paint_art_level(PH_IN PaintRules& rules, PaintSpot s, float texels) {
    return paint_level(texels * max(length(s.step_right), length(s.step_up)), rules.art.x);
}
PH_FN bool paint_has_art(PH_IN PaintRules& rules) {
    return rules.finish == PH_FINISH_MURAL || rules.finish == PH_FINISH_ENGRAVED || rules.finish == PH_FINISH_HYDRO || paint_is_chrome(rules);
}

PH_FN float3 paint_point(PH_IN PaintRules& rules, float3 position) {
    float4 p = float4(position, 1.f);
    return float3(dot(rules.axis[0], p), dot(rules.axis[1], p), dot(rules.axis[2], p));
}
PH_FN float3 paint_direction(PH_IN PaintRules& rules, float3 v) {
    float4 d = float4(v, 0.f);
    return float3(dot(rules.axis[0], d), dot(rules.axis[1], d), dot(rules.axis[2], d));
}

// `at` and the steps come from paint_point(), `normal` from paint_direction(). `zone` is the vertex's own. Gloves
// have none: the blue of their marks says it, so read that one with no blending between texels.
PH_FN PaintSpot paint_spot(PH_IN PaintRules& rules, float3 at, float3 normal, float2 uv, float3 step_right, float3 step_up, int zone, float3 marks, float3 detail) {
    PaintSpot s;
    s.at = at;
    s.normal = normalize(normal);
    s.uv = uv;
    s.step_right = step_right;
    s.step_up = step_up;
    s.zone = zone;
    s.open = marks.x;
    s.edge = marks.y;
    s.crevice = marks.z;
    if (rules.glove != 0) {
        s.zone = int(marks.z * 10.2f + 0.5f);
        s.crevice = marks.x;
    }
    if (s.zone < 0 || s.zone >= PH_ZONES) s.zone = 0;
    s.cut = float2(detail.x - 0.50196f, detail.y - 0.50196f) * 3.2f;
    s.deep = saturate((detail.z - 0.50196f) * 5.f);
    s.open *= 1.f - 0.45f * s.deep;
    s.crevice *= 1.f - 0.8f * s.deep;
    return s;
}

// --- Bare materials: a relief in millimetres, and how each takes the light ---
// 1 on the threads that run across, 0 on those that run up.
PH_FN bool paint_weave_across(float2 u) {
    float sum = floor(u.x) + floor(u.y);
    return sum - 2.f * floor(sum * 0.5f) > 0.5f;
}
PH_FN float2 paint_weave_place(float2 uv) { return float2(uv.x, 1.f - uv.y) * (290.f / 0.95f); }  // The gloves' layout is 290 mm wide.
PH_FN float2 paint_weave_round(float2 u) { return float2(abs(paint_fract(u.x) - 0.5f) * 2.f, abs(paint_fract(u.y) - 0.5f) * 2.f); }

PH_FN float paint_stuff_height(uint stuff, int zone, float2 uv, float3 p) {
    switch (stuff) {
        case PH_STUFF_STEEL: return 0.0045f * paint_noise(p * float3(0.05f, 6.f, 6.f)) + 0.003f * paint_noise(p * float3(0.02f, 2.2f, 2.2f));
        case PH_STUFF_POLYMER: return 0.035f * paint_noise(p * 1.7f);
        case PH_STUFF_LEATHER: return -0.16f * smoothstep(0.55f, 0.1f, paint_dent(p * 0.42f)) + 0.02f * paint_noise(p * 1.4f);
        case PH_STUFF_RUBBER: return 0.03f * paint_noise(p * 1.2f);
        case PH_STUFF_BLUED: return 0.007f * paint_noise(p * float3(0.25f, 2.6f, 2.6f)) + 0.012f * paint_noise(p * 0.55f);
        case PH_STUFF_LAMINATE:
            return 0.05f * paint_noise(p * float3(0.035f, 1.5f, 1.5f)) + 0.02f * paint_noise(p * float3(0.1f, 3.1f, 3.1f)) + 0.03f * paint_noise(p * 0.12f);
        case PH_STUFF_BAKELITE: return 0.02f * paint_noise(p * 0.35f) + 0.006f * paint_noise(p * 2.2f);
        case PH_STUFF_PHOSPHATE: return 0.022f * paint_noise(p * 2.6f);
        case PH_STUFF_ANODIZED: return 0.014f * paint_noise(p * 2.9f);
        case PH_STUFF_HIDE: {
            float small = paint_dent(p * 1.05f), large = paint_dent(p * 0.62f + float3(9.f));
            return -0.075f * smoothstep(0.62f, 0.12f, small) - 0.05f * smoothstep(0.6f, 0.1f, large) + 0.03f * paint_noise(p * 4.1f);
        }
        case PH_STUFF_SUEDE: return 0.05f * paint_noise(p * 3.6f) + 0.04f * paint_noise(p * 1.7f);
        case PH_STUFF_NYLON: {
            float2 u = paint_weave_place(uv), f = paint_weave_round(u);
            float across = paint_weave_across(u) ? f.y : f.x;
            return 0.10f * (1.f - across * across * across);
        }
        case PH_STUFF_SKIN:
            return -0.035f * smoothstep(0.5f, 0.1f, paint_dent(p * 1.3f)) + 0.05f * paint_noise(p * float3(0.22f, 1.1f, 1.1f)) + 0.06f * paint_noise(p * 0.3f);
        case PH_STUFF_NAIL: return 0.012f * paint_noise(p * float3(0.2f, 1.8f, 0.2f));
        case PH_STUFF_THREAD: return 0.06f * paint_noise(p * 3.2f);
        case PH_STUFF_CHROME: return 0.004f * paint_noise(p * 2.f);
        case PH_STUFF_WALNUT:
            if (zone == 2) p = float3(p.y, p.x, p.z);  // A handle that stands upright.
            return -0.05f * smoothstep(0.60f, 0.82f, paint_noise(p * float3(0.09f, 2.3f, 2.3f))) + 0.02f * paint_noise(p * float3(0.05f, 0.9f, 0.9f));
        default: return 0.f;
    }
}

PH_FN Painted paint_stuff(uint stuff, float3 tint, PaintSpot spot) {
    float3 p = spot.at;
    if (stuff == PH_STUFF_WALNUT && spot.zone == 2) p = float3(p.y, p.x, p.z);
    const float edge = spot.edge, crevice = spot.crevice;
    const float n = paint_clouds(p * 0.045f);
    Painted s;
    s.colour = tint;
    s.shift = 0;
    s.open = spot.open;
    s.rough = 0.5f;
    s.metal = 0;
    s.coat = 0;
    s.coat_rough = 0.3f;
    s.chip = 0;
    s.glow = 0;
    switch (stuff) {
        case PH_STUFF_STEEL:
            s.metal = 1;
            s.rough = 0.31f + 0.05f * paint_noise(p * float3(0.05f, 5.f, 5.f)) + 0.08f * (n - 0.5f);
            s.colour = s.colour * (0.94f + 0.12f * n);
            break;
        case PH_STUFF_POLYMER:
            s.rough = 0.52f + 0.08f * paint_noise(p * 1.7f);
            s.colour = s.colour * (0.92f + 0.16f * n);
            break;
        case PH_STUFF_LEATHER: {
            float pore = smoothstep(0.55f, 0.1f, paint_dent(p * 0.42f));
            s.colour = s.colour * (mix(1.08f, 0.72f, pore) * (0.84f + 0.32f * n));
            s.colour = mix(s.colour, s.colour * float3(1.55f, 1.4f, 1.25f), edge * 0.6f);
            break;
        }
        case PH_STUFF_BRASS:
            s.metal = 1;
            s.rough = 0.20f + 0.10f * n;
            s.colour = s.colour * mix(float3(0.45f, 0.34f, 0.30f), float3(1.f), smoothstep(0.15f, 0.85f, crevice));
            break;
        case PH_STUFF_DARK:
            s.metal = 0.3f;
            s.rough = 0.65f;
            break;
        case PH_STUFF_RUBBER:
            s.rough = 0.42f;
            s.colour = s.colour * (0.92f + 0.16f * n);
            break;
        case PH_STUFF_BLUED: {  // Dark oxide over metal, uneven where hands have polished it.
            float m = paint_clouds(p * 0.022f + float3(3.f)), h = paint_clouds(p * 0.16f);
            s.metal = 1;
            s.rough = 0.44f + 0.20f * (h - 0.5f) + 0.16f * (m - 0.5f) + 0.06f * (paint_noise(p * float3(0.12f, 2.8f, 2.8f)) - 0.5f);
            s.colour = s.colour * ((0.70f + 0.6f * m) * (0.84f + 0.32f * paint_noise(p * 1.9f)));
            s.colour = mix(s.colour, s.colour * float3(1.14f, 1.03f, 0.92f), smoothstep(0.45f, 0.75f, paint_clouds(p * 0.05f + float3(31.f))));
            break;
        }
        case PH_STUFF_LAMINATE: {  // Thin sheets of wood. Where the shape curves they show as contour lines.
            float z = p.z + 0.055f * p.y + 0.016f * p.x + 2.2f * (paint_clouds(p * float3(0.006f, 0.02f, 0.02f)) - 0.5f) + 0.35f * (paint_noise(p * float3(0.03f, 0.2f, 0.2f)) - 0.5f);
            float ply = z / 1.45f, id = floor(ply), f = ply - id;
            float tone = paint_hash(float3(id, 3.5f, 11.5f));
            float figure = paint_clouds(float3(p.x * 0.010f, p.y * 0.11f + id * 3.7f, id)), fibre = paint_noise(p * float3(0.05f, 2.4f, 2.4f));
            float glue = smoothstep(-0.02f, 0.09f, f) * smoothstep(1.02f, 0.91f, f);
            s.rough = 0.46f + 0.1f * fibre;
            s.colour = s.colour * (mix(0.80f, 1.14f, tone) * mix(0.66f, 1.26f, figure) * (0.86f + 0.24f * fibre));
            s.colour = s.colour * mix(float3(0.62f, 0.52f, 0.48f), float3(1.f), glue);
            s.colour = mix(s.colour, s.colour * float3(0.62f, 0.44f, 0.36f), 0.7f * smoothstep(0.5f, 0.78f, paint_clouds(p * float3(0.012f, 0.035f, 0.035f) + float3(17.f))));
            s.coat = 0.85f;
            s.coat_rough = 0.13f + 0.10f * paint_noise(p * 0.3f);
            break;
        }
        case PH_STUFF_BAKELITE: {  // Pressed resin with shredded cloth in it.
            float m = paint_clouds(p * 0.16f), v = paint_clouds(p * float3(0.5f, 0.22f, 0.5f) + float3(5.f));
            s.rough = 0.40f + 0.08f * m;
            s.colour = s.colour * mix(0.55f, 1.5f, smoothstep(0.25f, 0.72f, m));
            s.colour = mix(s.colour, s.colour * float3(1.9f, 1.7f, 1.2f), 0.55f * smoothstep(0.58f, 0.74f, v));
            s.colour = mix(s.colour, s.colour * 0.35f, smoothstep(0.64f, 0.76f, paint_clouds(p * 0.42f + float3(40.f))) * 0.7f);
            s.coat = 0.55f;
            s.coat_rough = 0.2f;
            break;
        }
        case PH_STUFF_PHOSPHATE: {
            float g = paint_noise(p * 2.6f);
            s.metal = 0.85f;
            s.rough = 0.60f + 0.1f * (g - 0.5f) + 0.08f * (n - 0.5f);
            s.colour = s.colour * ((0.82f + 0.36f * n) * (0.88f + 0.24f * g));
            break;
        }
        case PH_STUFF_ANODIZED: {
            float g = paint_noise(p * 2.9f);
            s.metal = 0.55f;
            s.rough = 0.52f + 0.08f * (g - 0.5f) + 0.08f * (n - 0.5f);
            s.colour = s.colour * (0.90f + 0.2f * n);
            break;
        }
        case PH_STUFF_HIDE: {  // Darker in the grain, polished on top.
            float a = smoothstep(0.62f, 0.12f, paint_dent(p * 1.05f)), b = paint_clouds(p * 0.07f);
            s.rough = 0.56f - 0.10f * a + 0.20f * (b - 0.5f) + 0.05f * paint_noise(p * 4.1f) - 0.16f * edge;
            s.colour = s.colour * (mix(0.78f, 1.10f, a) * (0.76f + 0.5f * b));
            s.colour = mix(s.colour, s.colour * float3(1.35f, 1.22f, 1.10f), edge * 0.55f);
            s.coat = 0.12f;
            s.coat_rough = 0.35f;
            break;
        }
        case PH_STUFF_SUEDE:
            s.rough = 0.93f;
            s.colour = s.colour * ((0.78f + 0.34f * paint_noise(p * 3.6f)) * (0.72f + 0.56f * paint_clouds(p * 0.09f)));
            s.colour = mix(s.colour, s.colour * 1.25f, edge * 0.5f);
            break;
        case PH_STUFF_NYLON: {
            float2 u = paint_weave_place(spot.uv), f = paint_weave_round(u);
            float across = paint_weave_across(u) ? f.y : f.x, h = 1.f - across * across;
            s.rough = 0.66f - 0.14f * h;
            s.colour = s.colour * ((0.62f + 0.5f * h) * (0.88f + 0.24f * n));
            break;
        }
        case PH_STUFF_SKIN: {  // Blood under the surface, freckles, and veins.
            float a = paint_clouds(p * 0.035f + float3(3.f)), b = paint_clouds(p * 0.21f), freckle = smoothstep(0.70f, 0.80f, paint_noise(p * 0.42f + float3(17.f)));
            s.rough = 0.50f + 0.10f * paint_noise(p * 1.3f) - 0.05f * b;
            s.colour = s.colour * mix(float3(0.90f, 0.80f, 0.76f), float3(1.08f, 1.05f, 1.03f), a) * (0.93f + 0.14f * b);
            s.colour = mix(s.colour, s.colour * float3(1.10f, 0.74f, 0.66f), 0.35f * smoothstep(0.45f, 0.8f, paint_clouds(p * 0.06f + float3(41.f))) + 0.30f * (1.f - crevice));
            s.colour = mix(s.colour, s.colour * float3(0.72f, 0.55f, 0.46f), freckle * 0.16f);
            float vein = smoothstep(0.06f, 0.f, abs(paint_clouds(p * float3(0.011f, 0.03f, 0.03f) + float3(8.f)) - 0.5f));
            s.colour = mix(s.colour, s.colour * float3(0.82f, 0.92f, 0.98f), vein * 0.25f);
            s.colour = mix(float3(dot(s.colour, float3(0.35f, 0.5f, 0.15f))), s.colour, 0.80f) * 0.74f;
            s.colour = s.colour * (1.f - 0.30f * smoothstep(0.45f, 0.12f, paint_dent(p * 1.3f)) - 0.12f * smoothstep(0.55f, 0.9f, paint_noise(p * 0.9f + float3(5.f))));
            s.coat = 0.05f;
            s.coat_rough = 0.45f;
            break;
        }
        case PH_STUFF_NAIL:
            s.rough = 0.34f;
            s.colour = s.colour * (0.92f + 0.16f * paint_noise(p * float3(0.2f, 1.8f, 0.2f)));
            s.coat = 0.35f;
            s.coat_rough = 0.2f;
            break;
        case PH_STUFF_THREAD:
            s.rough = 0.72f;
            s.colour = s.colour * (0.72f + 0.5f * paint_noise(p * float3(2.6f, 1.1f, 2.6f)));
            break;
        case PH_STUFF_CHROME:
            s.metal = 1;
            s.rough = 0.16f + 0.12f * n;
            s.colour = s.colour * mix(0.6f, 1.f, smoothstep(0.2f, 0.9f, crevice));
            break;
        case PH_STUFF_WALNUT: {  // Oiled: a long soft figure, dark growth lines and open pores.
            float3 q = p + float3(0.f, 5.f, 5.f) * ((paint_clouds(p * float3(0.006f, 0.012f, 0.012f)) - 0.5f) * 4.f);
            float figure = paint_clouds(q * float3(0.007f, 0.05f, 0.05f)), line = paint_clouds(q * float3(0.010f, 0.30f, 0.30f) + float3(11.f));
            float pore = smoothstep(0.60f, 0.82f, paint_noise(p * float3(0.09f, 2.3f, 2.3f))), fibre = paint_noise(p * float3(0.04f, 1.4f, 1.4f));
            s.rough = 0.50f + 0.12f * fibre;
            s.colour = s.colour * (mix(0.72f, 1.22f, smoothstep(0.25f, 0.75f, figure)) * mix(0.70f, 1.18f, smoothstep(0.28f, 0.66f, line)) * (0.88f + 0.2f * fibre));
            s.colour = mix(s.colour, s.colour * float3(0.40f, 0.30f, 0.25f),
                           0.75f * smoothstep(0.52f, 0.70f, paint_clouds(q * float3(0.005f, 0.10f, 0.10f) + float3(23.f))) * smoothstep(0.35f, 0.6f, line));
            s.colour = s.colour * (1.f - 0.42f * pore);
            s.colour = mix(s.colour, s.colour * float3(1.18f, 1.10f, 0.95f), edge * 0.4f);
            s.coat = 0.55f;
            s.coat_rough = 0.24f + 0.10f * paint_noise(p * 0.3f);
            break;
        }
        default: break;
    }
    return s;
}

// --- Finishes ---
PH_FN float3 paint_heat_colour(float t) {  // What heat leaves on steel, from straw to blue to grey.
    const float3 a = float3(0.80f, 0.74f, 0.60f), b = float3(0.80f, 0.47f, 0.15f), c = float3(0.42f, 0.11f, 0.30f);
    const float3 d = float3(0.06f, 0.16f, 0.72f), e = float3(0.16f, 0.46f, 0.92f), f = float3(0.62f, 0.70f, 0.74f);
    if (t < 0.18f) return mix(a, b, t / 0.18f);
    if (t < 0.36f) return mix(b, c, (t - 0.18f) / 0.18f);
    if (t < 0.5f) return mix(c, d, (t - 0.36f) / 0.14f);
    if (t < 0.72f) return mix(d, e, (t - 0.5f) / 0.22f);
    return mix(e, f, (t - 0.72f) / 0.28f);
}
PH_FN float paint_swirl(float3 p, float pattern) {
    float3 q = p * 0.016f + float3(pattern * 3.17f);
    float3 w = float3(paint_clouds(q), paint_clouds(q + float3(5.2f)), paint_clouds(q + float3(9.7f)));
    float3 r = float3(paint_clouds(q + w * 2.6f), paint_clouds(q + w * 2.6f + float3(3.1f)), 0.f);
    return paint_clouds(q * 1.2f + r * 2.9f);
}
PH_FN float paint_ripple(float3 p, float pattern) {
    float3 q = p * float3(0.02f, 0.03f, 0.03f) + float3(pattern * 2.3f);
    return abs(paint_fract(paint_clouds(q) * 9.f + p.y * 0.16f + 1.5f * paint_clouds(q * 3.f)) - 0.5f) * 2.f;
}
// Glazed tiles, 16 across the artwork and 8 up. 1 on a tile and 0 in the joint.
PH_FN float paint_tile(float2 art) {
    float m = max(abs(paint_fract(art.x * 16.f) - 0.5f), abs(paint_fract(art.y * 8.f) - 0.5f)) * 2.f;
    return 1.f - smoothstep(0.86f, 0.965f, m);
}
PH_FN float2 paint_tile_hash(float2 art) { return paint_hash2(float2(floor(art.x * 16.f), floor(art.y * 8.f))); }

PH_FN float3 paint_fade(PH_IN PaintRules& rules, float t) {
    t = saturate(t) * 3.f;
    if (t < 1.f) return mix(paint_rgb(rules.fade[0]), paint_rgb(rules.fade[1]), t);
    if (t < 2.f) return mix(paint_rgb(rules.fade[1]), paint_rgb(rules.fade[2]), t - 1.f);
    return mix(paint_rgb(rules.fade[2]), paint_rgb(rules.fade[3]), t - 2.f);
}

PH_FN float paint_finish_height(PH_IN PaintRules& rules, float3 p, float3 n, float engraved) {
    switch (rules.finish) {
        case PH_FINISH_MURAL: {
            if (rules.choice.z < 0.5f) return 0.022f * paint_noise(p * float3(0.22f, 0.8f, 0.8f));
            float2 art = paint_art_place_up(rules, p, n), h = paint_tile_hash(art);
            float2 f = float2(paint_fract(art.x * 16.f) - 0.5f, paint_fract(art.y * 8.f) - 0.5f);
            return 0.42f * paint_tile(art) + dot(float2(h.x - 0.5f, h.y - 0.5f), f) * 0.16f;  // No tile sits quite flat.
        }
        case PH_FINISH_CANDY: return 0.020f * paint_noise(p * float3(0.03f, 3.f, 3.f));
        case PH_FINISH_PEARL: return (rules.variant == PH_PEARL_CHROME ? 0.002f : 0.010f) * paint_noise(p * 1.3f);
        case PH_FINISH_PATINA:
            if (rules.variant == PH_PATINA_COPPER) return 0.55f * smoothstep(0.f, 0.62f, paint_dent(p * 0.105f + float3(rules.choice.y)));
            if (rules.variant == PH_PATINA_RIPPLE) return 0.05f * smoothstep(0.35f, 0.65f, paint_ripple(p, rules.choice.y));
            return 0.008f * paint_noise(p * 2.f);
        case PH_FINISH_ENGRAVED: return -0.32f * engraved + 0.012f * paint_noise(p * float3(0.03f, 3.2f, 3.2f));
        default: return 0.03f * paint_noise(p * 1.6f);
    }
}

PH_FN Painted paint_finish(PH_IN PaintRules& rules, PaintSpot spot, PaintArt art) {
    const float3 p = spot.at;
    const bool glove = rules.glove != 0;
    Painted s;
    s.colour = art.colour;
    s.shift = 0;
    s.open = spot.open;
    s.rough = 0.5f;
    s.metal = 0;
    s.coat = 0;
    s.coat_rough = 0.1f;
    s.chip = 0;
    s.glow = 0;
    if (rules.finish == PH_FINISH_MURAL) {
        s.rough = 0.42f + 0.08f * paint_noise(p * float3(0.22f, 0.8f, 0.8f));
        s.coat = 1;
        s.coat_rough = 0.09f;
        s.colour = s.colour * (0.93f + 0.14f * paint_clouds(p * float3(0.05f, 0.2f, 0.2f)));
        if (rules.choice.z > 0.5f) {
            float2 place = paint_art_place_up(rules, p, spot.normal);
            float on = paint_tile(place);
            s.colour = mix(float3(0.62f, 0.54f, 0.42f), s.colour * (0.88f + 0.22f * paint_tile_hash(place).x), on);
            s.coat = on;
            s.rough = mix(0.85f, 0.22f, on);
            s.coat_rough = 0.05f;
        }
    } else if (rules.finish == PH_FINISH_CANDY) {
        s.colour = paint_fade(rules, (p.x - rules.shape.z) / (rules.shape.w - rules.shape.z)) * (0.9f + 0.2f * paint_noise(p * float3(0.03f, 3.f, 3.f)));
        s.metal = 1;
        s.rough = 0.24f + 0.08f * paint_noise(p * float3(0.03f, 2.4f, 2.4f));
        s.coat = 1;
        s.coat_rough = 0.04f;
        s.shift = 1;
    } else if (paint_is_chrome(rules)) {  // Mirror chrome, with lit artwork that does not change colour.
        const float on = smoothstep(0.05f, 0.18f, max(art.colour.x, art.colour.z)), halo = smoothstep(0.002f, 0.05f, art.colour.x) * (1.f - on);
        // The anodizing runs in soft slanting bands from deep blue to a pale lilac, rounded edges catch the light and
        // hollows turn blue.
        const float band = 0.5f + 0.5f * sin(p.x * 0.034f + p.y * 0.075f + 5.f * paint_clouds(p * 0.012f));
        float3 metal = band < 0.5f ? mix(paint_rgb(rules.fade[0]), paint_rgb(rules.fade[1]), band * 2.f)
                                   : mix(paint_rgb(rules.fade[1]), paint_rgb(rules.fade[3]), pow(band * 2.f - 1.f, 1.1f));
        metal = mix(metal, paint_rgb(rules.fade[3]), 0.8f * smoothstep(0.10f, 0.55f, spot.edge));
        metal = mix(paint_rgb(rules.fade[0]), metal, mix(0.35f, 1.f, smoothstep(0.2f, 0.85f, spot.crevice)));
        s.colour = mix(mix(metal, float3(1.f, 0.05f, 0.45f), 0.6f * halo), art.colour, on);
        s.metal = 1.f - on;
        s.rough = mix(0.10f + 0.03f * paint_noise(p * 1.3f), 0.28f, on);
        s.coat = 1;
        s.coat_rough = 0.03f;
        s.shift = 0.55f * (1.f - on) * (1.f - halo);
        s.glow = max(on * art.colour.x, 0.5f * halo);
    } else if (rules.finish == PH_FINISH_PEARL) {
        s.colour = paint_rgb(rules.fade[0]);
        s.metal = 0.72f;
        s.rough = 0.30f + 0.05f * paint_noise(p * 1.3f);
        s.coat = 1;
        s.coat_rough = 0.05f;
        s.shift = 1;
    } else if (rules.finish == PH_FINISH_PATINA && rules.variant == PH_PATINA_HEAT) {
        float t = saturate((paint_swirl(p, rules.choice.y) - 0.27f) * 2.35f) * (glove ? 0.74f : 1.f);
        s.colour = paint_heat_colour(t) * (0.9f + 0.2f * paint_clouds(p * 0.3f));
        s.metal = 1;
        s.rough = 0.24f + 0.10f * paint_clouds(p * 0.12f);
        s.coat = 0.5f;
        s.coat_rough = 0.12f;
    } else if (rules.finish == PH_FINISH_PATINA && rules.variant == PH_PATINA_COPPER) {
        // Hammered copper, green where water stood.
        float d = paint_dent(p * 0.105f + float3(rules.choice.y));
        float green = smoothstep(0.44f, 0.66f, paint_clouds(p * 0.028f + float3(rules.choice.y * 1.7f)) + 0.34f * (1.f - spot.crevice) + 0.16f * smoothstep(0.4f, 0.8f, d) - 0.10f);
        float3 copper = float3(0.86f, 0.40f, 0.19f) * mix(1.1f, 0.62f, smoothstep(0.25f, 0.7f, d));
        s.colour = mix(copper, mix(float3(0.12f, 0.42f, 0.34f), float3(0.36f, 0.68f, 0.56f), paint_clouds(p * 0.35f)), green);
        s.metal = 1.f - 0.95f * green;
        s.rough = mix(0.26f, 0.72f, green);
        s.coat = 0.15f * (1.f - green);
        s.coat_rough = 0.2f;
    } else if (rules.finish == PH_FINISH_PATINA) {
        float m = smoothstep(0.35f, 0.65f, paint_ripple(p, rules.choice.y));
        s.colour = mix(float3(0.16f, 0.17f, 0.20f), float3(0.80f, 0.81f, 0.84f), m);
        s.metal = 1;
        s.rough = mix(0.46f, 0.20f, m);
        s.coat = 0.3f;
        s.coat_rough = 0.1f;
    } else if (rules.finish == PH_FINISH_ENGRAVED) {
        float line = smoothstep(0.35f, 0.65f, art.colour.x), rim = smoothstep(0.08f, 0.4f, art.colour.x) * (1.f - line);
        s = paint_stuff(glove ? PH_STUFF_HIDE : PH_STUFF_STEEL, paint_rgb(rules.fade[0]), spot);
        s.colour = mix(s.colour, paint_rgb(rules.fade[1]), line) * (1.f - 0.55f * rim);
        s.rough = mix(s.rough - 0.08f, 0.20f, line);
        s.metal = glove ? line : 1.f;
        s.coat = 0.35f;
        s.coat_rough = 0.08f;
    } else {
        s.rough = 0.62f + 0.08f * paint_noise(p * 1.6f);
        s.coat_rough = 0.5f;
    }
    if (glove) {  // On leather a finish is a dye, a foil or a print. It bends, and the grain shows through.
        float pore = smoothstep(0.62f, 0.12f, paint_dent(p * 1.05f));
        s.colour = s.colour * ((1.f - 0.28f * pore) * mix(0.62f, 1.f, smoothstep(0.1f, 0.9f, spot.crevice)));
        s.shift *= 0.85f;
        switch (rules.finish) {
            case PH_FINISH_MURAL: s.rough = 0.46f; s.coat = 0.35f; s.coat_rough = 0.32f; break;
            case PH_FINISH_CANDY: s.metal = 0.72f; s.rough = 0.34f + 0.12f * pore; s.coat = 0.9f; s.coat_rough = 0.12f; break;
            case PH_FINISH_PEARL: s.metal = 0.62f; s.rough = 0.38f + 0.12f * pore; s.coat = 0.7f; s.coat_rough = 0.20f; break;
            case PH_FINISH_PATINA: s.metal = 0.74f; s.rough = 0.40f + 0.14f * pore; s.coat = 0.30f; s.coat_rough = 0.28f; break;
            case PH_FINISH_ENGRAVED: s.coat = 0.15f; s.coat_rough = 0.35f; break;
            default: s.rough = 0.78f; break;
        }
    }
    return s;
}

// --- Wear ---
// Thin scuffs, gathered where the weapon gets knocked.
PH_FN float paint_scratches(float2 p, float amount) {
    float most = 0, where = smoothstep(0.42f, 0.66f, paint_clouds(float3(p.x * 0.018f, p.y * 0.018f, 5.3f)));
    for (int k = 0; k < 5; ++k) {
        float turn = 0.5f + float(k) * 0.71f, c = cos(turn), s = sin(turn), fine = k > 2 ? 2.3f : 1.f;
        float2 q = float2(c * p.x + s * p.y, c * p.y - s * p.x) * fine + float2(float(k) * 37.f);
        float2 cell = float2(q.x / 21.f, q.y / 2.6f), id = float2(floor(cell.x), floor(cell.y));
        float2 h = paint_hash2(id + float2(float(k) * 9.1f)), f = cell - id;
        float on = h.x >= 1.f - amount * (0.10f + 0.55f * where) ? 1.f : 0.f;
        float along = smoothstep(0.f, 0.3f, f.x - h.y * 0.5f) * smoothstep(0.f, 0.3f, 0.95f - h.x * 0.3f - f.x);
        most = max(most, on * along * (0.45f + 0.55f * h.y) * smoothstep(0.055f, 0.f, abs(f.y - 0.5f - (f.x - 0.5f) * (h.y - 0.5f) * 0.4f)));
    }
    return most;
}

PH_FN bool paint_covered(PH_IN PaintRules& rules, int zone) { return rules.finish != PH_FINISH_NONE && rules.zone_colour[zone].w > 0.5f; }
// Bare metal wears without a layer coming off it.
PH_FN bool paint_is_bare(PH_IN PaintRules& rules, int zone) {
    if (paint_covered(rules, zone)) return rules.glove == 0 && (rules.finish == PH_FINISH_PATINA || rules.finish == PH_FINISH_ENGRAVED);
    const uint stuff = rules.zone_stuff[zone];
    return stuff == PH_STUFF_STEEL || stuff == PH_STUFF_BRASS || stuff == PH_STUFF_DARK;
}

// What a spot is made of, and whether the finish covers it. Coloured chrome goes by the place on the weapon too: it
// takes a rifle's stock as well, and above the line between the two halves it leaves plain black.
struct PaintZone {
    bool covered;
    uint stuff;
    float3 tint;
};
PH_FN PaintZone paint_zone(PH_IN PaintRules& rules, PaintSpot spot) {
    PaintZone z;
    z.covered = paint_covered(rules, spot.zone);
    z.stuff = rules.zone_stuff[spot.zone];
    z.tint = paint_rgb(rules.zone_colour[spot.zone]);
    if (paint_is_chrome(rules) && rules.glove == 0) {
        if (spot.zone == 1 && spot.at.x < rules.shape.w) z.covered = true;
        if (spot.zone == 0 && spot.at.y > rules.shape.z) z.covered = false, z.stuff = PH_STUFF_ANODIZED, z.tint = float3(0.012f, 0.019f, 0.048f);
    }
    return z;
}

PH_FN Painted paint(PH_IN PaintRules& rules, PaintSpot spot, PaintArt art) {
    const float3 p = spot.at;
    const PaintZone zone = paint_zone(rules, spot);
    const uint stuff = zone.stuff;
    const bool covered = zone.covered, glove = rules.glove != 0, bare = paint_is_bare(rules, spot.zone);
    const bool oxide = !covered && (stuff == PH_STUFF_BLUED || stuff == PH_STUFF_PHOSPHATE || stuff == PH_STUFF_ANODIZED);
    const bool soft = !covered && !bare && !oxide && stuff != PH_STUFF_CHROME;
    const bool laminate = stuff == PH_STUFF_LAMINATE;
    const float edge = spot.edge, raw = rules.choice.x;
    const float w = raw < 0.15f ? raw / 0.15f * 0.32f : 0.32f + 0.68f * pow((raw - 0.15f) / 0.85f, 0.72f);

    const Painted base = paint_stuff(stuff, zone.tint, spot);
    Painted s = base;
    if (covered) s = paint_finish(rules, spot, art);

    // Chips start on rounded edges, then spread.
    const float grain = 0.62f * (paint_clouds(p * 0.085f + float3(4.f)) - 0.47f) + 0.42f * (paint_clouds(p * 0.42f) - 0.47f);
    const float limit = mix(1.20f, 0.20f, pow(w, 1.1f));
    float chip = smoothstep(limit, limit + 0.05f, pow(edge, 0.72f) * 1.15f + grain) * smoothstep(0.02f, 0.10f, w) * smoothstep(0.04f, 0.2f, edge);
    if (oxide) {  // A dark finish thins out where it is handled. It does not flake.
        float n1 = smoothstep(0.30f, 0.70f, paint_clouds(p * 0.11f + float3(9.f))), n2 = paint_clouds(p * 1.3f + float3(2.f)), e = pow(edge, mix(2.6f, 0.9f, w));
        float rub = e * (0.42f + 0.58f * n1) + 0.30f * (n2 - 0.5f) * e + 0.16f * (n1 - 0.45f) * smoothstep(0.35f, 1.f, w), low = 0.62f - 0.56f * pow(w, 0.6f);
        chip = smoothstep(low, low + 0.42f, rub) * mix(0.62f, 1.f, smoothstep(0.1f, 0.55f, w));
    }
    if (covered)
        chip = max(chip, smoothstep(0.70f, 0.73f, paint_clouds(p * float3(0.035f, 0.06f, 0.06f) + float3(21.f)) + 0.22f * max(0.f, w - 0.55f)) * smoothstep(0.55f, 0.95f, w));
    const float2 flat_place = paint_sheet(rules, p, spot.normal);
    const float scratch = paint_scratches(float2(flat_place.x, flat_place.y + p.z * 0.35f), 0.10f + w * 0.55f) * smoothstep(0.06f, 0.34f, w);
    const float dirt = (1.f - smoothstep(0.25f, 0.95f, spot.crevice)) * smoothstep(0.12f, 0.8f, w);
    const float soot = rules.soot != 0 ? smoothstep(rules.shape.x - 190.f, rules.shape.x - 8.f, p.x) * smoothstep(0.45f, 1.f, w) * (0.55f + 0.6f * paint_clouds(p * 0.06f)) : 0.f;

    // The sun fades it.
    const float fade = smoothstep(0.35f, 1.f, w) * (0.24f + 0.16f * spot.normal.y) * (bare || soft ? 0.3f : 1.f);
    s.colour = mix(s.colour, mix(float3(dot(s.colour, float3(0.3f, 0.6f, 0.1f))), float3(0.80f, 0.70f, 0.56f), 0.35f) * 1.05f, fade);
    s.shift *= 1.f - fade * 0.6f;
    s.coat *= 1.f - 0.75f * smoothstep(0.3f, 1.f, w);
    s.coat_rough += 0.38f * smoothstep(0.12f, 0.9f, w);
    s.rough = mix(s.rough, min(1.f, s.rough + 0.16f), smoothstep(0.3f, 1.f, w));

    // What shows underneath.
    float3 under = float3(0.60f, 0.60f, 0.62f) * (0.85f + 0.25f * paint_noise(p * float3(0.05f, 2.6f, 2.6f)));
    float under_metal = 1, under_rough = 0.34f;
    if (covered && spot.zone == 1 && rules.finish != PH_FINISH_CANDY) under = float3(0.20f, 0.19f, 0.20f), under_metal = 0, under_rough = 0.7f;
    if (oxide) {
        under = mix(float3(0.17f, 0.155f, 0.145f), mix(float3(0.30f, 0.285f, 0.27f), float3(0.62f, 0.61f, 0.60f), smoothstep(0.1f, 0.6f, w)), smoothstep(0.2f, 0.95f, chip)) *
                (0.85f + 0.25f * paint_noise(p * float3(0.05f, 2.6f, 2.6f)));
        under_rough = 0.30f;
    }
    if (soft) under = base.colour * (laminate ? float3(1.75f, 1.55f, 1.3f) : float3(1.7f)), under_metal = 0, under_rough = laminate ? 0.72f : 0.34f;
    if (glove && covered) {
        under = stuff == PH_STUFF_NYLON ? float3(0.36f, 0.33f, 0.27f) : float3(0.25f, 0.145f, 0.085f) * (0.7f + 0.6f * paint_noise(p * 1.4f));
        under_metal = 0, under_rough = 0.74f;
    }
    if (bare) under = mix(s.colour * 1.25f, float3(0.66f, 0.64f, 0.62f), 0.55f), under_rough = 0.22f;
    const float hit = bare ? max(smoothstep(0.1f, 0.8f, edge) * smoothstep(0.05f, 0.8f, w) * 0.7f, scratch * 0.35f) : max(chip, scratch * (soft ? 0.4f : 0.85f));
    s.colour = mix(s.colour, under, hit);
    s.metal = mix(s.metal, under_metal, hit);
    s.rough = mix(s.rough, under_rough, hit);
    s.coat *= 1.f - hit;
    s.shift *= 1.f - hit;
    s.glow *= 1.f - hit;

    // Hands polish it, then come tarnish, dirt and soot.
    if (soft) s.rough = mix(s.rough, s.rough * 0.72f, edge * smoothstep(0.05f, 0.3f, w));
    if (s.metal > 0.5f) s.colour = mix(s.colour, s.colour * float3(0.86f, 0.66f, 0.44f), 0.55f * smoothstep(0.2f, 0.8f, w) * (1.f - spot.crevice * 0.7f) * paint_clouds(p * 0.05f + float3(2.f)));
    const float fill = spot.deep * (0.35f + 0.5f * smoothstep(0.05f, 0.5f, w));
    s.colour = mix(s.colour, float3(0.035f, 0.028f, 0.024f), fill * 0.8f);
    s.rough = mix(s.rough, 0.8f, fill);
    s.coat *= 1.f - fill;
    s.metal *= 1.f - 0.7f * fill;
    s.colour = mix(s.colour, float3(0.10f, 0.07f, 0.05f), dirt * 0.72f);
    s.rough = mix(s.rough, 0.85f, dirt * 0.7f);
    s.metal *= 1.f - dirt * 0.6f;
    s.coat *= 1.f - dirt;
    s.colour = mix(s.colour, float3(0.025f, 0.022f, 0.022f), clamp(soot, 0.f, 0.88f));
    s.rough = mix(s.rough, 0.8f, clamp(soot, 0.f, 0.8f));
    s.coat *= 1.f - saturate(soot);

    s.colour = max(s.colour, float3(0.f));
    s.shift = saturate(s.shift);
    // The alpha of coloured chrome holds two things: above a half how much it shifts, below it how much it glows.
    if (paint_is_chrome(rules)) s.shift = saturate(0.5f + 0.5f * s.shift - 0.5f * s.glow * (1.f - dirt));
    s.rough = clamp(s.rough, 0.06f, 1.f);
    s.metal = saturate(s.metal);
    s.coat = saturate(s.coat);
    s.coat_rough = clamp(s.coat_rough, 0.04f, 1.f);
    s.chip = chip;
    return s;
}

PH_FN float paint_height(PH_IN PaintRules& rules, PaintSpot spot, float3 p, float engraved) {
    const PaintZone zone = paint_zone(rules, spot);
    const bool covered = zone.covered;
    if (covered && rules.glove == 0) return paint_finish_height(rules, p, spot.normal, engraved);
    float h = paint_stuff_height(zone.stuff, spot.zone, spot.uv, p);
    if (covered && rules.finish == PH_FINISH_ENGRAVED) h += paint_finish_height(rules, p, spot.normal, engraved) * 0.8f;
    return h;
}

// The way the surface faces, in the texture's own directions: x right, y up, z out. `chip_right` and `chip_up` are
// how much more has come off one texel to the right, and one up.
PH_FN float3 paint_normal(PH_IN PaintRules& rules, PaintSpot spot, PaintArt art, float chip, float chip_right, float chip_up) {
    const float right = max(length(spot.step_right), 1e-4f), up = max(length(spot.step_up), 1e-4f);
    const float h = paint_height(rules, spot, spot.at, art.engraved.x);
    const float left_on = 1.f - chip * 0.85f, rim = paint_is_bare(rules, spot.zone) ? 0.f : -0.05f;
    // A mirror shows the finest grain, so coloured chrome has it polished away.
    const float2 cut = paint_is_chrome(rules) ? spot.cut * smoothstep(0.05f, 0.2f, length(spot.cut)) : spot.cut;
    float x = (paint_height(rules, spot, spot.at + spot.step_right, art.engraved.y) - h) / right * left_on + chip_right * rim / right + cut.x;
    float y = (paint_height(rules, spot, spot.at + spot.step_up, art.engraved.z) - h) / up * left_on + chip_up * rim / up + cut.y;
    return normalize(float3(-clamp(x, -1.6f, 1.6f), -clamp(y, -1.6f, 1.6f), 1.f));
}

// --- Seen in the game ---
#define PH_SHIFT_NONE 0
#define PH_SHIFT_CANDY 1
#define PH_SHIFT_PEARL 2
#define PH_SHIFT_PEARL_HELD 3  // On the player's own weapon.
#define PH_SHIFT_CHROME 4
#define PH_SHIFT_CHROME_HELD 5

// The light a painted surface gives off, as a share of its colour. Only coloured chrome has any.
PH_FN float shifted_glow(int shift, float alpha) { return shift >= PH_SHIFT_CHROME ? saturate(1.f - 2.f * alpha) * PH_CHROME_GLOW : 0.f; }

// The bright streaks a mirror throws back, as light to add. They run slanted over flat faces and travel as the weapon
// moves. `rise` is how far above the middle of the view the surface is, as a tangent like `across`.
PH_FN float3 shifted_sheen(int shift, float alpha, float facing, float up, float across, float rise) {
    if (shift < PH_SHIFT_CHROME) return float3(0.f, 0.f, 0.f);
    const float run = 0.5f + 0.5f * sin(17.f * across + 26.f * rise + 5.f * facing + 4.f * up);
    return (float3(0.62f, 0.30f, 0.95f) * (0.22f * pow(run, 6.f)) + float3(1.f, 0.72f, 0.96f) * (0.30f * pow(run, 40.f))) *
           saturate(2.f * alpha - 1.f);
}

// The colour a painted surface has from here. `amount` is the alpha of its colour picture. `facing` is how squarely the
// smooth surface faces the camera, 0 to 1. `up` is how far its normal points up on screen, and `across` how far right
// of the middle of the view it is, as a tangent.
PH_FN float3 shifted_colour(float3 colour, int shift, float3 c0, float3 c1, float3 c2, float3 c3, float amount, float facing, float up, float across) {
    if (shift == PH_SHIFT_CANDY) {
        float k = mix(0.60f, 2.3f, pow(1.f - facing, 1.4f));
        return mix(colour, float3(pow(max(colour.x, 1e-4f), k), pow(max(colour.y, 1e-4f), k), pow(max(colour.z, 1e-4f), k)), amount);
    }
    if (shift >= PH_SHIFT_PEARL) {
        const bool chrome = shift >= PH_SHIFT_CHROME, held = shift == PH_SHIFT_PEARL_HELD || shift == PH_SHIFT_CHROME_HELD;
        if (chrome) amount = saturate(2.f * amount - 1.f);
        // A weapon in the player's hands is always far to the right and seen along its length. It is measured from there,
        // or all of it would have the last colour.
        float grazing = pow(1.f - facing, 0.72f);
        float t = held ? grazing * 0.6f + 1.2f * (across - 0.45f) + 0.15f : grazing * 1.45f + 1.5f * across + 0.16f;
        if (chrome) t = 0.42f + (held ? 0.9f * (across - 0.3f) : 1.1f * across) + 0.3f * up;
        t = saturate(chrome ? t : t + 0.12f * up) * 3.f;
        float3 seen = mix(colour, t < 1.f ? mix(c0, c1, t) : t < 2.f ? mix(c1, c2, t - 1.f) : mix(c2, c3, t - 2.f), amount);
        if (chrome) {  // Deep blue towards the edges, and a glint that travels as the weapon turns.
            seen = mix(seen, c0, 0.7f * smoothstep(0.45f, 0.95f, grazing) * amount);
            const float glint = pow(0.5f + 0.5f * sin(7.f * facing + 5.f * up + 3.f * across), 3.f);
            seen = mix(seen, mix(c3, float3(1.f, 0.66f, 0.92f), 0.5f), 0.75f * glint * amount);
            seen = seen * (1.f + 1.1f * glint * amount);
        }
        return chrome ? seen * (1.f + (PH_CHROME_GAIN - 1.f) * amount) : seen;
    }
    return colour;
}

PH_SHARED_END
