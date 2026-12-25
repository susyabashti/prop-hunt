// The finishes on the weapons that Hunters carry. Everyone can have their own, but painting all of them would take more
// memory than the map. So there are only as many sets of painted pictures as the Hunters of one round need, and those
// are painted in the background before anyone comes into sight. Until one is ready, the weapon is seen plain.
#pragma once
#include <functional>
#include <future>
#include <string>
#include <vector>

#include "play/armory.h"
#include "scene/scene.h"

namespace ph {

// Whether the renderer shows this image of the scene as the scene has it now, and not in an earlier or a small version.
using ShownInFull = std::function<bool(const Scene& scene, uint32_t image)>;

class PaintedWeapons {
public:
    static constexpr uint32_t kNone = ~0u;
    // Reads what a finish needs. Runs on a thread of its own.
    using Mix = std::function<Paint(int weapon, const SkinChoice& finish)>;

    PaintedWeapons() = default;
    // `models` are the carried weapons in Scene::models, by their place in weapon_table(), and may have gaps with kNone.
    // `sets` can be on show at once. Their own pictures stay small from here on.
    PaintedWeapons(Scene& scene, std::vector<uint32_t> models, int sets, Mix mix);

    explicit operator bool() const { return !sets_.empty(); }

    struct Wanted {
        int weapon = 0;
        SkinChoice finish;
        bool operator==(const Wanted&) const = default;
    };
    // Each frame, the most important first. What is not in the list may lose its set.
    void want(Scene& scene, const std::vector<Wanted>& wanted, const ShownInFull& in_full);
    // The materials that show this weapon best right now, for dress_puppet().
    uint32_t materials(const Scene& scene, int weapon, const SkinChoice& finish) const;

private:
    struct Set {
        Wanted holds{-1, {}};
        std::future<Paint> mixing;
        uint32_t first_image = 0;
        std::vector<uint32_t> materials;  // The place of the first, by weapon.
        bool ready = false;
    };
    std::vector<uint32_t> models_;
    std::vector<Set> sets_;
    Mix mix_;
};

}  // namespace ph
