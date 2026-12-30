#include "render/ray_tree.h"

#include <algorithm>
#include <array>

#include "scene/scene.h"

namespace ph {
namespace {

constexpr uint32_t kFewest = 4;  // A box with no more triangles than this is not divided.
constexpr int kSlices = 16;

struct Item {
    Aabb box;
    float3 middle;
    uint32_t triangle;
};

constexpr float kFar = 1e30f;
const Aabb kNothing = {float3(kFar), float3(-kFar)};
Aabb around(Aabb a, Aabb b) { return {min(a.lo, b.lo), max(a.hi, b.hi)}; }
Aabb around(Aabb a, float3 p) { return {min(a.lo, p), max(a.hi, p)}; }
float surface(Aabb a) {
    const float3 s = max(a.hi - a.lo, float3(0));
    return s.x * s.y + s.y * s.z + s.z * s.x;
}
float along(float3 v, int axis) { return axis == 0 ? v.x : axis == 1 ? v.y : v.z; }

class Builder {
public:
    explicit Builder(const LongList<RayTriangle>& triangles) : triangles_(triangles) {
        items_.reserve(triangles.size());
        for (uint32_t i = 0; i < triangles.size(); ++i) {
            const RayTriangle& t = triangles[i];
            const Aabb box = {min(min(t.a, t.b), t.c), max(max(t.a, t.b), t.c)};
            items_.push_back({box, (box.lo + box.hi) * 0.5f, i});
        }
    }

    LongList<RayEntry> build() {
        out_.resize(2);
        fill(0, 0, items_.size(), 0);
        return std::move(out_);
    }

private:
    // Writes the box at entry `at` that holds the items from `begin` to `end`.
    void fill(size_t at, size_t begin, size_t end, int depth) {
        Aabb box = kNothing, middles = kNothing;
        for (size_t i = begin; i < end; ++i) box = around(box, items_[i].box), middles = around(middles, items_[i].middle);
        const size_t split = end - begin <= kFewest ? begin : divide(begin, end, middles, depth);
        const size_t first = out_.size();
        const uint32_t count = split == begin ? uint32_t(end - begin) : 0;
        out_[at] = {box.lo.x, box.lo.y, box.lo.z, uint32_t(first)};
        out_[at + 1] = {box.hi.x, box.hi.y, box.hi.z, count};
        if (split != begin) {
            out_.resize(first + 4);
            fill(first, begin, split, depth + 1);
            fill(first + 2, split, end, depth + 1);
            return;
        }
        for (size_t i = begin; i < end; ++i) {
            const RayTriangle& t = triangles_[items_[i].triangle];
            const float3 b = t.b - t.a, c = t.c - t.a;
            out_.push_back({t.a.x, t.a.y, t.a.z, t.object});
            out_.push_back({b.x, b.y, b.z, t.triangle});
            out_.push_back({c.x, c.y, c.z, 0});
        }
    }

    // Puts the items in two groups and returns where the second begins. It tries a few places to cut and takes the one
    // that leaves rays the least to look at.
    size_t divide(size_t begin, size_t end, const Aabb& middles, int depth) {
        const float3 size = middles.hi - middles.lo;
        const int axis = size.x >= size.y && size.x >= size.z ? 0 : size.y >= size.z ? 1 : 2;
        const size_t half = begin + (end - begin) / 2;
        const auto by_middle = [axis](const Item& a, const Item& b) { return along(a.middle, axis) < along(b.middle, axis); };
        if (along(size, axis) > 0 && depth < PH_TREE_DEPTH / 2) {
            const float lo = along(middles.lo, axis), scale = kSlices / along(size, axis);
            const auto slice = [&](const Item& i) { return std::min(int((along(i.middle, axis) - lo) * scale), kSlices - 1); };
            std::array<Aabb, kSlices> boxes;
            std::array<size_t, kSlices> counts = {};
            boxes.fill(kNothing);
            for (size_t i = begin; i < end; ++i) {
                const size_t s = size_t(slice(items_[i]));
                boxes[s] = around(boxes[s], items_[i].box), ++counts[s];
            }
            std::array<float, kSlices> after = {};
            Aabb box = kNothing;
            size_t count = 0;
            for (size_t s = kSlices; s-- > 1;) box = around(box, boxes[s]), count += counts[s], after[s] = count ? surface(box) * float(count) : 0;
            box = kNothing, count = 0;
            float least = kFar;
            int best = 0;
            for (size_t s = 1; s < kSlices; ++s) {
                box = around(box, boxes[s - 1]), count += counts[s - 1];
                if (count == 0 || count == end - begin) continue;
                const float work = surface(box) * float(count) + after[s];
                if (work < least) least = work, best = int(s);
            }
            if (best) return size_t(std::partition(items_.begin() + long(begin), items_.begin() + long(end), [&](const Item& i) { return slice(i) < best; }) - items_.begin());
        }
        // From some depth on always in the middle, which keeps the tree as shallow as follow_ray() expects.
        std::nth_element(items_.begin() + long(begin), items_.begin() + long(half), items_.begin() + long(end), by_middle);
        return half;
    }

    const LongList<RayTriangle>& triangles_;
    LongList<Item> items_;
    LongList<RayEntry> out_;
};

}  // namespace

LongList<RayEntry> make_ray_tree(LongList<RayTriangle> triangles) {
    if (triangles.empty()) triangles.push_back({});  // One without a size, which no ray meets.
    return Builder(triangles).build();
}

LongList<RayTriangle> still_triangles(const Scene& scene) { return still_triangles(scene, scene.indices.data()); }

LongList<RayTriangle> still_triangles(const Scene& scene, const uint32_t* indices) {
    LongList<RayTriangle> all;
    const size_t still = scene.still_count();
    for (size_t i = 0; i < still; ++i) {
        const Instance& s = scene.instances[i];
        if (s.transparent) continue;
        const GpuMesh& m = scene.meshes[s.mesh].gpu;
        const auto corner = [&](uint32_t index) {
            const GpuVertex& v = scene.vertices[m.base_vertex + indices[m.first_index + index]];
            return (s.transform * float4(v.px, v.py, v.pz, 1)).xyz();
        };
        for (uint32_t t = 0; t < m.index_count / 3; ++t) all.push_back({corner(t * 3), corner(t * 3 + 1), corner(t * 3 + 2), uint32_t(i), t});
    }
    return all;
}

}  // namespace ph
