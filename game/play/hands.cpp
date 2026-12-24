#include "play/hands.h"

#include "scene/puppet.h"

namespace ph {

Hands::Hands(Scene& scene, uint32_t model)
    : model_(scene.models[model].model.get()), puppet_(add_puppet(scene, model, float4x4(), PuppetKind::kInHand)) {}

bool Hands::start(std::string_view name, float fade, bool ready) {
    const Clip* clip = model_->find_clip(name);
    if (!clip) return false;
    player_.play(*clip, false, fade);
    firing_ = false;
    ready_ = ready;
    return true;
}

bool Hands::draw() { return start("draw", 0, false); }
bool Hands::fire() {
    if (firing_ && player_.time() < kBetweenShots) return false;
    return firing_ = ready_ && start("fire", 0.03f, true);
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
