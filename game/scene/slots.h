// Room in a scene for things that come and go, such as tracers, debris and stand-in shapes. All of the
// room has to be made before the renderer is. What goes into it can change every frame.
#pragma once
#include <vector>

#include "scene/puppet.h"
#include "scene/scene.h"

namespace ph {

// One piece of a thing: a shape and a material already in the scene, and where it sits.
struct Piece {
    uint32_t mesh = 0, material = 0;
    float4x4 at;
};

class Slots {
public:
    Slots() = default;
    Slots(Scene& scene, int most, PuppetKind kind, bool shadows);

    // Each frame: add() everything there is, then finish(). Whatever no longer fits is left out. `there` is Instance::fade.
    void add(Scene& scene, uint32_t mesh, uint32_t material, const float4x4& place, float there = 1);
    void add(Scene& scene, const std::vector<Piece>& pieces, const float4x4& place) {
        for (const Piece& p : pieces) add(scene, p.mesh, p.material, place * p.at);
    }
    void finish(Scene& scene);

    int used() const { return last_; }

private:
    size_t first_ = 0;
    int most_ = 0, next_ = 0, last_ = 0;
    bool changed_ = false;
};

}  // namespace ph
