#include "play/carry.h"

#include <cmath>
#include <string_view>

#include "assets/model.h"
#include "core/quat.h"

namespace ph {
namespace {

constexpr float kRunIn = 0.20f;     // Seconds from the usual hold to the run, and back.
constexpr float kRaise = 0.32f;     // The same for the run with the muzzle up, as others see it. It is a longer way.
constexpr float kLower = 0.24f;
constexpr float kSnap = 0.15f;      // And when there is something to shoot at.
constexpr float kHandBack = 0.20f;  // Seconds for a hand to come back to the weapon, or to leave it.
constexpr float kFade = 0.08f;      // Seconds from one clip to the next.
constexpr float kStandUp = 0.25f;   // Seconds from the ground to the usual hold.
constexpr float kFromHigh = 0.26f;  // Seconds from the run with the muzzle up into a slide.
constexpr float kToHigh = 0.30f;    // Seconds from the ground into that run.
constexpr float kCutShort = 0.16f;  // Seconds out of a slide that ends on the way down.

Quat turn_of(const Joint& j) { return {j.turn.x, j.turn.y, j.turn.z, j.turn.w}; }
Joint part_way(const Joint& a, const Joint& b, float t) {
    const Quat q = blend(turn_of(a), turn_of(b), t);
    return {mix(a.move, b.move, t), {q.x, q.y, q.z, q.w}, mix(a.scale, b.scale, t)};
}
// Where a joint is once what it hangs on is at `on`, and the other way round.
Joint placed(const Joint& on, const Joint& j) {
    const Quat q = turn_of(on) * turn_of(j);
    return {on.move + rotate(turn_of(on), j.move), {q.x, q.y, q.z, q.w}, j.scale};
}
Joint seen_from(const Joint& on, const Joint& j) {
    const Quat back = inverse(turn_of(on)), q = back * turn_of(j);
    return {rotate(back, j.move - on.move), {q.x, q.y, q.z, q.w}, j.scale};
}
void towards(float& value, bool on, float seconds) { value = clamp(value + (on ? seconds : -seconds), 0, 1); }

}  // namespace

Carry::Carry(const Model& model, const Stance& rest)
    : model_(&model), sprint_(model.find_clip("sprint")), raised_(model.find_clip("sprint-raised")), down_(model.find_clip("slide-down")), slide_(model.find_clip("slide")), up_(model.find_clip("slide-up")), weapon_(model.find_node("weapon")), arm_(model.find_node("left-forearm")), rest_(rest), carried_(rest), shown_(rest), slid_(rest) {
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
    if (!down_ || !slide_ || !up_ || weapon_ < 0 || arm_ < 0 || left_.empty()) sprint_ = nullptr;
    if (!any()) return;
    shown_.mix_in(*sprint_, 0, 1, model.nodes);
    holds_ = length(shown_.joints[size_t(left_[0])].move - rest.joints[size_t(left_[0])].move) < 0.002f;
}

void Carry::update(const Going& now, bool busy, float seconds) {
    if (!any()) return;
    const bool slides = now.slide_for > 0;
    if (slides && !slides_) both_ = false, from_high_ = smoothstep(0, 1, high_);
    if (!slides && slides_) {
        // Nothing of a run is to be seen at this moment, so whoever stops here goes straight to the usual hold.
        if (!now.runs) low_ = high_ = 0;
        ran_on_ = now.runs, slid_ = carried_, since_up_ = 0;
        up_in_ = !now.runs ? kStandUp : now.raised && raised_ ? kToHigh : slid_for_ < down_->length ? kCutShort : kFade;
    }
    since_up_ = slides ? 10 : since_up_ + seconds, slid_for_ = now.slide_for;
    // Once the left hand is back on the weapon it stays there for the rest of the slide, and while getting up.
    both_ = busy || (both_ && (slides || since_up_ < up_->length));
    slides_ = slides;
    aim_ = now.aim;
    if (!slides || now.slide_for > kFromHigh) raises_ = now.raised && raised_;
    const bool runs = now.runs || slides;
    towards(low_, runs && !raises_, seconds / kRunIn);
    towards(high_, runs && raises_, seconds / (runs && raises_ ? kRaise : busy ? kSnap : kLower));
    towards(free_, !both_, seconds / kHandBack);

    carried_ = rest_;
    const auto bring = [this](const std::vector<int>& bones, const Stance& to, float t) {
        for (int n : bones) carried_.joints[size_t(n)] = part_way(carried_.joints[size_t(n)], to.joints[size_t(n)], t);
    };
    // `apart`: the left hand is off the weapon on this way, so it moves past it and not along with it.
    const auto turn_to = [&](const Stance& to, float amount, float left, bool apart) {
        Joint &weapon = carried_.joints[size_t(weapon_)], &wrist = carried_.joints[size_t(left_[0])];
        const Joint hand = part_way(placed(weapon, wrist), placed(to.joints[size_t(weapon_)], to.joints[size_t(left_[0])]), left);
        weapon = part_way(weapon, to.joints[size_t(weapon_)], amount);
        bring(right_, to, amount), bring(left_, to, left);
        if (apart) wrist = seen_from(weapon, hand);
    };
    const auto show = [&](const Clip& clip, float time, float amount, float left, bool apart = false) {
        if (amount <= 0 && left <= 0) return;
        shown_.mix_in(clip, time, 1, model_->nodes);
        turn_to(shown_, amount, left, apart);
    };
    // A hand that lets go of the weapon, or comes back to it, starts and ends on it. It follows its clip from the first
    // moment to the last: on the way it turns so far that something between two clips would swing round the wrong side.
    // In the run with the muzzle up it is off the weapon already, and goes straight to where it is needed next.
    const float low = smoothstep(0, 1, low_), high = smoothstep(0, 1, high_), on = now.slide_for - down_->length;
    const float starts = smoothstep(0, mix(kFade, kFromHigh, from_high_), now.slide_for);
    if (!slides || starts < 1) {
        show(*sprint_, now.stride * sprint_->length, low, low);
        if (raised_) show(*raised_, now.stride * raised_->length, high, high, true);
    }
    if (slides) {
        const bool on_it = holds_ && from_high_ <= 0;
        const Joint arm = carried_.joints[size_t(arm_)];  // Its elbow is somewhere else at every moment of a stride.
        show(*down_, min(now.slide_for, down_->length), starts, on_it ? 1 : starts, from_high_ > 0);
        if (on_it) carried_.joints[size_t(arm_)] = part_way(arm, carried_.joints[size_t(arm_)], starts);
        if (on > 0) show(*slide_, std::fmod(on, slide_->length), smoothstep(0, kFade, on), smoothstep(0, kFade, on));
        return;
    }
    // Up again: with its own clip into the usual run, and straight from where the slide ended into the other or to a stop.
    if (since_up_ < up_->length) {
        const float ends = ran_on_ ? (1 - smoothstep(up_->length * 0.5f, up_->length, since_up_)) * (1 - high) : 0;
        show(*up_, since_up_, ends, holds_ ? (1 - smoothstep(up_->length * 0.8f, up_->length, since_up_)) * (1 - high) : ends);
    }
    if (since_up_ < up_in_) {
        const float stays = 1 - smoothstep(0, up_in_, since_up_);
        turn_to(slid_, stays, stays, up_in_ == kToHigh);
    }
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
