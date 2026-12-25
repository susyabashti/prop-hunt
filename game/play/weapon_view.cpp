#include "play/weapon_view.h"

namespace ph {
namespace {

void ease(float& value, float target, float speed, float seconds) { value += (target - value) * (1 - exp(-speed * seconds)); }

// A spring pulled to 0, in small steps so that a slow frame cannot make it fly off.
void spring(float& at, float& speed, float stiff, float damping, float seconds) {
    for (float left = min(seconds, 0.1f); left > 0; left -= 0.004f) {
        const float dt = min(left, 0.004f);
        speed += (-stiff * at - damping * speed) * dt;
        at += speed * dt;
    }
}

}  // namespace

WeaponView::WeaponView(Scene& scene, const StandIns& shapes) : shapes_(shapes) {
    size_t weapon = 0;
    for (const StandInWeapon& w : shapes.weapons) weapon = std::max(weapon, w.pieces.size());
    slots_ = Slots(scene, int(weapon) + 5, PuppetKind::kInHand, false);
}

void WeaponView::act(const Event& e) {
    if (e.what == What::kShot) {
        const Weapon& w = weapon_table()[size_t(e.detail)];
        since_shot_ = 0;
        back_speed_ += 0.55f + 0.42f * min(w.kick_up, 3.f);
    }
    if (e.what == What::kSwing) since_swing_ = 0;
}

// Everything here is in the camera's own space: +X is right, +Y is up and -Z is forward.
void WeaponView::update(Scene& scene, const Actor* me, const CameraPose& camera, float seconds) {
    if (!me) {
        holding_ = false;
        slots_.finish(scene);
        return;
    }
    if (!holding_) {
        holding_ = true;
        last_yaw_ = camera.yaw, last_pitch_ = camera.pitch, last_fall_ = 0;
        sway_ = {}, back_ = back_speed_ = dip_ = dip_speed_ = 0, since_shot_ = since_swing_ = 10;
    }
    const Weapon& w = me->weapon();
    const StandInWeapon& shape = shapes_.weapons[me->loadout.weapon[me->slot]];
    const float aim = smoothstep(0, 1, me->aim);

    // The weapon follows the view a moment late.
    sway_ = sway_ + float2(wrap_angle(camera.yaw - last_yaw_), camera.pitch - last_pitch_);
    sway_ = sway_ * exp(-11 * seconds);
    sway_ = {clamp(sway_.x, -0.35f, 0.35f), clamp(sway_.y, -0.25f, 0.25f)};
    last_yaw_ = camera.yaw, last_pitch_ = camera.pitch;

    const float3 v = me->motion.velocity;
    const float speed = me->motion.grounded ? length(float2(v.x, v.z)) : 0.f;
    ease(moving_, saturate(speed / 5), 10, seconds);
    const bool run = (me->held & kSprint) && speed > 5 && me->aim <= 0 && me->reload_left <= 0 && since_shot_ > 0.35f;
    ease(running_, run ? 1.f : 0.f, 9, seconds);
    ease(inspect_, me->inspect_for > 0 ? 1.f : 0.f, 6, seconds);
    ease(reload_, me->reload_left > 0 ? 1.f : 0.f, 11, seconds);
    stride_ = std::fmod(stride_ + seconds * speed * 1.75f, 2 * kPi);
    if (me->motion.grounded && last_fall_ < -1.5f) dip_speed_ += last_fall_ * 0.075f;
    last_fall_ = me->motion.grounded ? 0 : v.y;
    spring(back_, back_speed_, 420, 30, seconds);
    spring(dip_, dip_speed_, 160, 17, seconds);
    since_shot_ += seconds;
    since_swing_ += seconds;

    // Hip and aimed. Large and low on the right, and pointing a little inwards.
    const bool gun_like = shape.two_handed;
    const bool pistol = w.slot == WeaponSlot::kSidearm;
    float3 hip = pistol ? float3(0.105f, -0.120f, -0.42f) : float3(0.115f, -0.150f, -0.37f);
    if (!gun_like) hip = {0.17f, -0.16f, -0.42f};
    float3 at = mix(hip, float3(0, -shape.sight, pistol ? -0.44f : -0.33f), aim);
    float yaw = mix(radians(3.5f), 0.f, aim), up = mix(radians(1.5f), 0.f, aim), roll = mix(radians(-2), 0.f, aim);
    if (!gun_like) up = radians(50), yaw = radians(22);

    // Walking, looking around, landing and firing.
    const float loose = 1 - 0.88f * aim;
    const float bob = moving_ * loose * (1 + 0.7f * running_);
    at.x += 0.0085f * bob * sin(stride_);
    at.y += 0.0065f * bob * cos(stride_ * 2) - 0.004f * bob;
    roll += radians(0.9f) * bob * sin(stride_);
    at.x += 0.10f * sway_.x * loose;
    at.y -= 0.09f * sway_.y * loose;
    yaw -= 0.42f * sway_.x * loose;
    up -= 0.36f * sway_.y * loose;
    roll += 0.35f * sway_.x * loose;
    at.y += dip_ * loose;
    at.z += back_ * mix(1.f, 0.6f, aim);
    up += back_ * 2.2f * mix(1.f, 0.35f, aim);

    // Running: turned across the body. Drawing: up from below.
    at = at + float3(-0.02f, -0.035f, 0.02f) * running_;
    yaw += 0.55f * running_;
    up -= 0.22f * running_;
    const float raise = w.draw > 0 ? smoothstep(0, 1, saturate(me->draw_left / w.draw)) : 0;
    at.y -= 0.22f * raise;
    up -= 0.9f * raise;

    // Reloading: tilted to show the magazine well, with the left hand fetching the next one.
    const float whole = me->loaded[me->slot] == 0 ? w.reload_empty : w.reload;
    const float done = whole > 0 ? saturate(1 - me->reload_left / whole) : 0;
    roll -= 0.42f * reload_;
    up += 0.20f * reload_;
    at = at + float3(-0.015f, 0.03f, 0.01f) * reload_;
    const float away = me->reload_left > 0 ? smoothstep(0.08f, 0.30f, done) * (1 - smoothstep(0.52f, 0.74f, done)) : 0;
    const float slap = me->reload_left > 0 ? smoothstep(0.70f, 0.76f, done) * (1 - smoothstep(0.76f, 0.90f, done)) : 0;
    at.y += 0.012f * slap;

    // Looking it over.
    const float turn = sin(me->inspect_for * 1.5f);
    yaw += inspect_ * (0.75f + 0.35f * turn);
    roll += inspect_ * (0.35f + 0.45f * turn);
    up += inspect_ * 0.18f;
    at = at + float3(-0.05f, 0.045f, -0.03f) * inspect_;

    if (since_swing_ < 0.5f && !gun_like) {
        // Back over the shoulder, then across the view.
        const float hits = max(0.08f, w.swing_hits_after), t = since_swing_;
        const float wind = smoothstep(0, hits * 0.6f, t) * (1 - smoothstep(hits * 0.6f, hits * 1.1f, t));
        const float strike = smoothstep(hits * 0.5f, hits * 1.15f, t) * (1 - smoothstep(hits * 1.3f, 0.5f, t));
        at = at + float3(0.05f, 0.07f, 0.05f) * wind + float3(-0.20f, 0.03f, -0.14f) * strike;
        up += 0.5f * wind - 1.15f * strike;
        yaw += -0.25f * wind + 0.55f * strike;
        roll += 0.5f * strike;
    }

    const float4x4 world = inverse(look_along(camera.position, look_direction(camera), {0, 1, 0}));
    const float4x4 gun = translation(at) * rotation({0, 1, 0}, yaw) * rotation({1, 0, 0}, up) * rotation({0, 0, 1}, roll) * rotation({0, 1, 0}, kPi);
    const auto part = [&](uint32_t mesh, uint32_t material, const float4x4& place) { slots_.add(scene, mesh, material, world * place); };
    const float pumped = shape.pump >= 0 ? sin(kPi * saturate((since_shot_ - 0.22f) / 0.42f)) : 0;
    for (size_t p = 0; p < shape.pieces.size(); ++p) {
        float4x4 piece = shape.pieces[p].at;
        if (int(p) == shape.magazine) piece = translation(float3(0.02f, -0.30f, -0.05f) * away) * piece;
        if (int(p) == shape.pump) piece = translation({0, 0, -0.085f * pumped}) * piece;
        part(shape.pieces[p].mesh, shape.pieces[p].material, gun * piece);
    }

    // Gloves, with forearms that run off the bottom of the screen.
    const auto in_view = [&](float3 p) { return (gun * float4(p, 1)).xyz(); };
    const auto arm = [&](float3 hand, float3 elbow) {
        const float3 back = normalize(elbow - hand);
        part(shapes_.body.hand, shapes_.leather, pointing(hand, hand - back));
        part(shapes_.sleeve, shapes_.cloth, pointing(hand + back * 0.03f, elbow));
    };
    arm(in_view({0, -0.03f, -0.02f}), at + float3(0.16f, -0.30f, 0.26f));
    if (gun_like) {
        const float3 hold = shape.support + float3(0, -0.02f, -0.085f * pumped);
        const float3 fetch = shape.magazine >= 0 ? shape.pieces[size_t(shape.magazine)].at.c[3].xyz() + float3(0.02f, -0.33f, -0.05f) : float3(0.02f, -0.22f, 0.10f);
        const float3 hand = in_view(mix(hold, fetch, max(away, 0.f)));
        arm(hand, hand + float3(-0.20f, -0.26f, 0.24f));
    }

    const float3 tip = in_view(shape.muzzle);
    if (since_shot_ < 0.04f && w.slot != WeaponSlot::kMelee) {
        const float size = w.loudness < 0.7f ? 0.45f : 1.f;
        part(shapes_.flare, shapes_.flare_glow, gun * translation(shape.muzzle) * rotation({1, 0, 0}, kPi / 2) * rotation({0, 1, 0}, float(me->shots) * 2.4f) * scaling(size));
    }
    // The same spot on the screen, but in the world's field of view.
    const float wider = tan(radians(camera.field_of_view) / 2) / tan(radians(camera.hand_field_of_view) / 2);
    muzzle_ = (world * float4(tip.x * wider, tip.y * wider, tip.z, 1)).xyz();
    slots_.finish(scene);
}

}  // namespace ph
