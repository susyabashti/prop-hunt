#include "play/carry.h"

#include <cmath>
#include <string_view>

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
    : model_(&model), sprint_(model.find_clip("sprint")), down_(model.find_clip("slide-down")), slide_(model.find_clip("slide")), up_(model.find_clip("slide-up")), weapon_(model.find_node("weapon")), rest_(rest), carried_(rest), shown_(rest) {
    const auto hand = [&model](std::string_view wrist, std::vector<int>& bones) {
        const int first = model.find_node(wrist);
        std::vector<bool> on(model.nodes.size());
        for (int n = 0; n < int(on.size()); ++n) {  // Parents come first.
            const int parent = model.nodes[size_t(n)].parent;
            on[size_t(n)] = n == first || (parent >= 0 && on[size_t(parent)]);
            if (on[size_t(n)]) bones.push_back(n);
        }
    };
    hand("left-wrist", left_), hand("right-wrist", right_);
    if (!down_ || !slide_ || !up_ || weapon_ < 0 || left_.empty()) sprint_ = nullptr;
    if (!any()) return;
    shown_.mix_in(*sprint_, 0, 1, model.nodes);
    holds_ = length(shown_.joints[size_t(left_[0])].move - rest.joints[size_t(left_[0])].move) < 0.002f;
}

void Carry::update(const Going& now, bool busy, float seconds) {
    if (!any()) return;
    const bool slides = now.slide_for > 0;
    if (slides && !slides_) both_ = false;
    since_up_ = slides ? 0 : since_up_ + seconds;
    // Once the left hand is back on the weapon it stays there for the rest of the slide, and while getting up.
    both_ = busy || (both_ && since_up_ < up_->length);
    slides_ = slides;
    aim_ = now.aim;
    towards(running_, now.runs || slides, seconds / kRunIn);
    towards(free_, !both_, seconds / kHandBack);

    carried_ = rest_;
    const auto show = [&](const Clip& clip, float time, float amount, float left) {
        shown_.mix_in(clip, time, 1, model_->nodes);
        const auto bring = [this](int node, float t) {
            Joint& j = carried_.joints[size_t(node)];
            j = part_way(j, shown_.joints[size_t(node)], t);
        };
        bring(weapon_, amount);
        for (int n : right_) bring(n, amount);
        for (int n : left_) bring(n, left);
    };
    // A hand that lets go of the weapon, or comes back to it, starts and ends on it. It follows its clip from the first
    // moment to the last: on the way it turns so far that something between two clips would swing round the wrong side.
    const auto follows = [this](float amount) { return holds_ ? 1.f : amount; };
    const float runs = smoothstep(0, 1, running_), stride = now.stride * sprint_->length;
    if (slides) {
        const float on = now.slide_for - down_->length, starts = smoothstep(0, kFade, now.slide_for);
        if (starts < 1) show(*sprint_, stride, runs, runs);
        show(*down_, now.slide_for, starts, follows(starts));
        if (on > 0) show(*slide_, std::fmod(on, slide_->length), smoothstep(0, kFade, on), smoothstep(0, kFade, on));
        return;
    }
    if (now.runs || since_up_ > kStandUp) show(*sprint_, stride, runs, runs);
    if (since_up_ > max(up_->length, kStandUp)) return;
    // Up again: into the run, or to the usual hold.
    const float stands = 1 - smoothstep(0, kStandUp, since_up_), ends = 1 - smoothstep(up_->length * 0.5f, up_->length, since_up_);
    if (!now.runs) show(*slide_, 0, stands, stands);
    show(*up_, since_up_, now.runs ? ends : 0, since_up_ < up_->length ? follows(now.runs ? ends : 0) : 0);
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
    for (const std::vector<int>* hand : {&left_, &right_})
        for (int n : *hand) pose.joints[size_t(n)] = part_way(pose.joints[size_t(n)], carried_.joints[size_t(n)], along);
}

}  // namespace ph
