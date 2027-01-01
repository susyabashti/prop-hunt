// Plays every effect by itself on the village plaza, the same way every time. For pictures to compare with the
// page where the effects were approved, for comparing one platform with another, and for measuring speed.
#pragma once
#include <functional>
#include <memory>
#include <string>
#include <vector>

#include "play/effects.h"
#include "render/view.h"
#include "scene/map_scene.h"

namespace ph {

class EffectsStage {
public:
    // Fills an empty scene. The renderer is made from the scene after this. Null on failure.
    static std::unique_ptr<EffectsStage> create(const std::string& content, Scene& scene, std::string& error);

    // Called after every frame, 120 of them for each second. `picture` names the moments worth keeping, and is null
    // in between.
    using OnFrame = std::function<void(const CameraPose& camera, float seconds, const char* picture)>;
    void play(Scene& scene, const OnFrame& on_frame);
    // For a film of one scene: play() then only shows the one with this name, and names 60 frames for each second.
    std::string film;
    // The most expensive moments: standing in the smoke of a bang, a change of form right in front of the player, and
    // two seconds that are busier than a match should ever be. `picture` names the scene in its last frame.
    void play_busiest(Scene& scene, const OnFrame& on_frame);
    double update_ms = 0;  // How long this frame's effects took to work out.

private:
    static constexpr int kThings = 2;  // Objects on show at once.
    struct Act {
        const char* name;
        CameraPose camera;
        std::vector<float> pictures;  // In seconds.
        std::function<void(float seconds)> each;
        bool lawn = false;  // With the patch of grass.
    };
    explicit EffectsStage(Scene& scene) : effects_(scene) {}
    // Once, in the first frame after `when`.
    template <class What>
    void at(float when, const What& what) {
        if (before_ < when && when <= now_) what();
    }
    void show(Scene& scene, int slot, int form, float3 at, float rise);
    void run(Scene& scene, const Act& act, const OnFrame& on_frame);

    struct Thing {
        Bounce bounce;
        float struck = 0;
    };
    Effects effects_;
    PropsOnShow props_;
    Thing things_[kThings];
    std::unique_ptr<Solids> solids_;
    size_t lawn_ = 0;  // Which of the scene's instances is the grass.
    float before_ = 0, now_ = 0, clock_ = 0;
};

}  // namespace ph
