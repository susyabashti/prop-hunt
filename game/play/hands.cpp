#include "play/hands.h"

#include <algorithm>

#include "scene/puppet.h"

namespace ph {

Hands::Hands(Scene& scene, uint32_t model)
    : model_(scene.models[model].model.get()), puppet_(add_puppet(scene, model, float4x4(), PuppetKind::kInHand)) {}

float Hands::field_of_view() const {
    if (model_->held_view <= 0) return CameraPose().hand_field_of_view;
    return 2 * atan2(tan(radians(model_->held_view) / 2) * 16 / 9, 1) * 180 / kPi;
}

bool Hands::start(std::string_view name, float fade, bool can_cut_short) {
    const Clip* clip = model_->find_clip(name);
    if (!clip) return false;
    player_.play(*clip, false, fade);
    firing_ = false;
    ready_ = can_cut_short;
    return true;
}

bool Hands::draw() { return start("draw", 0, false); }
bool Hands::fire() {
    if (!ready_ || (firing_ && player_.time() < between_shots)) return false;
    const Clip* clip = model_->find_clip("fire");
    const bool worked = clip && std::any_of(clip->events.begin(), clip->events.end(), [](const ClipEvent& e) { return e.name == "ready"; });
    return firing_ = start("fire", 0.03f, !worked);
}
bool Hands::reload() { return ready_ && start("reload", 0.12f, false); }
bool Hands::inspect() { return ready_ && start("inspect", 0.2f, true); }

bool Hands::show(std::string_view clip, float seconds) {
    player_ = ClipPlayer();
    if (!start(clip, 0, true)) return false;
    player_.advance(seconds);
    return true;
}

const std::vector<const ClipEvent*>& Hands::update(Scene& scene, const CameraPose& camera, float seconds) {
    events_.clear();
    player_.advance(seconds, &events_);
    for (const ClipEvent* e : events_) ready_ = ready_ || e->name == "ready";
    ready_ = ready_ || player_.finished();
    Puppet& a = scene.puppets[puppet_];
    player_.pose(model_->nodes, a.pose);
    a.place = inverse(look_along(camera.position, look_direction(camera), {0, 1, 0}));
    update_puppet(scene, puppet_);
    return events_;
}

}  // namespace ph
