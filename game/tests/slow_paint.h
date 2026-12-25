// Paints a finish on the processor, step by step as render/paint.h says, to check the rules without a graphics chip.
#pragma once
#include <array>
#include <cmath>
#include <vector>

#include "assets/painting.h"
#include "render/pack.h"

namespace ph {

// 3 bytes for each texel, from the top left.
struct TestPicture {
    int width = 1, height = 1;
    std::vector<uint8_t> texels = {0, 0, 0};
    bool colour = false;
    std::vector<TestPicture> smaller = {};  // Each half the size of the one before.

    float3 texel(int x, int y) const {
        const uint8_t* t = &texels[size_t(((y % height + height) % height) * width + (x % width + width) % width) * 3];
        auto part = [&](uint8_t v) {
            const float c = float(v) / 255;
            return !colour ? c : c <= 0.04045f ? c / 12.92f : pow((c + 0.055f) / 1.055f, 2.4f);
        };
        return {part(t[0]), part(t[1]), part(t[2])};
    }
    float3 read(float2 at, float level) const {
        level = min(level, float(smaller.size()));
        const size_t low = size_t(level), high = std::min(low + 1, smaller.size());
        const auto version = [&](size_t i) -> const TestPicture& { return i ? smaller[i - 1] : *this; };
        return mix(version(low).read(at), version(high).read(at), level - float(low));
    }
    float3 read(float2 at) const {
        const float x = at.x * float(width) - 0.5f, y = at.y * float(height) - 0.5f, fx = x - floor(x), fy = y - floor(y);
        const int ix = int(floor(x)), iy = int(floor(y));
        return mix(mix(texel(ix, iy), texel(ix + 1, iy), fx), mix(texel(ix, iy + 1), texel(ix + 1, iy + 1), fx), fy);
    }
};

struct TestPainting {
    int size = 0;
    int first = 0;  // The first row in the lists.
    std::vector<Painted> texels;
    std::vector<float3> normals;
    std::vector<uint8_t> covered;
};

// Only rows from `first` up to `last`, so that several threads can share the work, or only a part is painted at all.
inline void paint_slowly(const PaintRules& rules, const PaintShape& shape, const TestPicture& marks, const TestPicture& detail, const TestPicture& artwork, TestPainting& out, int first, int last) {
    const float n = float(out.size);
    struct Point {
        PaintSpot spot;
        PaintArt art;
        Painted painted;
    };
    for (size_t t = 0; t + 2 < shape.indices.size(); t += 3) {
        const GpuVertex* v[3];
        for (size_t k = 0; k < 3; ++k) v[k] = &shape.vertices[shape.indices[t + k]];
        const float ax = v[0]->u * n, ay = v[0]->v * n, bx = v[1]->u * n - ax, by = v[1]->v * n - ay, cx = v[2]->u * n - ax, cy = v[2]->v * n - ay, area = bx * cy - by * cx;
        if (abs(area) < 1e-9f) continue;
        const int left = std::max(0, int(floor(std::min({ax, ax + bx, ax + cx})))), right = std::min(out.size - 1, int(floor(std::max({ax, ax + bx, ax + cx}))));
        const int top = std::max(first, int(floor(std::min({ay, ay + by, ay + cy})))), bottom = std::min(last - 1, int(floor(std::max({ay, ay + by, ay + cy}))));
        std::array<float3, 3> at, normal;
        for (size_t k = 0; k < 3; ++k) {
            at[k] = paint_point(rules, {v[k]->px, v[k]->py, v[k]->pz});
            normal[k] = paint_direction(rules, unpack_direction(v[k]->normal)) / 1000;
        }
        const int zone = shape.zones.empty() ? 0 : shape.zones[shape.indices[t]];
        auto share = [&](float x, float y) { return float2((x * cy - y * cx) / area, (bx * y - by * x) / area); };
        auto across = [](const std::array<float3, 3>& a, float2 s) { return a[0] + (a[1] - a[0]) * s.x + (a[2] - a[0]) * s.y; };
        const float3 step_right = across(at, share(1, 0)) - at[0], step_up = across(at, share(0, -1)) - at[0];
        auto point = [&](int x, int y) {
            const float2 s = share(float(x) + 0.5f - ax, float(y) + 0.5f - ay), uv = float2(float(x) + 0.5f, float(y) + 0.5f) / n;
            float3 m = marks.read(uv, paint_level(float(marks.width), n));
            if (rules.glove) m.z = marks.texel(int(uv.x * float(marks.width)), int(uv.y * float(marks.height))).z;
            Point p;
            p.spot = paint_spot(rules, across(at, s), across(normal, s), uv, step_right, step_up, zone, m, detail.read(uv, paint_level(float(detail.width), n)));
            p.art.colour = float3(1.f);
            p.art.engraved = float3(0.f);
            if (paint_has_art(rules)) {
                const float level = paint_art_level(rules, p.spot, float(artwork.width));
                const auto depth = [&](int which) { return artwork.read(paint_engraving_at(rules, p.spot, which), level).x; };
                p.art.colour = artwork.read(paint_art_place(rules, p.spot.at, p.spot.normal), level);
                if (rules.finish == PH_FINISH_ENGRAVED) p.art.engraved = {depth(0), depth(1), depth(2)};
            }
            p.painted = paint(rules, p.spot, p.art);
            return p;
        };
        for (int y = top; y <= bottom; ++y)
            for (int x = left; x <= right; ++x) {
                const float2 s = share(float(x) + 0.5f - ax, float(y) + 0.5f - ay);
                if (s.x < 0 || s.y < 0 || s.x + s.y > 1) continue;
                const size_t place = size_t(y - out.first) * size_t(out.size) + size_t(x);
                const Point p = point(x, y);
                out.texels[place] = p.painted;
                out.normals[place] = paint_normal(rules, p.spot, p.art, p.painted.chip, point(x + 1, y).painted.chip - p.painted.chip, point(x, y - 1).painted.chip - p.painted.chip);
                out.covered[place] = 1;
            }
    }
}

inline TestPainting paint_slowly(const PaintRules& rules, const PaintShape& shape, const TestPicture& marks, const TestPicture& detail, const TestPicture& artwork, int size) {
    TestPainting out;
    out.size = size;
    const size_t texels = size_t(size) * size_t(size);
    out.texels.resize(texels);
    out.normals.resize(texels, float3(0, 0, 1));
    out.covered.resize(texels, 0);
    paint_slowly(rules, shape, marks, detail, artwork, out, 0, size);
    return out;
}

}  // namespace ph
