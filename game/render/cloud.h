// A cloud of smoke as light goes through it. The air in it is worked out in play/smoke.h, on a coarse grid. Here a ray
// goes through that grid, and a noise that has moved along with the air gives the smoke its billows and torn edges. Like
// sprites.h, this is compiled into the shaders and into C++.
#pragma once
#include "core/shader_compat.h"
#include "render/sprites.h"
#ifndef __METAL_VERSION__
#include <vector>

#include "render/pack.h"
#endif

#define PH_MAX_CLOUDS 6
#define PH_CLOUD_NOISE 64  // Points along each side of the noise. It repeats.
#define PH_CLOUD_SUNS 48   // Places in a cloud where its sun is worked out.
#define PH_CLOUD_BEGINS 0.3f  // Smoke closer to the eye than this is not drawn, in metres.

PH_SHARED_BEGIN

struct GpuCloud {
    float4 low_cell;     // xyz the lowest corner of the grid, w how wide a cell is, in metres
    float4 cells_dense;  // xyz how many cells, w how much smoke hides in one metre
    float4 colour;       // rgb what it reflects, w how far it has thinned out, from 0 to 1
    float4 look;         // How many times the noise repeats in one metre, a number that makes each cloud different, its
                         // place in Scene::clouds, and how deep the folds between its billows are, in metres
    float4 from, to;     // xyz the corners of the part of the grid that has any smoke
};

// The light on a cloud. Directions are in the world.
struct CloudLight {
    float3 to_sun, sun;
    float3 above, below;     // Light from all around, divided by pi as stored light is.
    float3 flash_at, flash;  // The light of muzzle flashes and lamps, as if from one place.
    float shade_from, shade_middle, shade_to;  // How much sun gets past the walls around, where the ray enters the cloud, halfway, and where it leaves.
};

struct CloudSeen {
    float4 colour;  // Light already multiplied by opacity, and the opacity.
    float away;     // How far along the ray the smoke is, on average.
};

#ifdef __METAL_VERSION__
typedef texture3d<float> CloudGrid;
PH_FN float4 grid_at(CloudGrid g, float3 place) {
    constexpr sampler smooth_sampler(filter::linear, address::clamp_to_edge);
    return g.sample(smooth_sampler, place, level(0));
}
PH_FN float4 noise_at(CloudGrid g, float3 place) {
    constexpr sampler repeats(filter::linear, address::repeat);
    return g.sample(repeats, place, level(0));
}
#else
// The same for C++.
struct CloudGrid {
    int x = 0, y = 0, z = 0;
    const packed_half4x16* halves = nullptr;  // One of these two.
    const uint8_t* bytes = nullptr;           // Two for each cell.
    float4 cell(int i, int j, int k) const {
        const size_t at = (size_t(k) * size_t(y) + size_t(j)) * size_t(x) + size_t(i);
        if (halves) return unpack_half4(halves[at]);
        return {float(bytes[at * 2]) / 255, float(bytes[at * 2 + 1]) / 255, 0, 0};
    }
};
float4 grid_at(const CloudGrid& g, float3 place);
float4 noise_at(const CloudGrid& g, float3 place);
// Two bytes for each point: round billows, 1 in the middle of each, and finer ones. It is made once.
const std::vector<uint8_t>& cloud_noise();
inline CloudGrid noise_grid() { return {PH_CLOUD_NOISE, PH_CLOUD_NOISE, PH_CLOUD_NOISE, nullptr, cloud_noise().data()}; }

// What a renderer gets. The grids are those of the moment that is shown.
struct SmokeCloud {
    GpuCloud gpu;
    int across = 0, high = 0, deep = 0;
    std::vector<packed_half4x16> air;  // How far the air has moved, and how much smoke is in it.
    std::vector<uint8_t> light;        // Two for each cell: how much light gets there from the sun, and from above.
    std::vector<float> smoke;          // How much smoke is in each cell, for shows().

    CloudGrid air_grid() const { return {across, high, deep, air.data(), nullptr}; }
    CloudGrid light_grid() const { return {across, high, deep, nullptr, light.data()}; }
    // Roughly how much of something at `to` can be seen from `from`, from 0 to 1.
    float shows(float3 from, float3 to) const;
};
#endif

PH_FN float cloud_phase(float g, float towards) {
    float q = 1.f + g * g - 2.f * g * towards;
    return (1.f - g * g) / (q * sqrt(q));
}

// How thick the smoke is at one place, and how deep that place lies between the billows, or -1 if there is none near it.
PH_FN float2 cloud_density(PH_IN GpuCloud& c, CloudGrid air, float3 at, float3 low, float3 per_metre, CloudGrid noise) {
    float3 place = (at - low) * per_metre;
    float4 here = grid_at(air, place);
    float wear = c.colour.w, least = 0.01f + wear * 0.36f;
    if (here.w <= least) return float2(0.f, here.w < least * 0.3f ? -1.f : 0.f);
    // The noise has moved as far as the air has.
    float3 from = (at - float3(here.x, here.y, here.z)) * c.look.x + float3(1.f, 1.7f, 2.3f) * c.look.y;
    float4 n = noise_at(noise, from);
    // Where the noise is high the smoke lasts longest.
    float round = n.x * 0.58f + n.y * 0.24f - 0.30f, lasts = mix(0.62f, 0.95f, wear);
    if (here.w <= (1.f - saturate((round + 0.18f) * 2.2f)) * lasts + wear * 0.36f) return float2(0.f, 0.f);  // Whatever the finest noise says.
    float billow = saturate((round + noise_at(noise, from * 2.83f).y * 0.18f) * 2.2f);
    float large = saturate((n.x - 0.32f) * 2.0f);
    // Between the billows it is as if one were further out.
    float3 out = at - float3(c.from.x + c.to.x, c.from.y + c.to.y, c.from.z + c.to.z) * 0.5f;
    if (out.y < 0.f) out.y *= 0.15f;  // But never under the floor.
    float smoke = min(here.w, grid_at(air, place + out * ((1.1f - large) * c.look.w / max(length(out), c.look.w)) * per_metre).w);
    float much = saturate((smoke - (1.f - billow) * lasts - wear * 0.36f) / 0.62f);
    // It begins thin, so that its edges are soft.
    return float2(much * much * mix(1.f, 0.40f, wear) * saturate((1.f - wear) * 3.f), (1.f - billow) * (1.f - 0.6f * wear));
}

// The same without the finest billows and the folds, for what stands between a place and the sun.
PH_FN float rough_density(PH_IN GpuCloud& c, CloudGrid air, float3 at, float3 low, float3 per_metre, CloudGrid noise) {
    float4 here = grid_at(air, (at - low) * per_metre);
    float wear = c.colour.w;
    if (here.w <= 0.01f + wear * 0.36f) return 0.f;
    float4 n = noise_at(noise, (at - float3(here.x, here.y, here.z)) * c.look.x + float3(1.f, 1.7f, 2.3f) * c.look.y);
    float billow = saturate((n.x * 0.58f + n.y * 0.24f - 0.21f) * 2.2f), large = saturate((n.x - 0.32f) * 2.0f);
    float much = saturate((here.w - (1.f - billow) * mix(0.62f, 0.95f, wear) - wear * 0.36f - (1.f - large) * 0.30f) / 0.62f);
    return much * much * mix(1.f, 0.40f, wear) * saturate((1.f - wear) * 3.f);
}

// Follows a ray from `eye` along `way`, from `from` to `to`, both in metres. `start` is from 0 to 1 and different for
// neighbouring pixels, which hides the steps.
PH_FN CloudSeen see_cloud(PH_IN GpuCloud& c, CloudGrid air, CloudGrid light, CloudGrid noise, float3 eye, float3 way, float from, float to, float start, CloudLight l) {
    CloudSeen seen;
    seen.colour = float4(0.f, 0.f, 0.f, 0.f);
    seen.away = to;
    float3 low = float3(c.low_cell.x, c.low_cell.y, c.low_cell.z), cells = float3(c.cells_dense.x, c.cells_dense.y, c.cells_dense.z);
    float3 per_metre = float3(1.f, 1.f, 1.f) / (cells * c.low_cell.w);
    // Only the part of the ray that can meet smoke.
    float3 turned = float3(1.f, 1.f, 1.f) / float3(abs(way.x) > 1e-5f ? way.x : 1e-5f, abs(way.y) > 1e-5f ? way.y : 1e-5f, abs(way.z) > 1e-5f ? way.z : 1e-5f);
    float3 a = (float3(c.from.x, c.from.y, c.from.z) - eye) * turned, b = (float3(c.to.x, c.to.y, c.to.z) - eye) * turned;
    float3 first = min(a, b), last = max(a, b);
    from = max(from, max(first.x, max(first.y, first.z)));
    float end = min(last.x, min(last.y, last.z));
    to = min(to, end);
    if (to <= from) return seen;

    float cell = c.low_cell.w, dense = c.cells_dense.w;
    // By the whole way through the cloud, or the outline of what stands inside would show.
    float wear = c.colour.w, stride = max(cell * (0.60f + 0.90f * wear), (end - from) / 48.f);
    // Smoke that is nearly gone is too thin to shade itself.
    float shades = saturate((0.70f - wear) * 4.f);
    float towards = dot(way, l.to_sun);
    float ahead[4], share[4], thin[4];
    float bend = 0.45f, part = 1.f, deep = 1.f;
    for (int k = 0; k < 4; ++k) {
        ahead[k] = 0.75f * cloud_phase(bend, towards) + 0.25f * cloud_phase(-0.2f, towards);
        share[k] = part, thin[k] = deep;
        part *= 0.55f, deep *= 0.30f, bend *= 0.5f;
    }
    bool flash_matters = l.flash.x + l.flash.y + l.flash.z > 0.002f + 0.02f * (l.above.x + l.above.y + l.above.z);
    float left = 1.f, sum = 0.f, sum_away = 0.f;
    float3 colour = float3(0.f, 0.f, 0.f);
    for (float begins = from; begins < to; begins += stride) {
        // The last part ends right at what stands there. Otherwise neighbouring points would differ by a whole part.
        float part_long = min(stride, to - begins), t = begins + part_long * start;
        float3 at = eye + way * t, place = (at - low) * per_metre;
        float2 found = cloud_density(c, air, at, low, per_metre, noise);
        float density = found.x, fold = found.y;
        if (density <= 0.01f) {
            if (fold < 0.f) begins += stride;
            continue;
        }
        // Smoke right in front of this place, billows and all, and then what the grid knows about the rest of the way.
        float close = shades > 0.f ? rough_density(c, air, at + l.to_sun * (cell * 1.1f), low, per_metre, noise) * 2.4f * shades : 0.f;
        float4 beyond = grid_at(light, (at + l.to_sun * (cell * 1.9f) - low) * per_metre);
        // The grid of light holds what gets through, 1 for all, in a form that keeps the dark parts apart.
        float shade = close * cell * dense + (1.f / max(beyond.x, 0.02f) - 1.f) * 3.f * (1.f - 0.6f * wear);
        float sunny = 0.f;
        for (int k = 0; k < 4; ++k) sunny += share[k] * exp(-shade * thin[k]) * ahead[k];
        float sky = exp(-((1.f / max(beyond.y, 0.02f) - 1.f) * 3.f * 0.22f + density * cell * dense * 0.30f));
        // The folds between the billows lie deeper in the smoke, and light finds its way there less easily.
        float deep_in = exp(-0.95f * fold);
        sunny *= 1.35f * deep_in, sky *= 1.3f * deep_in * deep_in;
        float along = (t - from) / max(end - from, 1e-4f);
        float walls = along < 0.5f ? mix(l.shade_from, l.shade_middle, along * 2.f) : mix(l.shade_middle, l.shade_to, along * 2.f - 1.f);
        float high = place.y;
        float3 lit = l.sun * (sunny * walls * 0.34f) + l.above * (0.36f + 0.84f * sky) + l.below * (0.50f * saturate(1.f - high));
        float3 to_flash = l.flash_at - at;
        if (flash_matters) {
            // The smoke between here and there, from the grid alone.
            float away2 = dot(to_flash, to_flash);
            float hides_flash = grid_at(air, place + to_flash * (cell * 1.6f / sqrt(away2 + cell * cell)) * per_metre).w;
            lit = lit + l.flash * ((0.35f + 0.65f * exp(-hides_flash * hides_flash * dense * cell * 1.1f)) / (1.f + away2 * 2.f));
        }
        float hides = (1.f - exp(-density * dense * part_long)) * left;
        colour = colour + lit * hides;
        sum += hides, sum_away += hides * t;
        left -= hides;
        if (left < 0.025f) break;
    }
    if (sum < 1e-4f) return seen;
    seen.away = sum_away / sum;
    // What is nearly solid is made quite solid, so that nothing behind it needs to be drawn.
    float whole = min(sum * 1.028f, 1.f) / sum;
    seen.colour = float4(colour.x * c.colour.x * whole, colour.y * c.colour.y * whole, colour.z * c.colour.z * whole, sum * whole);
    return seen;
}

// --- A single puff: gun smoke, or the dust of a hit or a landing ---

// Too small and short for air of its own, so its place, size and wear come from play/effects.h. But it is just as deep
// as a cloud, and torn by the same noise. All in the frame of its sprite, with 1 for half its width.
PH_FN float puff_density(float3 at, float seed, float wear, CloudGrid noise) {
    float inside = 1.f - dot(at, at);
    if (inside <= 0.f) return 0.f;
    float3 from = at * (0.21f - 0.05f * wear) + float3(seed * 7.31f, seed * 4.17f - 0.10f * wear, seed * 5.77f);
    float4 n = noise_at(noise, from);
    float4 fine = noise_at(noise, from * 2.83f);
    float billow = saturate((n.x * 0.52f + n.y * 0.26f + fine.y * 0.22f - 0.30f) * 2.2f);
    float much = saturate((inside * 1.30f - (1.f - billow) * 0.90f - wear * 0.62f) / 0.62f);
    return much * much * saturate((1.f - wear) * 4.f);
}

// Without the finest billows.
PH_FN float rough_puff(float3 at, float seed, float wear, CloudGrid noise) {
    float inside = 1.f - dot(at, at);
    if (inside <= 0.f) return 0.f;
    float4 n = noise_at(noise, at * (0.21f - 0.05f * wear) + float3(seed * 7.31f, seed * 4.17f - 0.10f * wear, seed * 5.77f));
    float billow = saturate((n.x * 0.52f + n.y * 0.26f - 0.19f) * 2.2f), much = saturate((inside * 1.30f - (1.f - billow) * 0.90f - wear * 0.62f) / 0.62f);
    return much * much * saturate((1.f - wear) * 4.f);
}

PH_FN float4 shade_small_puff(float2 p, float4 colour, float softness, float seed, float wear, SpriteLight l, CloudGrid noise) {
    float r2 = dot(p, p);
    if (r2 >= 1.f) return float4(0.f, 0.f, 0.f, 0.f);
    // Thick smoke begins at once. Thin dust lets some light through even in its middle.
    float dense = mix(11.f, 4.5f, saturate(softness)), high = sqrt(1.f - r2), stride = high * 0.6f;
    float left = 1.f;
    float3 light = float3(0.f, 0.f, 0.f);
    for (int i = 0; i < 3; ++i) {
        float3 at = float3(p.x, p.y, high - stride * (float(i) + 0.4f));
        float density = puff_density(at, seed, wear, noise);
        if (density <= 0.004f) continue;
        float close = rough_puff(at + l.to_sun * 0.22f, seed, wear, noise);
        // What is further on towards the sun, as in an even ball.
        float along = dot(at, l.to_sun), beyond = max(sqrt(max(along * along + 1.f - dot(at, at), 0.f)) - along - 0.40f, 0.f) * (1.f - wear) * 0.20f;
        float shade = (close * 0.36f + beyond) * dense;
        float sunny = 0.55f * exp(-shade) + 0.30f * exp(-shade * 0.30f) + 0.15f * exp(-shade * 0.08f);
        float sky = saturate(dot(at, l.up) * 0.5f + 0.5f);
        float3 lit = l.sun * (sunny * 0.36f) + mix(l.below, l.above, sky) * (0.85f - 0.25f * density) + l.flash * (0.45f + 0.55f * smoothstep(-0.5f, 0.6f, dot(at, l.to_flash)));
        float hides = (1.f - exp(-density * dense * stride)) * left;
        light = light + lit * hides;
        left -= hides;
    }
    float a = (1.f - left) * colour.w;
    return float4(light.x * colour.x * colour.w, light.y * colour.y * colour.w, light.z * colour.z * colour.w, a);
}

PH_SHARED_END
