// See-through things that are not solid shapes: smoke, dust, flames, sparkles, splashes and bullet marks.
// Each is one flat square, and the maths here gives it its look. Like shading.h, this header is compiled
// into the shaders and into the C++ tests. The page where effects are approved compiles it too, so what is
// approved there is what the game draws. Keep to words that exist in all three languages.
#pragma once
#include "core/shader_compat.h"

PH_SHARED_BEGIN

// What a square shows.
#define PH_SPRITE_PUFF 0    // A lump of smoke or dust, lit by the sun.
#define PH_SPRITE_WISP 1    // A thin strand of smoke along a direction.
#define PH_SPRITE_FLARE 2   // A star of light, where something is hit or bursts. Faces the eye.
#define PH_SPRITE_TONGUE 3  // The jet of fire right at a muzzle, along a direction.
#define PH_SPRITE_GLINT 4   // A sparkle with four points.
#define PH_SPRITE_GLOW 5    // A soft round light.
#define PH_SPRITE_STREAK 6  // A spark or a tracer along a direction, brightest at the front.
#define PH_SPRITE_RIPPLE 7  // Rings on water. Lies flat.
#define PH_SPRITE_SHOCK 8   // One quick ring. Lies flat.
#define PH_SPRITE_DROP 9    // A drop of liquid, drawn out along a direction.
#define PH_SPRITE_FIRE 10   // A ball of burning gas ahead of a muzzle. Faces the eye.
#define PH_SPRITE_MARK 11   // A bullet mark. Lies flat.
#define PH_SPRITE_SPOT 12   // A spot of spilled liquid. Lies flat.
#define PH_SPRITE_CLOUD 13  // Not a square: the place of a whole cloud among the others, see arrange_sprites and cloud.h.

#define PH_MARK_CHIP 0.56f  // How much of its square a bullet mark without cracks fills. Its edge is ragged.

struct GpuSprite {
    float4 at_size;  // xyz middle, w half its width in metres
    float4 along;    // xyz the direction it follows, or that its flat side faces, w half its length in metres
    float4 colour;   // rgb what it reflects, a opacity
    float4 glow;     // rgb light it gives off, w how soft its edge is
    float4 look;     // kind, wear from 0 whole to 1 gone, a number that makes each one different, turn in radians
};

// The light on a sprite, worked out once at its middle. Directions are in the sprite's own frame: right, up,
// and out of its front.
struct SpriteLight {
    float3 to_sun, sun;      // The sun, already dimmed by shadow.
    float3 up;               // Which way the sky is.
    float3 above, below;     // Light from all around, divided by pi as stored light is.
    float3 to_flash, flash;  // A muzzle flash or a bang close by.
};

struct SpriteFrame {
    float3 right, up, front;  // Length 1 each. `front` points at whoever sees it.
    float2 half_size;
};

// Which way a sprite faces.
PH_FN bool sprite_lies_flat(int kind) { return kind == PH_SPRITE_RIPPLE || kind == PH_SPRITE_SHOCK || kind == PH_SPRITE_MARK || kind == PH_SPRITE_SPOT; }
PH_FN bool sprite_follows(int kind) {
    return kind == PH_SPRITE_WISP || kind == PH_SPRITE_TONGUE || kind == PH_SPRITE_STREAK || kind == PH_SPRITE_DROP;
}

// Which ones give off light themselves. For the others, glow.xyz means something else or nothing.
PH_FN bool sprite_shines(int kind) {
    return kind == PH_SPRITE_FLARE || kind == PH_SPRITE_TONGUE || kind == PH_SPRITE_GLINT || kind == PH_SPRITE_GLOW || kind == PH_SPRITE_STREAK || kind == PH_SPRITE_SHOCK || kind == PH_SPRITE_FIRE;
}

PH_FN SpriteFrame sprite_frame(GpuSprite s, float3 eye, float3 camera_right, float3 camera_up) {
    int kind = int(s.look.x);
    float3 middle = float3(s.at_size.x, s.at_size.y, s.at_size.z), along = float3(s.along.x, s.along.y, s.along.z);
    float c = cos(s.look.w), d = sin(s.look.w);
    float3 right = camera_right, up = camera_up;
    SpriteFrame f;
    f.half_size = float2(s.at_size.w, s.at_size.w);
    if (sprite_lies_flat(kind)) {
        float3 aside = abs(along.y) < 0.9f ? float3(0.f, 1.f, 0.f) : float3(1.f, 0.f, 0.f);
        right = normalize(cross(aside, along));
        up = cross(along, right);
    } else if (sprite_follows(kind)) {
        float3 side = cross(along, eye - middle);
        float l = length(side);
        f.up = along;
        f.right = l > 1e-5f ? side / l : camera_right;
        f.front = cross(f.right, f.up);
        f.half_size = float2(s.at_size.w, s.along.w);
        return f;
    }
    f.right = right * c + up * d;
    f.up = up * c - right * d;
    f.front = cross(f.right, f.up);
    return f;
}

// Smoke is a ball and not a flat square: this far in front of its middle, for something that is `size` wide from
// there. So it wraps round what stands in it, and does not cut it in half. A sparkle comes forward too, or the ground
// would cut the points off one that lies on it.
PH_FN float sprite_bulge(int kind, float2 p, float size) {
    if (kind == PH_SPRITE_GLINT) return 0.7f * size;
    if (kind == PH_SPRITE_FIRE) return 0.6f * size * sqrt(saturate(1.f - dot(p, p)));
    return kind == PH_SPRITE_PUFF ? 0.8f * size * sqrt(saturate(1.f - dot(p, p))) : 0.f;
}

// How far from its middle a sprite can still show anything, as a part of its size. Smoke that wears away shrinks, and
// drawing only what is left of it saves much of its cost.
PH_FN float sprite_reach(int kind, float softness, float wear) {
    if (kind == PH_SPRITE_SPOT) return saturate(1.175f - 1.20f * wear);
    if (kind != PH_SPRITE_PUFF) return 1.f;
    float least = saturate((mix(0.26f, 1.01f + softness * 0.5f, wear) - softness * 0.5f - 0.40f) / 0.60f);
    return sqrt(1.f - least * least);
}

PH_FN float sprite_random(float n) {
    float v = sin(n * 12.9898f + 4.137f) * 43758.547f;
    return v - floor(v);
}

// Where in the billow picture a puff looks. The picture is wrapped round the ball, and rolls outwards as it wears.
PH_FN float2 billow_place(int kind, float2 p, float seed, float wear) {
    // Fire is ragged at its edges, so it shows more of the picture. It races outwards, or along the jet.
    if (kind == PH_SPRITE_FIRE) return p * (0.30f - 0.08f * wear) + float2(seed * 0.731f, seed * 0.417f);
    if (kind == PH_SPRITE_TONGUE) return float2(p.x * 0.22f + seed * 0.731f, p.y * 0.40f + seed * 0.417f - 0.25f * wear);
    float bulge = 0.30f + 0.10f * dot(p, p) - 0.05f * wear;
    return float2(p.x * bulge + seed * 0.731f + 0.06f * wear, p.y * bulge + seed * 0.417f - 0.10f * wear);
}

// How much a puff hides at one place. `r2` is the distance from its middle, squared. `h` and `slow` are the last two
// numbers of the billow picture there. Thin parts wear through first.
PH_FN float puff_cover(float r2, float h, float slow, float softness, float wear) {
    if (r2 >= 1.f) return 0.f;
    float solid = sqrt(1.f - r2) * 0.60f + h * 0.24f + slow * 0.16f;
    float cut = mix(0.26f, 1.01f + softness * 0.5f, wear);
    return smoothstep(cut - softness * 0.5f, cut + softness * 0.5f, solid) * saturate((1.f - r2) * mix(7.f, 1.1f, saturate(softness)));
}

// The first smoke, now only on the page where effects were approved. The game uses shade_small_puff in render/cloud.h.
// Soft cartoon steps of light: a sunny side, a shady side, and a brighter crest between.
// `billow` is the picture there: slope right, slope up, height, and a slower noise.
PH_FN float4 shade_puff(float2 p, float4 billow, float4 colour, float softness, float wear, SpriteLight l) {
    float r2 = dot(p, p);
    float alpha = puff_cover(r2, billow.z, billow.w, softness, wear);
    if (alpha <= 0.f) return float4(0.f, 0.f, 0.f, 0.f);
    float z = sqrt(1.f - r2), h = billow.z;
    float3 n = normalize(float3(p.x - billow.x * 0.55f, p.y - billow.y * 0.55f, z + 0.10f));
    float lit = dot(n, l.to_sun) + (h - 0.6f) * 0.30f;
    float steps = 0.05f + 0.55f * smoothstep(-0.12f, 0.22f, lit) + 0.40f * smoothstep(0.42f, 0.80f, lit);
    // Looking towards the sun, the thin edge glows.
    float behind = saturate(-l.to_sun.z), thin = 1.f - z;
    float through = 0.55f * behind * behind * thin * thin;
    float sky = saturate(dot(n, l.up) * 0.5f + 0.5f);
    float3 light = l.sun * ((steps + through) * (1.f / 3.14159265f)) + mix(l.below, l.above, sky) * (0.40f + 0.50f * h);
    light = light + l.flash * (0.25f + 0.75f * smoothstep(-0.25f, 0.45f, dot(n, l.to_flash)));
    float a = alpha * colour.w;
    return float4(float3(colour.x, colour.y, colour.z) * light * a, a);
}

// A strand of gun smoke. `p.y` runs along it.
PH_FN float4 shade_wisp(float2 p, float4 billow, float4 colour, float wear, SpriteLight l) {
    float across = p.x + (billow.w - 0.5f) * 0.9f * (0.3f + 0.7f * wear);
    float ends = saturate((1.f - abs(p.y)) * 1.8f), edge = saturate((1.f - abs(p.x)) * 3.f);
    float strand = exp(-across * across * mix(9.f, 3.f, wear)) * (0.55f + 0.45f * billow.z);
    float a = strand * ends * ends * edge * colour.w * (1.f - wear);
    float3 light = l.sun * (0.55f / 3.14159265f) + (l.above + l.below) * 0.5f + l.flash * 0.2f;
    return float4(float3(colour.x, colour.y, colour.z) * light * a, a);
}

// From a dull orange edge through yellow to white, as heat goes from 0 to 1.
PH_FN float3 flame_colour(float heat, float3 glow) {
    float3 edge = float3(1.f, 0.22f, 0.03f), middle = float3(1.f, 0.62f, 0.20f), core = float3(1.f, 0.94f, 0.78f);
    float3 c = mix(edge, middle, smoothstep(0.05f, 0.45f, heat));
    return mix(c, core, smoothstep(0.45f, 0.9f, heat)) * glow * (0.10f + 0.90f * heat * heat);
}

// Tongues of flame out of the muzzle, each of its own length. `points` is how many.
PH_FN float4 shade_flare(float2 p, float4 billow, float3 glow, float points, float seed, float wear) {
    float r = length(p);
    if (r >= 1.f) return float4(0.f, 0.f, 0.f, 0.f);
    float around = (atan2(p.y, p.x) / 6.2831853f + 0.5f) * points;
    float which = floor(around), part = around - which;
    float reach = 0.42f + 0.55f * sprite_random(which + seed * 17.f);
    float middle = 0.5f + 0.24f * (sprite_random(which * 3.f + seed * 31.f) - 0.5f);
    float away = part < middle ? (middle - part) / middle : (part - middle) / (1.f - middle);
    float edge = (0.17f + reach * pow(1.f - away, 1.7f)) * (0.80f + 0.36f * billow.z) * (1.f - 0.45f * wear);
    float inside = saturate(1.f - r / max(edge, 1e-3f));
    float heat = saturate(inside * 1.25f + 0.85f * exp(-r * r * 26.f));
    float a = smoothstep(0.f, 0.20f, inside) * (1.f - wear * wear);
    return float4(flame_colour(heat, glow) * a, a * 0.8f);
}

// Burning powder gas, as heat goes from 0 to 1: a dull red haze, then orange, then yellow, and white where it is hottest.
PH_FN float3 fire_colour(float heat) {
    float3 c = mix(float3(0.16f, 0.014f, 0.001f), float3(0.60f, 0.085f, 0.004f), smoothstep(0.f, 0.28f, heat));
    c = mix(c, float3(1.00f, 0.300f, 0.022f), smoothstep(0.25f, 0.62f, heat));
    return mix(c, float3(2.8f, 1.75f, 0.72f), smoothstep(0.55f, 1.08f, heat));
}

// A ball of fire. `hottest` is the heat in its middle, and `ragged` how far its edge is torn, both from 0 to 1. It burns
// out from its edges and its creases inwards.
PH_FN float4 shade_fire(float2 p, float4 billow, float3 glow, float hottest, float ragged, float wear) {
    float r2 = dot(p, p);
    if (r2 >= 1.f) return float4(0.f, 0.f, 0.f, 0.f);
    float ball = 1.f - r2;  // Rounder than the distance from its middle would be.
    float torn = (billow.w - 0.5f) * 1.25f + (billow.z - 0.62f) * 0.42f;
    float gas = ball * 1.12f + torn * (0.20f + 0.80f * ragged) - 0.14f - 0.95f * wear;
    float a = smoothstep(0.f, 0.70f, gas) * saturate(ball * 3.f) * saturate((1.f - wear) * 5.f);
    float heat = hottest * smoothstep(-0.05f, 0.95f, gas) * (1.f - 0.35f * wear);
    return float4(fire_colour(heat) * glow * a, a * 0.86f);
}

// The jet. `p.y` runs from the muzzle at -1 to its tip at 1.
PH_FN float4 shade_tongue(float2 p, float4 billow, float3 glow, float hottest, float wear) {
    float t = p.y * 0.5f + 0.5f;
    float wide = (0.16f + 0.84f * smoothstep(0.f, 0.50f, t)) * sqrt(max(1.f - t, 0.f));
    float across = (p.x + (billow.w - 0.5f) * 0.5f * t) / max(wide, 1e-3f);
    float gas = (1.f - across * across) * (1.05f - 0.55f * t) + ((billow.z - 0.62f) * 0.7f + (billow.w - 0.5f) * 0.6f) * t - 0.9f * wear;
    float a = smoothstep(0.f, 0.75f, gas) * saturate((1.f - p.y * p.y) * 6.f) * saturate((1.f - p.x * p.x) * 6.f) * saturate((1.f - wear) * 5.f);
    float heat = hottest * smoothstep(-0.05f, 0.85f, gas);
    return float4(fire_colour(heat) * glow * a, a * 0.86f);
}

// A clean star with four points and a little haze around it.
PH_FN float4 shade_glint(float2 p, float3 glow, float wear) {
    float2 q = float2(abs(p.x), abs(p.y));
    float star = sqrt(q.x) + sqrt(q.y);
    float body = 1.f - smoothstep(0.80f, 0.92f, star);
    float r2 = dot(p, p), edge = saturate(1.f - r2);
    float haze = 0.16f * exp(-r2 * 9.f) * edge;
    float core = exp(-r2 * 70.f);
    float a = (body + haze) * (1.f - wear);
    float3 c = mix(glow, float3(1.f, 1.f, 1.f) * max(glow.x, max(glow.y, glow.z)), core * 0.7f);
    return float4(c * a, 0.85f * body * (1.f - wear));  // It covers what is behind it, or white smoke would wash it out.
}

PH_FN float4 shade_glow(float2 p, float3 glow, float wear) {
    float r = saturate(1.f - length(p));
    float a = (0.25f * r * r + 0.75f * r * r * r * r * r) * (1.f - wear);
    return float4(glow * a, 0.f);
}

PH_FN float4 shade_streak(float2 p, float3 glow, float wear) {
    float t = p.y * 0.5f + 0.5f;
    float wide = 0.12f + 0.88f * t * saturate((1.f - t) * 9.f);
    float inside = saturate(1.f - abs(p.x) / wide);
    float a = inside * inside * t * t * saturate((1.f - t) * 14.f) * (1.f - wear);
    float3 c = mix(glow, float3(1.f, 1.f, 1.f) * max(glow.x, max(glow.y, glow.z)), 0.6f * inside * inside * t);
    return float4(c * a, 0.f);
}

// Two rings that thin out as they spread. The side towards the sun is bright, the far side dark, and foam on the
// first ring soon breaks up.
PH_FN float4 shade_ripple(float2 p, float4 billow, float4 colour, float wear, SpriteLight l) {
    float r = length(p);
    if (r >= 1.f || r < 1e-3f) return float4(0.f, 0.f, 0.f, 0.f);
    float thick = mix(0.13f, 0.06f, sqrt(wear)), ragged = (billow.w - 0.5f) * 0.08f;
    float a1 = (r - 0.80f + ragged) / thick, a2 = (r - 0.46f + ragged) / thick;
    float first = exp(-a1 * a1), second = 0.6f * exp(-a2 * a2);
    float slope = -2.f * (a1 * first + a2 * second);
    float2 way = p / r;
    float3 n = normalize(float3(way.x * -slope, way.y * -slope, 1.4f));
    float shine = smoothstep(0.80f, 0.97f, dot(n, normalize(l.to_sun + float3(0.f, 0.f, 0.8f))));
    float dark = saturate(-dot(n, l.to_sun) * 0.5f + 0.35f);
    float foam = smoothstep(0.50f, 0.95f, first * (0.25f + 1.1f * billow.w) + 0.12f - 0.8f * wear);
    float ring = saturate(first + second);
    float3 light = l.sun * (0.55f / 3.14159265f) + l.above * 0.9f;
    float3 water = l.above * (0.55f - 0.4f * dark) + l.sun * (0.30f * shine);
    float a = ring * mix(0.50f, 0.85f, foam) * colour.w * (1.f - wear * wear);
    return float4(mix(water, float3(colour.x, colour.y, colour.z) * light, foam) * a, a);
}

PH_FN float4 shade_shock(float2 p, float4 billow, float3 glow, float opacity, float wear) {
    float r = length(p);
    float thick = mix(0.20f, 0.05f, wear);
    float ring = smoothstep(1.f - thick * 2.f, 1.f - thick * 0.6f, r) * (1.f - smoothstep(1.f - thick * 0.6f, 1.f, r));
    float a = ring * (0.6f + 0.5f * billow.z) * (1.f - wear) * (1.f - wear) * opacity;
    return float4(glow * a, a * 0.25f);
}

// A drop: dark at its rim, bright where the sun comes out of the far side, with one sharp highlight.
PH_FN float4 shade_drop(float2 p, float4 colour, SpriteLight l) {
    float narrow = 1.f - 0.45f * saturate(-p.y);  // A tail behind it.
    float2 q = float2(p.x / narrow, p.y);
    float r2 = dot(q, q);
    if (r2 >= 1.f) return float4(0.f, 0.f, 0.f, 0.f);
    float3 n = float3(q.x, q.y, sqrt(1.f - r2));
    float through = smoothstep(-0.2f, 0.9f, -dot(n, l.to_sun) + 0.6f * n.z);
    float shine = smoothstep(0.965f, 0.99f, dot(n, normalize(l.to_sun + float3(0.f, 0.f, 1.f))));
    float3 body = float3(colour.x, colour.y, colour.z) * (l.sun * ((0.18f + 0.70f * through) / 3.14159265f) + mix(l.below, l.above, n.y * 0.5f + 0.5f) + l.flash * 0.5f);
    float edge = saturate((1.f - r2) * 5.f);
    float a = colour.w * edge;
    return float4(body * (0.55f + 0.45f * n.z) * a, a) + float4(l.sun * (shine * 0.30f * edge) + l.above * (shine * 0.6f * edge), 0.f);
}

// A bullet mark. `chip` and `hole` are how wide the broken surface and the hole in it are, as parts of the square, and
// `depth` is how dark the hole is. Where the square is wider than the chip needs, as in glass and glaze, cracks run
// through the rest. `fine` is the width of a pixel, so that a small hole far away does not flicker.
PH_FN float4 shade_mark(float2 p, float4 billow, float4 colour, float depth, float chip, float hole, float seed, float wear, float fine, SpriteLight l) {
    float r = length(p);
    if (r >= 1.f || r < 1e-4f) return float4(0.f, 0.f, 0.f, 0.f);
    float ragged = (billow.w - 0.5f) * 0.55f + (billow.z - 0.5f) * 0.22f;
    float broken = 1.f - smoothstep(chip * 0.89f - fine, chip * 1.11f + fine, r + ragged * 1.4f * chip);
    float edge = max(hole * 0.16f, fine);
    float dark = hole > 0.f ? (1.f - smoothstep(hole - edge, hole + edge, r + ragged * 0.7f * hole)) * depth : 0.f;
    float2 way = p / r;
    // The chipped bowl catches the sun on its far side.
    float bowl = smoothstep(hole * 0.7f, chip * 0.9f, r);
    float3 n = normalize(float3(-way.x * bowl, -way.y * bowl, 0.8f));
    float3 light = l.sun * (saturate(dot(n, l.to_sun)) / 3.14159265f) + l.above * 0.8f;
    float3 inside = float3(colour.x, colour.y, colour.z) * light * (0.45f + 0.35f * billow.z + 0.30f * bowl);
    float line = 0.f;
    if (chip < PH_MARK_CHIP * 0.95f) {
        float spokes = 9.f, around = (atan2(p.y, p.x) / 6.2831853f + 0.5f) * spokes;
        float which = floor(around), part = abs(around - which - 0.3f - 0.4f * sprite_random(which + seed * 9.f));
        float reach = 0.5f + 0.5f * sprite_random(which * 5.f + seed * 23.f);
        line = (1.f - smoothstep(0.012f, 0.03f + fine, part * r / spokes * 6.2831853f)) * (1.f - smoothstep(reach * 0.8f, reach, r));
    }
    // The bullet wipes its dirt off around the hole.
    float soot = 0.30f * (1.f - smoothstep(chip * 0.8f, chip * 1.5f, r)) * (hole > 0.f ? depth : 0.f);
    float a = max(max(broken, line * 0.7f), soot) * colour.w * (1.f - wear);
    float3 c = mix(float3(0.f, 0.f, 0.f), inside, max(broken, line)) * (1.f - 0.94f * dark);
    return float4(c * a, a);
}

// A puddle with a round edge that catches the sky. It dries from the outside in.
PH_FN float4 shade_spot(float2 p, float4 billow, float4 colour, float wear, SpriteLight l) {
    float r = length(p);
    float depth = 0.80f - r + (billow.w - 0.5f) * 0.75f - 1.20f * wear;
    float a = smoothstep(0.f, 0.05f, depth) * saturate((1.f - r) * 8.f) * colour.w;
    float edge = 1.f - smoothstep(0.02f, 0.16f, depth);
    float3 n = normalize(float3(p.x * edge * 1.4f, p.y * edge * 1.4f, 1.f));
    float shine = smoothstep(0.93f, 0.98f, dot(n, normalize(l.to_sun + float3(0.f, 0.f, 1.f))));
    float3 light = l.sun * ((0.25f + 0.45f * saturate(dot(n, l.to_sun))) / 3.14159265f) + l.above * 0.7f;
    return float4((float3(colour.x, colour.y, colour.z) * light + l.above * (0.03f + 0.22f * edge) + l.sun * (0.12f * shine)) * a, a);
}

// Everything above, chosen by kind. The result is light already multiplied by opacity, and the opacity, which
// is 0 for light that only adds. `fine` is how wide a pixel is, in parts of half the square.
PH_FN float4 shade_sprite(float2 p, float4 billow, GpuSprite s, float fine, SpriteLight l) {
    int kind = int(s.look.x);
    float wear = s.look.y, seed = s.look.z;
    float3 glow = float3(s.glow.x, s.glow.y, s.glow.z);
    if (kind == PH_SPRITE_PUFF) return shade_puff(p, billow, s.colour, s.glow.w, wear, l);
    if (kind == PH_SPRITE_WISP) return shade_wisp(p, billow, s.colour, wear, l);
    if (kind == PH_SPRITE_FLARE) return shade_flare(p, billow, glow, s.colour.x, seed, wear);
    if (kind == PH_SPRITE_TONGUE) return shade_tongue(p, billow, glow, s.colour.x, wear);
    if (kind == PH_SPRITE_FIRE) return shade_fire(p, billow, glow, s.colour.x, s.colour.y, wear);
    if (kind == PH_SPRITE_GLINT) return shade_glint(p, glow, wear);
    if (kind == PH_SPRITE_GLOW) return shade_glow(p, glow, wear);
    if (kind == PH_SPRITE_STREAK) return shade_streak(p, glow, wear);
    if (kind == PH_SPRITE_RIPPLE) return shade_ripple(p, billow, s.colour, wear, l);
    if (kind == PH_SPRITE_SHOCK) return shade_shock(p, billow, glow, s.colour.w, wear);
    if (kind == PH_SPRITE_DROP) return shade_drop(p, s.colour, l);
    if (kind == PH_SPRITE_SPOT) return shade_spot(p, billow, s.colour, wear, l);
    return shade_mark(p, billow, s.colour, s.glow.x, s.glow.y, s.glow.z, seed, wear, fine, l);
}

// How much of a sprite is left this close to a solid surface behind it, and this close to the eye. Without
// it, smoke would show a hard line where it meets a wall.
PH_FN float sprite_fade(int kind, float size, float gap, float eye_distance) {
    if (sprite_lies_flat(kind) && kind != PH_SPRITE_SHOCK) return 1.f;
    float near = saturate((eye_distance - 0.12f) / 0.45f);
    if (kind == PH_SPRITE_FLARE || kind == PH_SPRITE_TONGUE || kind == PH_SPRITE_STREAK) return 1.f;
    if (kind == PH_SPRITE_PUFF || kind == PH_SPRITE_GLOW || kind == PH_SPRITE_WISP) return near * saturate(gap / (size * 0.40f));
    if (kind == PH_SPRITE_GLINT) return near * saturate(gap / (size * 0.5f));
    if (kind == PH_SPRITE_FIRE) return saturate(gap / (size * 0.35f));  // Also right at the eye, where your own gun is.
    return near * saturate(gap / 0.02f + 0.5f);
}

// The brief warm rim on something that was just hit. `amount` runs from 1 at the hit to 0.
PH_FN float3 hit_glow(float n_v, float amount) {
    float edge = 1.f - saturate(n_v);
    return float3(1.f, 0.42f, 0.12f) * (amount * (0.12f + 11.f * edge * edge * edge));
}

PH_SHARED_END
