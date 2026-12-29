// Builds chunky, bevelled placeholder shapes. Every edge is rounded with real geometry, because the
// art direction depends on edges catching light.
#pragma once
#include <functional>
#include <vector>

#include "scene/scene.h"
#include "sim/solids.h"

namespace ph {

// One corner of a turned shape's outline, from bottom to top. `radius` out from the centre line,
// `height` up, and `round` is how far the corner is rounded off.
struct OutlinePoint {
    float radius, height, round;
};

class MeshBuilder {
public:
    // `detail` multiplies how finely curves are divided. 1 is the greybox, higher tests final-art density.
    MeshBuilder(Scene& scene, int detail) : scene_(scene), detail_(detail) {}

    uint32_t rounded_box(float3 size, float bevel, int steps = 3);
    // A shape turned around the vertical axis, like pottery on a wheel.
    uint32_t turned(const std::vector<OutlinePoint>& outline, int sides = 32);
    uint32_t sphere(float radius, int sides = 32);
    // Uneven ground as it is walked on.
    uint32_t ground(const Ground& g);
    // A two-sided sheet. `shape` maps (0..1, 0..1) to a position.
    uint32_t sheet(const std::function<float3(float, float)>& shape, int across, int along);

private:
    // Runs `build` at full detail and, if that is finer than the greybox, once more at half detail.
    uint32_t with_simpler(const std::function<uint32_t()>& build);
    uint32_t rounded_box_once(float3 size, float bevel, int steps);
    uint32_t turned_once(const std::vector<OutlinePoint>& outline, int sides);
    uint32_t sphere_once(float radius, int sides);
    uint32_t sheet_once(const std::function<float3(float, float)>& shape, int across, int along);
    uint32_t finish(uint32_t first_vertex, uint32_t first_index);
    void vertex(float3 p, float3 n, float3 t);
    Scene& scene_;
    int detail_;
};

}  // namespace ph
