// Makes hanging cloth swing when someone goes past it. Only what moves over the screen brushes cloth, and everything
// that does so counts alike. Standing still, turning, changing form, whistling or being shot never moves any, so cloth
// tells no more about a Prop than its own movement does.
#pragma once
#include <vector>

#include "scene/scene.h"

namespace ph {

class ClothBrushes {
public:
    // The way of one body, kept by whoever shows it.
    struct Trail {
        float3 last;        // Where it brushed last, or would have if there had been cloth.
        float since = 0;    // Seconds since then.
        bool known = false;
    };
    // How much an object this large weighs in it.
    static float weight(float3 size) { return min(0.2f + size.x * size.y * size.z * 2, 1.f); }
    // The body is at `foot` now and `tall` metres high. `weight` is 1 for a Hunter and less for what is small.
    void go(const Scene& scene, Trail& t, float3 foot, float tall, float weight, float seconds);
    // Lets time pass and puts every swing in the scene.
    void update(Scene& scene, float seconds);
    void clear() { swings_.clear(); }

private:
    std::vector<ClothBrush> swings_;
};

}  // namespace ph
