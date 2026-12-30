#include "play/weapon_view.h"

#include "assets/model.h"
#include "sim/rules.h"
#include "sim/slide.h"

namespace ph {
namespace {

constexpr float kPatience = 8;  // Seconds. Looking a weapon over takes 5 of them.
constexpr float kStride = 4;    // Metres from one landing of the left foot to the next on the run, as two of the rules' steps.

void ease(float& value, float target, float speed, float seconds) { value += (target - value) * (1 - exp(-speed * seconds)); }

// A spring pulled to 0, in small steps so that a slow frame cannot make it fly off.
void spring(float& at, float& speed, float stiff, float damping, float seconds) {
    for (float left = min(seconds, 0.1f); left > 0; left -= 0.004f) {
        const float dt = min(left, 0.004f);
        speed += (-stiff * at - damping * speed) * dt;
        at += speed * dt;
    }
}

// The turn that puts a weapon's own axes, +Z ahead and +Y up, straight in front of the eye.
Quat straightened(const float4x4& from) {
    const Quat ahead = between(normalize(from.c[2].xyz()), {0, 0, -1});
    return between(normalize(rotate(ahead, from.c[1].xyz())), {0, 1, 0}) * ahead;
}

float wider_than_hands(const CameraPose& camera) { return tan(radians(camera.field_of_view) / 2) / tan(radians(camera.hand_field_of_view) / 2); }

// Where in the world something in the hands seems to be. It is drawn with its own field of view, so this is the same spot on
// the screen in the world's.
float3 seen_at(const CameraPose& camera, float3 p) {
    const float wider = wider_than_hands(camera);
    return (inverse(seen_from(camera)) * float4(p.x * wider, p.y * wider, p.z, 1)).xyz();
}

}  // namespace

WeaponView::WeaponView(Scene& scene, const StandIns& shapes, const std::vector<std::shared_ptr<const Model>>& models) : shapes_(shapes) {
    size_t weapon = 0;
    for (const StandInWeapon& w : shapes.weapons) weapon = std::max(weapon, w.pieces.size());
    slots_ = Slots(scene, std::max(int(weapon) + 5, CatchCounter::kPieces), PuppetKind::kInHand, false);
    hands_.resize(weapon_table().size());
    models_.resize(hands_.size());
    uint32_t largest = 0;
    for (const auto& m : models) largest = m ? std::max(largest, bend_size(*m)) : largest;
    const BendRoom room = add_bend_room(scene, largest);
    for (size_t i = 0; i < std::min(models.size(), hands_.size()); ++i) {
        if (!models[i]) continue;
        models_[i] = add_model(scene, models[i]);
        hands_[i] = std::make_unique<Hands>(scene, models_[i], &room);
        hands_[i]->put_away(scene);
    }
}

bool WeaponView::load_counter(const std::string& content, Scene& scene, std::string& error) {
    counter_ = std::make_unique<CatchCounter>();
    return counter_->load(content, scene, error);
}

void WeaponView::expect(Scene& scene, const std::vector<uint8_t>& weapons) {
    for (size_t i = 0; i < hands_.size(); ++i)
        if (hands_[i]) rest_model(scene, models_[i], std::find(weapons.begin(), weapons.end(), i) == weapons.end());
}

void WeaponView::repaint(Scene& scene, int weapon, const Paint& paint) {
    if (!hands_[size_t(weapon)] || !paint.painting) return;
    const SceneModel& m = scene.models[models_[size_t(weapon)]];
    // The weapon's own painting comes before that of the gloves.
    const auto& pictures = m.model->images;
    const auto own = std::find_if(pictures.begin(), pictures.end(), [](const ImageFile& i) { return i.painting != nullptr; });
    if (pictures.end() - own < 3) return;
    const uint32_t* const places = &m.images[size_t(own - pictures.begin())];
    for (int i = 0; i < 3; ++i) scene.images[places[i]].painting = paint.painting;
    for (size_t i = 0; i < m.model->materials.size(); ++i) {
        GpuMaterial& g = scene.materials[m.first_material + i];
        if (g.colour_image == places[0] + 1) std::copy(paint.shift.begin(), paint.shift.end(), std::begin(g.shift));
    }
    ++scene.repainted;
}

void WeaponView::act(const Event& e, const Actor& me) {
    bored_ = 0;
    if (e.what == What::kShot) {
        const Weapon& w = weapon_table()[size_t(e.detail)];
        since_shot_ = 0;
        if (!hands_[size_t(e.detail)]) ++cases_;
        back_speed_ += 0.55f + 0.42f * min(w.kick_up, 3.f);
    }
    if (e.what == What::kSwing) since_swing_ = 0;
    // A weapon that has just been swapped for another may still have done something.
    const size_t weapon = e.what == What::kReloaded || e.detail < 0 ? me.loadout.weapon[me.slot] : size_t(e.detail);
    if (weapon == me.loadout.weapon[me.slot] && hands_[weapon]) hands_[weapon]->act(e, me);
}

// What was begun before this picture did.
void WeaponView::catch_up(const Actor& me) {
    Hands* const hands = hands_[me.loadout.weapon[me.slot]].get();
    if (!hands) return;
    const Weapon& w = me.weapon();
    bored_ = 0;
    if (me.reload_left > 0) hands->join_reload(me);
    else if (me.draw_left > 0 && w.draw > 0) hands->join_in("draw", 1 - me.draw_left / w.draw);
    else hands->join_in({}, 0);
    inspect_ = reload_ = 0;
}

// Everything here is in the camera's own space: +X is right, +Y is up and -Z is forward.
void WeaponView::update(Scene& scene, const Actor* me, CameraPose& camera, float seconds, bool frenzy, bool wait, int player) {
    Hands* const hands = me ? hands_[me->loadout.weapon[me->slot]].get() : nullptr;
    if (in_use_ && in_use_ != hands) in_use_->put_away(scene);
    in_use_ = hands;
    if (!me) {
        cases_ = 0;
        holding_ = lets_go_ = false;
        slots_.finish(scene);
        return;
    }
    if (!holding_) {
        holding_ = true;
        last_yaw_ = camera.yaw, last_pitch_ = camera.pitch, last_fall_ = 0;
        sway_ = {}, back_ = back_speed_ = dip_ = dip_speed_ = 0, since_shot_ = since_swing_ = 10;
    }
    if (std::exchange(begins_, false)) catch_up(*me);
    if (hands) hands->agree(*me);

    // The weapon follows the view a moment late.
    sway_ = sway_ + float2(wrap_angle(camera.yaw - last_yaw_), camera.pitch - last_pitch_);
    sway_ = sway_ * exp(-11 * seconds);
    sway_ = {clamp(sway_.x, -0.35f, 0.35f), clamp(sway_.y, -0.25f, 0.25f)};
    last_yaw_ = camera.yaw, last_pitch_ = camera.pitch;
    if (hands) {
        // Never more than a few degrees, for which half the angle is as good as its sine.
        const Quat nod = hands->head();
        camera.yaw += 2 * nod.y * nods, camera.pitch += 2 * nod.x * nods, camera.roll += 2 * nod.z * nods;
    }

    const float3 v = me->motion.velocity;
    const float speed = me->motion.grounded ? length(float2(v.x, v.z)) : 0.f;
    const bool slides = me->slide_for > 0;
    ease(moving_, slides ? 0.f : saturate(speed / 5), 10, seconds);
    // Getting up from a slide it takes a moment to be fast again.
    since_slide_ = slides ? 0 : since_slide_ + seconds;
    const bool run = (me->held & kSprint) && !me->winded && !slides && speed > (since_slide_ < 0.4f ? 2.5f : 5.f) && me->aim <= 0 && me->reload_left <= 0 && since_shot_ > 0.35f && since_swing_ > 0.5f;
    // A slide that is still fast belongs to the run it came from.
    const bool raised = sprints_.raised(run || (slides && speed > 5), player);
    ease(running_, run ? 1.f : 0.f, 9, seconds);
    // While the body falls the weapon floats up a little. The hip lands with a bump, and after that the ground is felt in the hands.
    // Finished weapons have both in their clips.
    const bool rubs = me->slide_for >= Slide().hip, by_clip = hands && hands->carried();
    if (slides && !slid_ && !by_clip) dip_speed_ += 0.10f;
    if (rubs && scraped_ == 0 && !by_clip) dip_speed_ -= 0.42f;
    slid_ = slides;
    scraped_ = rubs ? scraped_ + max(speed * seconds, 1e-4f) : 0;
    ease(sliding_, slides ? 1.f : 0.f, slides ? 10.f : 8.f, seconds);
    ease(afloat_, afloat ? 1.f : 0.f, 6, seconds);
    ease(under_, under ? 1.f : 0.f, 7, seconds);
    wave_ = std::fmod(wave_ + seconds * (1.6f + 0.9f * saturate(length(float2(v.x, v.z)) / 3)), 2 * kPi);
    ease(inspect_, me->inspect_for > 0 ? 1.f : 0.f, 6, seconds);
    ease(reload_, me->reload_left > 0 ? 1.f : 0.f, 11, seconds);
    stride_ = std::fmod(stride_ + seconds * speed * 1.75f, 2 * kPi);
    // The clips need to know which foot is where. The rules count the metres since the last one was heard.
    if (me->stride < last_step_ - 0.5f) left_ = !left_;
    last_step_ = me->stride;
    going_ += seconds * speed / kStride;
    const float off = (left_ ? 0.f : 0.5f) + min(me->stride / kStride, 0.5f) - going_;
    going_ += (off - std::round(off)) * (1 - exp(-8 * seconds));
    going_ -= std::floor(going_);
    if (me->motion.grounded && last_fall_ < -1.5f) dip_speed_ += last_fall_ * 0.075f;
    last_fall_ = me->motion.grounded ? 0 : v.y;
    spring(back_, back_speed_, 420, 30, seconds);
    spring(dip_, dip_speed_, 160, 17, seconds);
    since_shot_ += seconds;
    since_swing_ += seconds;

    camera.hand_field_of_view = (hands ? hands->field_of_view() : CameraPose().hand_field_of_view) * mix(1.f, 0.88f, me->aim);
    if (hands) {
        hands->bare = bare;
        hands->reload_speed = frenzy ? Rules().frenzy_reload : 1.f;
        if (bored_ > 0 && !wait) hands->look_up();
        bored_ = wait ? bored_ + seconds : 0;
        if (bored_ > kPatience && hands->inspect()) bored_ = 0.01f;
        hands->go({.runs = run, .raised = raised, .stride = going_, .slide_for = me->slide_for, .shows = me->showing, .aim = smoothstep(0, 1, me->aim)}, seconds);
        carry(scene, *hands, *me, camera, seconds);
    } else {
        lets_go_ = false;
        draw_stand_in(scene, *me, camera);
    }
    // Empty cases go to the right, up and a little back.
    const float4x4 world = inverse(seen_from(camera));
    out_ = (world * float4(1.9f + 0.4f * sin(float(me->shots) * 1.7f), 1.7f, 0.5f, 0)).xyz() + me->motion.velocity;
    slots_.finish(scene);
}

bool WeaponView::let_go(Magazines::Falling& magazine) const {
    if (lets_go_) magazine = magazine_;
    return lets_go_;
}

WeaponView::Lean WeaponView::lean(float aim, float kick, bool by_clip) const {
    // Walking, looking around, landing and firing.
    Lean l;
    const float loose = 1 - 0.88f * aim;
    const float running = by_clip ? 0 : running_;
    const float bob = moving_ * loose * (by_clip ? 1 - running_ : 1 + 0.7f * running_);
    l.at.x = 0.0085f * bob * sin(stride_) + 0.10f * sway_.x * loose;
    l.at.y = 0.0065f * bob * cos(stride_ * 2) - 0.004f * bob - 0.09f * sway_.y * loose + dip_ * loose;
    l.at.z = kick * back_ * mix(1.f, 0.6f, aim);
    l.yaw = -0.42f * sway_.x * loose;
    l.up = -0.36f * sway_.y * loose + kick * back_ * 2.2f * mix(1.f, 0.35f, aim);
    l.roll = radians(0.9f) * bob * sin(stride_) + 0.35f * sway_.x * loose;
    // Running: turned across the body.
    l.at = l.at + float3(-0.02f, -0.035f, 0.02f) * running;
    l.yaw += 0.55f * running;
    l.up -= 0.22f * running;
    // Sliding: shaken by what goes by underneath, pulled in and tipped over to the left, clear of the middle.
    const float down = sliding_ * loose, shaken = scraped_ > 0 ? down : 0, tipped = by_clip ? 0 : down;
    l.at.x += 0.0012f * shaken * sin(scraped_ * 23);
    l.at.y += 0.0020f * shaken * sin(scraped_ * 31 + 1);
    l.roll += 0.010f * shaken * sin(scraped_ * 17);
    l.at = l.at + float3(0.012f, -0.004f, 0.035f) * tipped;
    l.roll += 0.34f * tipped;
    l.yaw -= 0.03f * tipped;
    l.up -= 0.02f * tipped;
    // In the water everything rocks. With the head under it, the weapon hangs lower and points down.
    const float rocks = afloat_ * loose;
    l.at = l.at + float3(0.006f * sin(wave_), 0.010f * sin(2 * wave_ + 0.6f), 0) * rocks;
    l.up += radians(1.1f) * sin(2 * wave_) * rocks;
    l.roll += radians(2.2f) * sin(wave_ + 0.4f) * rocks;
    l.at = l.at + float3(-0.01f, -0.045f, 0.02f) * under_;
    l.up -= 0.34f * under_;
    l.roll += 0.12f * under_;
    return l;
}

// A finished weapon. Its clips move the hands, and everything that depends on the player goes on top.
void WeaponView::carry(Scene& scene, Hands& hands, const Actor& me, const CameraPose& camera, float seconds) {
    if (me.aim > 0) hands.look_up();
    const float aim = smoothstep(0, 1, me.aim);
    float4x4 moved, sight, grip;
    if (hands.rests_at("socket-sight", sight)) {
        // Aimed, the line over the sights runs through the middle of the view, as far from the eye as it was.
        const float3 from = sight.c[3].xyz();
        // A bead at the far end of the barrel is seen from a little above, over the hand on the stock.
        const Quat above = around({1, 0, 0}, from.z < -0.7f ? radians(3.5f) : 0.f);
        moved = to_matrix(blend(Quat{}, above * straightened(sight), aim), mix(from, float3(0, 0, from.z), aim)) * translation(-from);
    }
    const Lean l = lean(aim, 0, hands.carried());  // The clip for a shot has a kick of its own.
    hands.rests_at("socket-grip", grip);
    const float3 hold = (moved * grip.c[3]).xyz();
    moved = translation(hold + l.at) * rotation({0, 1, 0}, l.yaw) * rotation({1, 0, 0}, l.up) * rotation({0, 0, 1}, l.roll) * translation(-hold) * moved;
    for (const ClipEvent* e : hands.update(scene, camera, seconds, moved)) cases_ += e->name == "eject";

    LetGo old;
    lets_go_ = hands.let_go(scene, old);
    if (lets_go_) {
        // Closer to the eye than in the hand, so that the world's field of view shows it in the same place and just as large.
        const float4x4 world = inverse(seen_from(camera));
        const float closer = 1 / wider_than_hands(camera);
        const auto in_world = [&](float3 v, float w) { return (world * float4(v.x, v.y, v.z * closer, w)).xyz(); };
        magazine_.weapon = me.loadout.weapon[me.slot];
        magazine_.rounds = old.rounds;
        magazine_.from = camera.position;
        magazine_.at = world * old.at;
        magazine_.at.c[3] = float4(in_world(old.at.c[3].xyz(), 1), 1);
        magazine_.velocity = in_world(old.velocity, 0) + me.motion.velocity;
        magazine_.spin = (world * float4(old.spin, 0)).xyz();
    }

    float4x4 at;
    const int weapon = me.loadout.weapon[me.slot];
    if (counter_) counter_->update(weapon, caught, seconds);
    if (counter_ && caught >= 0 && hands.is_at(scene, counter_->part(weapon), at)) counter_->add_to(slots_, scene, inverse(seen_from(camera)) * at);
    if (hands.is_at(scene, "socket-muzzle", at)) muzzle_ = seen_at(camera, at.c[3].xyz());
    if (hands.is_at(scene, "socket-eject", at)) port_ = seen_at(camera, at.c[3].xyz());
}

void WeaponView::draw_stand_in(Scene& scene, const Actor& now, const CameraPose& camera) {
    const Actor* const me = &now;
    const Weapon& w = me->weapon();
    const StandInWeapon& shape = shapes_.weapons[me->loadout.weapon[me->slot]];
    const float aim = smoothstep(0, 1, me->aim);

    // Hip and aimed. Large and low on the right, and pointing a little inwards.
    const bool gun_like = shape.two_handed;
    const bool pistol = w.slot() == WeaponSlot::kSidearm;
    float3 hip = pistol ? float3(0.105f, -0.120f, -0.42f) : float3(0.115f, -0.150f, -0.37f);
    if (!gun_like) hip = {0.17f, -0.16f, -0.42f};
    const Lean l = lean(aim, 1);
    float3 at = mix(hip, float3(0, -shape.sight, pistol ? -0.44f : -0.33f), aim) + l.at;
    float yaw = mix(radians(3.5f), 0.f, aim), up = mix(radians(1.5f), 0.f, aim), roll = mix(radians(-2), 0.f, aim) + l.roll;
    if (!gun_like) up = radians(50), yaw = radians(22);
    yaw += l.yaw;
    up += l.up;

    // Drawing: up from below.
    const float raise = w.draw > 0 ? smoothstep(0, 1, saturate(me->draw_left / w.draw)) : 0;
    at.y -= 0.22f * raise;
    up -= 0.9f * raise;

    // Reloading: tilted to show the magazine well, with the left hand fetching the next one.
    const float done = reload_done(*me);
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

    const float4x4 world = inverse(seen_from(camera));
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

    muzzle_ = seen_at(camera, in_view(shape.muzzle));
    port_ = seen_at(camera, in_view(shape.port));
}

}  // namespace ph
