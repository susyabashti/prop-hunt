#include "play/recoil.h"

#include "core/quat.h"

namespace ph {
namespace {

constexpr float kStep = 0.002f;      // Seconds. The numbers from recoil.py are made for it.
constexpr float kBurst = 0.25f;      // Seconds. A shot that comes later finds the shoulder at rest again.
constexpr float kHammer = 0.07f;     // Seconds. Only a machine pistol on full auto is quicker from shot to shot.
constexpr float kHeldDown = 0.35f;   // What is left of a push then: the fists clamp down, or it would leave the hands.
constexpr float kForearm = 0.25f;    // Metres.
constexpr float kElbow = 0.35f;      // How much of the way the elbows go along.
constexpr float kAimedTurn = 0.45f;  // How much of it is left with the cheek on the stock.
constexpr float kAimedBack = 0.7f;

Quat turn_of(const Joint& j) { return {j.turn.x, j.turn.y, j.turn.z, j.turn.w}; }
void turn_to(Joint& j, Quat q) {
    q = unit(q);
    j.turn = {q.x, q.y, q.z, q.w};
}

// From -1 to 1, the same for the same shot.
float chance(uint32_t shot, uint32_t what) {
    uint32_t v = shot * 0x9E3779B9u + what * 0x85EBCA6Bu;
    v = (v ^ (v >> 15)) * 0x2C1B3C6Du;
    v = (v ^ (v >> 12)) * 0x297A2D39u;
    return float((v ^ (v >> 15)) >> 8) / 8388608.f - 1;
}

}  // namespace

Recoil::Recoil(const Model& model)
    : model_(&model), weapon_(model.find_node("weapon")), wrists_{model.find_node("left-wrist"), model.find_node("right-wrist")}, arms_{model.find_node("left-forearm"), model.find_node("right-forearm")} {}

void Recoil::Swing::advance(const Kickback::Spring& s, float seconds) {
    speed += (-s.stiff * at - s.damping * speed) * seconds;
    at += speed * seconds;
}

void Recoil::shot() {
    const Kickback& k = model_->kickback;
    burst_ = since_ < kBurst ? burst_ + 1 : 1;
    ++shots_;
    const float firm = (burst_ > 2 ? k.braced : 1) * (since_ < kHammer ? kHeldDown : 1);
    push_ = firm * (1 + 0.4f * k.loose * chance(shots_, 1));
    back_.speed += k.back.push * push_;
    up_.speed += k.up.push * firm * (1 + k.loose * chance(shots_, 2));
    // To either side, a little more often to the right.
    side_.speed -= k.side.push * firm * (0.25f + chance(shots_, 3));
    roll_.speed += k.roll.push * firm * (0.35f + chance(shots_, 4));
    since_ = 0;
    knock_ = 0;
}

void Recoil::update(float seconds) {
    const Kickback& k = model_->kickback;
    if (k.back.push == 0 || since_ > 3) return;
    for (float left = min(seconds, 0.1f); left > 0; left -= kStep) {
        const float step = min(left, kStep);
        for (; knock_ < k.knocks.size() && k.knocks[knock_].after <= since_; ++knock_) {
            back_.speed += k.back.push * push_ * k.knocks[knock_].back;
            up_.speed += k.up.push * push_ * k.knocks[knock_].up;
        }
        back_.advance(k.back, step), up_.advance(k.up, step), side_.advance(k.side, step), roll_.advance(k.roll, step);
        since_ += step;
    }
}

void Recoil::put_on(Stance& pose, float aim) const {
    if (weapon_ < 0 || since_ > 3) return;
    const float turns = mix(1.f, kAimedTurn, aim);
    const float3 about = model_->kickback.about;
    // In the weapon's own axes: +X left, +Y up, +Z ahead.
    const Quat turn = around({0, 1, 0}, side_.at * turns) * around({-1, 0, 0}, up_.at * turns) * around({0, 0, -1}, roll_.at * turns);
    const float3 move = about - rotate(turn, about) + float3(0, 0, -back_.at * mix(1.f, kAimedBack, aim));

    Joint& weapon = pose.joints[size_t(weapon_)];
    const Quat was = turn_of(weapon), is = was * turn;
    const float3 was_at = weapon.move, is_at = weapon.move + rotate(was, move);
    weapon.move = is_at;
    turn_to(weapon, is);
    for (int side = 0; side < 2; ++side) {
        if (wrists_[side] < 0 || arms_[side] < 0) continue;
        const Joint& wrist = pose.joints[size_t(wrists_[side])];
        Joint& arm = pose.joints[size_t(arms_[side])];
        // The end of the forearm, on the weapon as it was and as it is. An arm runs along its own -Z.
        const Quat hand = turn_of(wrist);
        const float3 start = wrist.move + rotate(hand, arm.move), along = rotate(hand * turn_of(arm), float3(0, 0, -kForearm));
        const float3 before = was_at + rotate(was, start + along), carried = is_at + rotate(is, start + along), from = is_at + rotate(is, start);
        const Quat bend = between(normalize(carried - from), normalize(mix(before, carried, kElbow) - from)), held = is * hand;
        turn_to(arm, inverse(held) * bend * held * turn_of(arm));
    }
}

}  // namespace ph
