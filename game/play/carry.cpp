#include "play/carry.h"

#include <cmath>

#include "assets/model.h"
#include "core/quat.h"

namespace ph {
namespace {

constexpr float kRunIn = 0.20f;     // Seconds from the usual hold to the run, and back.
constexpr float kHandBack = 0.20f;  // Seconds for a hand to come back to the weapon, or to leave it.
constexpr float kFade = 0.08f;      // Seconds from one clip to the next.
constexpr float kStandUp = 0.25f;   // Seconds from the ground to the usual hold.

Quat turn_of(const Joint& j) { return {j.turn.x, j.turn.y, j.turn.z, j.turn.w}; }
Joint part_way(const Joint& a, const Joint& b, float t) {
    const Quat q = blend(turn_of(a), turn_of(b), t);
    return {mix(a.move, b.move, t), {q.x, q.y, q.z, q.w}, mix(a.scale, b.scale, t)};
}
void towards(float& value, bool on, float seconds) { value = clamp(value + (on ? seconds : -seconds), 0, 1); }

}  // namespace

Carry::Carry(const Model& model, const Stance& rest)
    : model_(&model), sprint_(model.find_clip("sprint")), down_(model.find_clip("slide-down")), slide_(model.find_clip("slide")), up_(model.find_clip("slide-up")), weapon_(model.find_node("weapon")), rest_(rest), carried_(rest) {
    if (!down_ || !slide_ || !up_ || weapon_ < 0) sprint_ = nullptr;
    const std::array<int, 2> wrists = {model.find_node("left-wrist"), model.find_node("right-wrist")};
    std::vector<bool> on_hand(model.nodes.size());
    for (int n = 0; n < int(model.nodes.size()); ++n) {  // Parents come first.
        const int parent = model.nodes[size_t(n)].parent;
        on_hand[size_t(n)] = n == wrists[0] || n == wrists[1] || (parent >= 0 && on_hand[size_t(parent)]);
        if (on_hand[size_t(n)]) hands_.push_back(n);
    }
}

void Carry::update(const Going& now, bool busy, float seconds) {
    if (!any()) return;
    const bool slides = now.slide_for > 0;
    if (slides && !slides_) both_ = false;
    // Once the left hand is back on the weapon it stays there for the rest of the slide.
    both_ = busy || (slides && both_);
    since_up_ = slides ? 0 : since_up_ + seconds;
    slides_ = slides;
    aim_ = now.aim;
    towards(running_, now.runs || slides, seconds / kRunIn);
    towards(free_, !both_, seconds / kHandBack);

    const std::vector<Node>& nodes = model_->nodes;
    carried_ = rest_;
    const auto show = [&](const Clip& clip, float time, float amount) { carried_.mix_in(clip, time, amount, nodes); };
    if (slides) {
        const float on = now.slide_for - down_->length;
        if (now.slide_for < kFade || on < 0) show(*sprint_, now.stride * sprint_->length, smoothstep(0, 1, running_));
        show(*down_, now.slide_for, smoothstep(0, kFade, now.slide_for));
        if (on > 0) show(*slide_, std::fmod(on, slide_->length), smoothstep(0, kFade, on));
        return;
    }
    if (now.runs || since_up_ > kStandUp) show(*sprint_, now.stride * sprint_->length, smoothstep(0, 1, running_));
    // Up again: into the run, or to the usual hold.
    if (now.runs) show(*up_, since_up_, 1 - smoothstep(up_->length * 0.5f, up_->length, since_up_));
    else show(*slide_, 0, 1 - smoothstep(0, kStandUp, since_up_));
}

void Carry::put_on(Stance& pose) const {
    if (!any()) return;
    const Joint &rest = rest_.joints[size_t(weapon_)], at = part_way(carried_.joints[size_t(weapon_)], rest, aim_);
    // The same way from its usual place, wherever the other clip has it by now.
    const Quat turn = turn_of(at) * inverse(turn_of(rest));
    Joint& weapon = pose.joints[size_t(weapon_)];
    weapon.move = at.move + rotate(turn, weapon.move - rest.move);
    const Quat turned = unit(turn * turn_of(weapon));
    weapon.turn = {turned.x, turned.y, turned.z, turned.w};
    const float along = smoothstep(0, 1, free_);
    for (int n : hands_) pose.joints[size_t(n)] = part_way(pose.joints[size_t(n)], carried_.joints[size_t(n)], along);
}

}  // namespace ph
