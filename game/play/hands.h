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

class Hands {
public:
    // `model` is a place in Scene::models. Its clips are named `draw`, `fire`, `reload` and `inspect`.
    Hands(Scene& scene, uint32_t model);

    // Each returns false if the hands are busy, or the weapon has no such clip. Firing again starts the clip
    // again, because automatic weapons fire faster than it lasts.
    bool draw();
    bool fire();
    bool reload();
    bool inspect();
    // Shows one moment of a clip, for pictures.
    bool show(std::string_view clip, float seconds);

    // Moves time on and keeps the hands in front of the camera. Returns what happened on the way, such
    // as `magazine-out`, for sounds and effects.
    const std::vector<const ClipEvent*>& update(Scene& scene, const CameraPose& camera, float seconds);

    float between_shots = 0.1f;  // Seconds.

    // The view this weapon is posed for, for CameraPose::hand_field_of_view. In any other it sits in the wrong place.
    float field_of_view() const;

    const Clip* clip() const { return player_.clip(); }
    // False from the start of a draw or reload until its `ready` event, and after a shot by a weapon that has to be
    // worked by hand. Looking a weapon over can be cut short.
    bool ready() const { return ready_; }

private:
    bool start(std::string_view name, float fade, bool can_cut_short);

    const Model* model_;
    uint32_t puppet_;
    ClipPlayer player_;
    std::vector<const ClipEvent*> events_;
    bool ready_ = true, firing_ = false;
};

}  // namespace ph
