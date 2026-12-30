#include "play/jolts.h"

namespace ph {
namespace {

constexpr float kTipSwings = 7, kTipCalm = 0.35f;     // Times a second, and how quickly it dies down: 1 swings only once.
constexpr float kDropSwings = 2.4f, kDropCalm = 0.6f;

Jolt shot(const Weapon& w, uint32_t seed, float aim) {
    const float kick = w.kick_up / (w.kick_up + 1.5f);  // From 0.2 for the MP5 to 0.8 for the shotgun.
    const float side = (seed * 0x9E3779B9u) >> 31 ? 1.f : -1.f;
    return {.heavy = 0.1f + 1.1f * kick, .light = 0.35f + 0.4f * kick, .lasts = 0.05f + 0.13f * kick, .tip = side * 1.6f * kick * mix(1.f, 0.6f, aim)};
}

// Which way the head goes when something comes from there: away from it.
float side_of(float3 towards, const Actor& you) {
    const float3 right(cos(you.yaw), 0, -sin(you.yaw));
    return dot(towards, right) > 0 ? 1.f : -1.f;
}

}  // namespace

Jolt jolt_of(const Event& e, int me, const Actor& you) {
    if (e.what == What::kStageBegan) {
        if (Stage(e.detail) == Stage::kHunt) return {.heavy = 0.45f, .light = 0.3f, .lasts = 0.25f};
        if (Stage(e.detail) == Stage::kFrenzy) return {.heavy = 0.6f, .light = 0.4f, .lasts = 0.4f};
        return {};
    }
    if (e.what == What::kPropPopped && e.other == me && e.player != me) return {.heavy = 0.5f, .light = 0.6f, .lasts = 0.22f};
    if (e.player != me) return {};
    const bool hunts = you.team == Team::kHunters;
    switch (e.what) {
        case What::kShot: return shot(weapon_table()[size_t(e.detail)], e.seed, you.aim);
        case What::kSwing: return {.light = 0.25f, .lasts = 0.08f};
        case What::kImpact:
            if (you.weapon().slot() != WeaponSlot::kMelee) return {};
            return {.heavy = 0.6f, .light = 0.5f, .lasts = 0.12f, .tip = 0.7f};
        case What::kDryFire: return {.light = 0.3f, .lasts = 0.04f};
        case What::kReloaded: return {.heavy = 0.2f, .light = 0.35f, .lasts = 0.06f};
        case What::kFireMode: return {.light = 0.3f, .lasts = 0.04f};
        case What::kDraw: return {.light = 0.2f, .lasts = 0.05f};
        case What::kLand: {
            const float speed = float(e.amount) / 100, hard = saturate((speed - 2.5f) / 7);
            return {.heavy = 0.6f * hard, .light = 0.3f * hard, .lasts = 0.1f, .drop = hunts ? 0.10f * saturate((speed - 1.5f) / 8) : 0};
        }
        case What::kSlide: return {.heavy = 0.4f, .light = 0.55f, .lasts = 0.7f, .tip = 0.6f};  // As long as it takes to slow down.
        case What::kLocked: return {.heavy = 0.35f, .light = 0.2f, .lasts = 0.07f};
        case What::kUnlocked: return {.light = 0.25f, .lasts = 0.05f};
        case What::kNoRoom: return {.light = 0.5f, .lasts = 0.12f};
        case What::kFormChange: return {.heavy = 0.3f, .light = 0.45f, .lasts = 0.14f};
        case What::kDecoyDropped: return {.light = 0.3f, .lasts = 0.07f};
        case What::kFlashUsed: return {.heavy = 0.6f, .light = 0.8f, .lasts = 0.2f};
        case What::kPropHurt: {
            const float hard = saturate(float(e.amount) / 60);
            return {.heavy = 0.55f + 0.45f * hard, .light = 0.4f + 0.3f * hard, .lasts = 0.16f + 0.1f * hard, .tip = side_of(e.direction, you) * (1 + 1.6f * hard)};
        }
        case What::kPropPopped: return {.heavy = 1, .light = 1, .lasts = 0.45f, .tip = 3 * side_of(e.direction, you)};
        case What::kBlinded: {
            const float hard = saturate(float(e.amount) / 100);
            return {.heavy = 0.9f * hard, .light = 0.8f * hard, .lasts = 0.25f + 0.45f * hard, .tip = 2.2f * hard};
        }
        default: return {};
    }
}

void CameraShake::Spring::push(float far, float swings, float calm) {
    const float rest = sqrt(1 - calm * calm);
    speed += far * 2 * kPi * swings * exp(calm / rest * ph::atan2(rest, calm));
}

void CameraShake::Spring::advance(float seconds, float swings, float calm) {
    const float w = 2 * kPi * swings, turns = w * sqrt(1 - calm * calm), fades = exp(-calm * w * seconds);
    const float c = cos(turns * seconds), s = sin(turns * seconds), pull = (speed + calm * w * at) / turns;
    const float next = fades * (at * c + pull * s);
    speed = fades * ((pull * turns) * c - at * turns * s) - calm * w * next;
    at = next;
}

void CameraShake::feel(const Jolt& jolt) {
    tip_.push(jolt.tip, kTipSwings, kTipCalm);
    drop_.push(jolt.drop, kDropSwings, kDropCalm);
}

void CameraShake::update(CameraPose& camera, float seconds, float strength) {
    tip_.advance(seconds, kTipSwings, kTipCalm);
    drop_.advance(seconds, kDropSwings, kDropCalm);
    // Many hits at once don't turn the picture over.
    camera.roll += radians(clamp(tip_.at, -5, 5)) * strength;
    camera.position.y -= clamp(drop_.at, -0.02f, 0.12f) * strength;
}

void Rumble::feel(const Jolt& jolt) {
    if (jolt.lasts > 0) running_.push_back({jolt});
}

Motors Rumble::update(float seconds, float strength) {
    // Together they get closer to the strongest there is, but never beyond.
    Motors calm{1, 1};
    for (Running& r : running_) {
        const float now = min(1.f, 1.6f * (1 - r.age / r.jolt.lasts)) * strength;
        calm.heavy *= 1 - saturate(r.jolt.heavy * now);
        calm.light *= 1 - saturate(r.jolt.light * now);
        r.age += seconds;
    }
    std::erase_if(running_, [](const Running& r) { return r.age >= r.jolt.lasts; });
    return {1 - calm.heavy, 1 - calm.light};
}

}  // namespace ph
