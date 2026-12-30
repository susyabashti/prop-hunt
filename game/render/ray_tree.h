// Finds what a ray meets, for graphics chips that have no hardware for it, such as the virtual ones of GitHub's Macs.
// Slower than the hardware, with the same result. Compiled into the shaders and the C++ tests.
#pragma once
#include "core/shader_compat.h"

#ifdef __METAL_VERSION__
#define PH_IN_TREE const device
#else
#define PH_IN_TREE const
#include "core/pages.h"
#endif

PH_SHARED_BEGIN

#define PH_TREE_DEPTH 48
#define PH_RAY_MISSED 1e30f

// Triangles sorted into boxes within boxes, as one list. A box takes two entries: its lowest corner with the entry
// of what is in it, then its highest corner with the number of triangles, or 0 when it holds two more boxes. A
// triangle takes three: a corner with the object it belongs to, the way from there to the second corner with its
// number in that object, and the way to the third.
struct RayEntry {
    float x, y, z;
    uint32_t n;
};

struct TreeHit {
    float distance;  // PH_RAY_MISSED if nothing is in the way.
    float u, v;      // How much of the second and the third corner there is in the place it met.
    uint32_t object, triangle;
};

// How far away a box begins, or PH_RAY_MISSED. `shares` is one divided by the ray's direction.
PH_FN float ray_meets_box(PH_IN_TREE RayEntry* box, float3 from, float3 shares, float nearest, float farthest) {
    float3 a = (float3(box[0].x, box[0].y, box[0].z) - from) * shares, b = (float3(box[1].x, box[1].y, box[1].z) - from) * shares;
    float3 in = min(a, b), out = max(a, b);
    float begins = max(max(in.x, in.y), max(in.z, nearest)), ends = min(min(out.x, out.y), min(out.z, farthest));
    return begins <= ends * 1.000001f ? begins : PH_RAY_MISSED;
}

PH_FN float ray_share(float d) { return 1.f / (abs(d) > 1e-12f ? d : 1e-12f); }

// The first thing between two distances along a ray, or anything there when `any` is set, which is faster.
PH_FN TreeHit follow_ray(PH_IN_TREE RayEntry* tree, float3 from, float3 way, float nearest, float farthest, bool any) {
    TreeHit hit = {PH_RAY_MISSED, 0.f, 0.f, 0u, 0u};
    const float3 shares = float3(ray_share(way.x), ray_share(way.y), ray_share(way.z));
    uint32_t waiting[PH_TREE_DEPTH];
    float begins[PH_TREE_DEPTH];
    int count = 0;
    uint32_t box = 0u;
    for (;;) {
        const uint32_t first = tree[box].n, triangles = tree[box + 1u].n;
        if (triangles == 0u) {
            float a = ray_meets_box(tree + first, from, shares, nearest, farthest), b = ray_meets_box(tree + first + 2, from, shares, nearest, farthest);
            const bool swapped = b < a;
            if (max(a, b) < PH_RAY_MISSED) {
                waiting[count] = swapped ? first : first + 2u;
                begins[count] = max(a, b);
                ++count;
            }
            if (min(a, b) < PH_RAY_MISSED) {
                box = swapped ? first + 2u : first;
                continue;
            }
        }
        for (uint32_t i = 0u; i < triangles; ++i) {
            PH_IN_TREE RayEntry* t = tree + first + i * 3u;
            const float3 to_b = float3(t[1].x, t[1].y, t[1].z), to_c = float3(t[2].x, t[2].y, t[2].z), off = from - float3(t[0].x, t[0].y, t[0].z);
            const float3 p = cross(way, to_c), q = cross(off, to_b);
            const float size = dot(to_b, p);
            if (abs(size) < 1e-20f) continue;  // Seen from its edge.
            const float u = dot(off, p) / size, v = dot(way, q) / size, distance = dot(to_c, q) / size;
            // A hair wider than it is, so that nothing slips through between two triangles.
            if (u < -1e-5f || v < -1e-5f || u + v > 1.00001f || distance < nearest || distance > farthest) continue;
            hit.distance = farthest = distance;
            hit.u = u, hit.v = v;
            hit.object = t[0].n, hit.triangle = t[1].n;
            if (any) return hit;
        }
        do {
            if (count == 0) return hit;
            --count;
        } while (begins[count] > farthest);
        box = waiting[count];
    }
}

PH_SHARED_END

#ifndef __METAL_VERSION__
namespace ph {

struct Scene;

struct RayTriangle {
    float3 a, b, c;
    uint32_t object, triangle;
};

LongList<RayEntry> make_ray_tree(LongList<RayTriangle> triangles);
// Everything in the scene that never moves and is not see-through. `indices` are the scene's own or, if the triangles are
// to have the numbers they have in another order of them, those. See arranged_indices().
LongList<RayTriangle> still_triangles(const Scene& scene, const uint32_t* indices);
LongList<RayTriangle> still_triangles(const Scene& scene);

}  // namespace ph
#endif
