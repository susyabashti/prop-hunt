#include "play/seen_surface.h"

#include <chrono>

#include "render/pack.h"

namespace ph {

SeenSurface::SeenSurface(std::vector<RayTriangle> triangles) {
    tree_ = std::async(std::launch::async, [triangles = std::move(triangles)]() mutable {
        // Nobody asks which object it was, so the way that a triangle faces takes the place of its number.
        for (RayTriangle& t : triangles) {
            const float3 n = cross(t.b - t.a, t.c - t.a);
            const float size = length(n);
            t.object = pack_direction(size > 1e-12f ? n / size : float3(0, 1, 0));
        }
        return make_ray_tree(std::move(triangles));
    }).share();
}

void SeenSurface::wait() const {
    if (tree_.valid()) tree_.wait();
}

bool SeenSurface::meet(float3 way, float3& at, float3& normal) const {
    if (!tree_.valid() || tree_.wait_for(std::chrono::seconds(0)) != std::future_status::ready) return false;
    return along(way, at, normal) || along(-normal, at, normal);
}

bool SeenSurface::along(float3 way, float3& at, float3& normal) const {
    const std::vector<RayEntry>& tree = tree_.get();
    const float3 from = at - way * kBefore;
    float begin = 0;
    // The backs of things are not drawn, so the search goes on behind them.
    for (int i = 0; i < 8; ++i) {
        const TreeHit hit = follow_ray(tree.data(), from, way, begin, kBefore + kBehind, false);
        if (hit.distance > kBefore + kBehind) return false;
        const float3 facing = unpack_direction(hit.object);
        if (dot(facing, way) < 0) {
            at = from + way * hit.distance;
            normal = facing;
            return true;
        }
        begin = hit.distance + 1e-4f;
    }
    return false;
}

}  // namespace ph
