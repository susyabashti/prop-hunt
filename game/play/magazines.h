// The old magazines that Hunters let go of when they reload. Each is the magazine of its weapon, empty or with rounds left
// in it, and in the finish of that weapon. It falls among the small loose things, and lies there until the round is over.
// Like those it is only for the eye: the server knows nothing about it, and it stops nobody.
#pragma once
#include <vector>

#include "play/clutter.h"
#include "scene/slots.h"

namespace ph {

class Magazines {
public:
    // One as it leaves a hand or a gun.
    struct Falling {
        int weapon = 0;               // In weapon_table().
        bool rounds = false;          // Some are left in it.
        float4x4 at;                  // Where its shape is, in the world.
        float3 velocity, spin;        // Of that shape's origin, in metres and radians a second.
        float3 from;                  // Somewhere inside whoever lets go of it, or their eye.
        uint32_t material = 0;        // What the weapon wears.
    };

    // `models` holds the weapons with every detail in Scene::models, by their place in weapon_table(). Those that are
    // missing, or have no part called `magazine`, let go of nothing. Adds what is needed to `plan`, before the Clutter is
    // made from it, and has to be made before the renderer.
    Magazines(Scene& scene, const std::vector<const SceneModel*>& models, ClutterPlan& plan);

    void let_go(Clutter& clutter, const Falling& magazine);
    // Each frame, after the update of the clutter.
    void show(Scene& scene, const Clutter& clutter, float3 eye);

private:
    struct Kind {
        int first = -1;               // In ClutterPlan::kinds: the empty one, and then the one with rounds.
        uint32_t shape = 0, rounds = 0;
        bool has_rounds = false;      // The model shows them.
        float3 size, base;            // The centre of its base, seen from the origin of its shape.
    };
    struct Lying {
        int weapon = 0;
        bool rounds = false;
        uint32_t material = 0;
    };
    std::vector<Kind> kinds_;         // By weapon.
    std::vector<Lying> lying_;        // By their place in the clutter.
    Slots slots_;
};

}  // namespace ph
