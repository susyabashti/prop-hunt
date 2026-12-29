// The surface that is drawn of a map, to put bullet marks and sparks on. What is solid follows the drawing only within a
// few centimetres, and a mark that lies one behind the surface cannot be seen. Only for the eye: who hits what is
// decided by the solids alone.
#pragma once
#include <future>
#include <vector>

#include "render/ray_tree.h"

namespace ph {

class SeenSurface {
public:
    SeenSurface() = default;
    // Gets ready in the background, in a fraction of a second. Until then nothing is met.
    explicit SeenSurface(std::vector<RayTriangle> triangles);

    // Whoever shoots in the direction of `way` hit something solid at `at`. If they see a surface about there, `at` and
    // `normal` become the place on it.
    // `normal` is the way that the solid faces. It helps with shots that only graze it.
    bool meet(float3 way, float3& at, float3& normal) const;
    void wait() const;

    static constexpr float kBefore = 0.15f, kBehind = 0.6f;  // Metres along the shot that are searched.

private:
    bool along(float3 way, float3& at, float3& normal) const;
    std::shared_future<std::vector<RayEntry>> tree_;
};

}  // namespace ph
