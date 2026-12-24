// What the player holds in first person: the weapon, the gloved hands, and what they are doing.
// Which clip plays when is decided here, so it feels the same on every platform. How a weapon shoots,
// how much ammunition it has and what it hits will live with the rules of the match.
#pragma once
#include <string_view>
#include <vector>

#include "anim/clip.h"
#include "render/view.h"
#include "scene/scene.h"

namespace ph {

constexpr float kBetweenShots = 0.1f;  // Seconds. The same for every weapon until each has its own numbers.

class Hands {
public:
    // `model` is a place in Scene::models. Its clips are named `draw`, `fire`, `reload` and `inspect`.
    Hands(Scene& scene, uint32_t model);

    // Each returns false if the hands are busy, or the weapon has no such clip.
    bool draw();
    bool fire();
    bool reload();
    bool inspect();
    // Shows one moment of a clip, for pictures.
    bool show(std::string_view clip, float seconds);

    // Moves time on and keeps the hands in front of the camera. Returns what happened on the way, such
    // as `magazine-out`, for sounds and effects.
    const std::vector<const ClipEvent*>& update(Scene& scene, const CameraPose& camera, float seconds);

    const Clip* clip() const { return player_.clip(); }
    // False from the start of a draw or reload until its `ready` event. Looking a weapon over can be cut short.
    bool ready() const { return ready_; }

private:
    bool start(std::string_view name, float fade, bool ready);

    const Model* model_;
    uint32_t puppet_;
    ClipPlayer player_;
    std::vector<const ClipEvent*> events_;
    bool ready_ = true, firing_ = false;
};

}  // namespace ph
