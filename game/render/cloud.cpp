#include "render/cloud.h"

#include <algorithm>
#include <array>
#ifndef __wasm__
#include <thread>
#endif

namespace ph {
namespace {

constexpr int kNoise = PH_CLOUD_NOISE;

uint32_t scramble(uint32_t v) {
    v ^= v >> 16;
    v *= 0x7feb352du;
    v ^= v >> 15;
    v *= 0x846ca68bu;
    return v ^ (v >> 16);
}
float at_random(int x, int y, int z, uint32_t salt) { return float(scramble(uint32_t(x) * 73856093u ^ uint32_t(y) * 19349663u ^ uint32_t(z) * 83492791u ^ salt * 2654435761u) >> 8) / 16777216.f; }

// Points strewn at random, one in each of `side` boxes each way. near() is 1 at such a point and falls to 0 between them.
class Strewn {
public:
    Strewn(int side, uint32_t salt) : side_(side), points_(size_t(side * side * side)) {
        for (int z = 0; z < side; ++z)
            for (int y = 0; y < side; ++y)
                for (int x = 0; x < side; ++x) points_[index(x, y, z)] = {at_random(x, y, z, salt), at_random(x, y, z, salt + 1), at_random(x, y, z, salt + 2)};
    }
    float near(float3 p) const {
        p = p * float(side_);
        const int x = int(p.x), y = int(p.y), z = int(p.z);
        const float3 in = p - float3(float(x), float(y), float(z));
        float best = 1;
        for (int k = -1; k <= 1; ++k)
            for (int j = -1; j <= 1; ++j)
                for (int i = -1; i <= 1; ++i) {
                    const float3 d = points_[index(wrap(x + i), wrap(y + j), wrap(z + k))] + float3(float(i), float(j), float(k)) - in;
                    best = min(best, dot(d, d));
                }
        return 1 - sqrt(best);
    }

private:
    int wrap(int v) const { return (v + side_) % side_; }
    size_t index(int x, int y, int z) const { return size_t((z * side_ + y) * side_ + x); }
    int side_;
    std::vector<float3> points_;
};

// Smooth hills and valleys around 0, that repeat after `side` boxes.
float hills(float3 p, int side, uint32_t salt) {
    p = p * float(side);
    const int x = int(p.x), y = int(p.y), z = int(p.z);
    const float3 in = p - float3(float(x), float(y), float(z));
    const auto ease = [](float t) { return t * t * t * (t * (t * 6 - 15) + 10); };
    const auto corner = [&](int i, int j, int k) {
        const int a = (x + i) % side, b = (y + j) % side, c = (z + k) % side;
        const float3 slope(at_random(a, b, c, salt) * 2 - 1, at_random(a, b, c, salt + 1) * 2 - 1, at_random(a, b, c, salt + 2) * 2 - 1);
        return dot(slope, in - float3(float(i), float(j), float(k)));
    };
    const float u = ease(in.x), v = ease(in.y), w = ease(in.z);
    const auto row = [&](int j, int k) { return mix(corner(0, j, k), corner(1, j, k), u); };
    return mix(mix(row(0, 0), row(1, 0), v), mix(row(0, 1), row(1, 1), v), w);
}

std::vector<uint8_t> make_noise() {
    const Strewn large(4, 21), middle(8, 31), small(16, 41), fine(8, 51), finest(16, 61);
    std::vector<uint8_t> out(size_t(kNoise) * kNoise * kNoise * 2);
    const auto to_byte = [](float v) { return uint8_t(saturate(v) * 255 + 0.5f); };
    const auto layers = [&](int first, int last) {
        for (int z = first; z < last; ++z)
            for (int y = 0; y < kNoise; ++y)
                for (int x = 0; x < kNoise; ++x) {
                    const float3 p = float3(float(x) + 0.5f, float(y) + 0.5f, float(z) + 0.5f) / float(kNoise);
                    const float slow = 0.5f + 0.9f * (hills(p, 4, 3) + 0.5f * hills(p, 8, 7));
                    const float round = 0.625f * large.near(p) + 0.25f * middle.near(p) + 0.125f * small.near(p);
                    uint8_t* o = &out[(size_t(z * kNoise + y) * kNoise + size_t(x)) * 2];
                    o[0] = to_byte(mix(round, saturate(slow), 0.30f));
                    o[1] = to_byte(0.6f * fine.near(p) + 0.4f * finest.near(p));
                }
    };
#ifdef __wasm__
    layers(0, kNoise);
#else
    std::array<std::thread, 3> helpers;
    constexpr int kEach = kNoise / 4;
    for (int i = 0; i < 3; ++i) helpers[size_t(i)] = std::thread(layers, i * kEach, (i + 1) * kEach);
    layers(3 * kEach, kNoise);
    for (std::thread& t : helpers) t.join();
#endif
    return out;
}

float4 between(const CloudGrid& g, float3 at, bool repeats) {
    const float x = floor(at.x), y = floor(at.y), z = floor(at.z);
    const auto cell = [&](int i, int j, int k) {
        i += int(x), j += int(y), k += int(z);
        if (repeats) return g.cell(((i % g.x) + g.x) % g.x, ((j % g.y) + g.y) % g.y, ((k % g.z) + g.z) % g.z);
        return g.cell(std::clamp(i, 0, g.x - 1), std::clamp(j, 0, g.y - 1), std::clamp(k, 0, g.z - 1));
    };
    const auto blend = [](float4 a, float4 b, float t) { return a + (b - a) * t; };
    const float u = at.x - x, v = at.y - y, w = at.z - z;
    return blend(blend(blend(cell(0, 0, 0), cell(1, 0, 0), u), blend(cell(0, 1, 0), cell(1, 1, 0), u), v),
                 blend(blend(cell(0, 0, 1), cell(1, 0, 1), u), blend(cell(0, 1, 1), cell(1, 1, 1), u), v), w);
}

}  // namespace

const std::vector<uint8_t>& cloud_noise() {
    static const std::vector<uint8_t> noise = make_noise();
    return noise;
}

float4 grid_at(const CloudGrid& g, float3 place) { return between(g, float3(place.x * float(g.x), place.y * float(g.y), place.z * float(g.z)) - 0.5f, false); }
float SmokeCloud::shows(float3 from, float3 to) const {
    const float cell = gpu.low_cell.w;
    // Both in cells.
    const float3 start = (from - gpu.low_cell.xyz()) / cell, way = (to - from) / cell;
    float first = 0, last = 1;
    const float w[3] = {way.x, way.y, way.z}, o[3] = {start.x, start.y, start.z}, s[3] = {float(across), float(high), float(deep)};
    for (int i = 0; i < 3; ++i) {
        const float d = abs(w[i]) > 1e-5f ? w[i] : 1e-5f, a = -o[i] / d, b = (s[i] - o[i]) / d;
        first = max(first, min(a, b)), last = min(last, max(a, b));
    }
    if (last <= first) return 1;
    constexpr int kLooks = 14;
    const float part = (last - first) / kLooks, wear = gpu.colour.w;
    float hidden = 0;
    for (int i = 0; i < kLooks; ++i) {
        const float3 at = start + way * (first + part * (float(i) + 0.5f));
        const int x = std::clamp(int(at.x), 0, across - 1), y = std::clamp(int(at.y), 0, high - 1), z = std::clamp(int(at.z), 0, deep - 1);
        // As cloud_density, with a billow of usual height.
        const float much = saturate((smoke[size_t((z * high + y) * across + x)] - 0.43f - 0.50f * wear) / 0.62f);
        hidden += much * much;
    }
    return ph::exp(-hidden * mix(1.f, 0.40f, wear) * saturate((1 - wear) * 3) * part * length(way) * cell * gpu.cells_dense.w);
}

float4 noise_at(const CloudGrid& g, float3 place) { return between(g, place * float(PH_CLOUD_NOISE) - 0.5f, true); }

}  // namespace ph
