#include "scene/slots.h"

namespace ph {

Slots::Slots(Scene& scene, int most, PuppetKind kind, bool shadows) : first_(scene.instances.size()), most_(most) {
    Instance empty;
    empty.moves = true;
    empty.shown = false;
    empty.casts_shadow = shadows;
    empty.hunter = kind == PuppetKind::kHunter;
    empty.in_hand = kind == PuppetKind::kInHand;
    scene.instances.resize(first_ + size_t(most), empty);
}

void Slots::add(Scene& scene, uint32_t mesh, uint32_t material, const float4x4& place, float there) {
    if (next_ == most_) return;
    Instance& i = scene.instances[first_ + size_t(next_++)];
    if (!i.shown || i.mesh != mesh || i.material != material) {
        i.shown = true;
        i.mesh = mesh;
        i.material = material;
        i.transparent = scene.materials[material].emissive_alpha.w < 1.f;
        changed_ = true;
    }
    i.transform = place;
    i.fade = there;
}

void Slots::finish(Scene& scene) {
    for (int n = next_; n < last_; ++n) scene.instances[first_ + size_t(n)].shown = false;
    if (changed_ || next_ != last_) ++scene.rearranged;
    changed_ = false;
    last_ = next_;
    next_ = 0;
}

}  // namespace ph
