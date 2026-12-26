#include "play/hunter_figures.h"

#include <algorithm>

#include "assets/model.h"
#include "scene/puppet.h"

namespace ph {
namespace {

// Moves towards a target at the same pace whatever the frame rate.
void ease(float& value, float target, float speed, float seconds) { value += (target - value) * (1 - exp(-speed * seconds)); }

// How much of a Hunter with these feet to show to an eye: nothing from inside their body, and all from a step away.
float share_beside(float3 eye, float3 feet) {
    const float3 middle(feet.x, clamp(eye.y, feet.y, feet.y + 1.8f), feet.z);
    return saturate((length(eye - middle) - 0.45f) / 0.55f);
}

// Where a finished weapon is held, where its shots leave and so on, as sizes for the stand-in motion.
float3 measure(const Model& model, StandInWeapon& w) {
    std::vector<float4x4> places;
    Stance::rest(model.nodes).place(model.nodes, places);
    const auto find = [&](const char* socket, float3 otherwise) {
        const int node = model.find_node(socket);
        return node < 0 ? otherwise : places[size_t(node)].c[3].xyz();
    };
    const float3 grip = find("socket-grip", {}), tip = find("socket-tip", grip);
    w.muzzle = find("socket-muzzle", tip) - grip;
    w.port = find("socket-eject", grip) - grip;
    w.support = find("socket-support", grip) - grip;
    w.sight = find("socket-sight", grip).y - grip.y;
    w.pieces.clear();
    w.magazine = w.pump = -1;
    return grip;
}

}  // namespace

HunterFigures::HunterFigures(Scene& scene, const StandIns& shapes, int most, const std::vector<HunterLook>& looks, const std::vector<std::shared_ptr<const Model>>& carried, PaintedWeapons::Mix mix)
    : shapes_(shapes), weapons_(shapes.weapons), finished_(shapes.weapons.size()), bodies_(looks.size()), taken_(size_t(most)) {
    // One of everything for each seat. Only one body and one weapon of a seat are ever on show, so they share their room.
    std::vector<BendRoom> body_room, weapon_room;
    uint32_t body_size = 0, weapon_size = 0;
    for (const HunterLook& l : looks) body_size = l.model && l.moves ? std::max(body_size, bend_size(*l.model)) : body_size;
    for (const auto& c : carried) weapon_size = c ? std::max(weapon_size, bend_size(*c)) : weapon_size;
    for (int seat = 0; seat < most; ++seat) body_room.push_back(add_bend_room(scene, body_size)), weapon_room.push_back(add_bend_room(scene, weapon_size));
    const auto fill = [&](const std::shared_ptr<const Model>& model, const std::vector<BendRoom>& rooms, std::vector<uint32_t>& puppets) {
        const uint32_t added = add_model(scene, model);
        for (const BendRoom& room : rooms) {
            puppets.push_back(add_puppet(scene, added, float4x4(), PuppetKind::kHunter, &room));
            show_puppet(scene, puppets.back(), false);
        }
        return added;
    };
    bool all_finished = !looks.empty();
    for (size_t i = 0; i < looks.size(); ++i) {
        if (looks[i].model && looks[i].moves) bodies_[i].moves = looks[i].moves, bodies_[i].model = fill(looks[i].model, body_room, bodies_[i].puppets);
        else all_finished = false;
    }
    std::vector<uint32_t> models(weapons_.size(), PaintedWeapons::kNone);
    for (size_t i = 0; i < std::min(carried.size(), weapons_.size()); ++i) {
        if (!carried[i]) continue;
        finished_[i].grip = measure(*carried[i], weapons_[i]);
        finished_[i].gear = {carried[i]->find_node("feed"), carried[i]->find_node("action"), carried[i]->find_node("spare")};
        models[i] = fill(carried[i], weapon_room, finished_[i].puppets);
    }
    if (mix) painted_ = PaintedWeapons(scene, std::move(models), most * kWeaponSlots, std::move(mix));
    for (const Body& b : bodies_)
        if (b.moves) rest_model(scene, b.model, true);
    size_t pieces = 0;
    for (const StandInWeapon& w : weapons_) pieces = std::max(pieces, w.pieces.size());
    slots_ = Slots(scene, most * int((all_finished ? 0 : 17) + pieces), PuppetKind::kHunter, true);
}

void HunterFigures::wear(int player, size_t look, const Kit& kit, bool expected) {
    Guise& g = guises_[size_t(player)];
    g.look = look;
    g.expected = expected;
    if (!(g.kit == kit)) g.kit = kit;
}

void HunterFigures::keep_pictures(Scene& scene, const std::vector<Client::Figure>& figures, const ShownInFull& in_full) {
    std::vector<bool> awake(bodies_.size());
    const auto wake = [&](size_t look) {
        if (look < awake.size()) awake[look] = true;
    };
    wanted_.clear();
    for (const Client::Figure& f : figures) {
        if (f.player >= kMaxPlayers) continue;
        const Guise& g = guises_[f.player];
        wake(g.look);
        if (f.weapon < weapons_.size()) wanted_.push_back({f.weapon, g.kit.outfit.weapons[f.weapon]});
    }
    for (const Guise& g : guises_) {
        if (!g.expected) continue;
        wake(g.look);
        for (uint8_t w : g.kit.loadout.weapon) wanted_.push_back({w, g.kit.outfit.weapons[w % kMostWeapons]});
    }
    for (size_t i = 0; i < bodies_.size(); ++i)
        if (bodies_[i].moves) rest_model(scene, bodies_[i].model, !awake[i]);
    painted_.want(scene, wanted_, in_full);
}

void HunterFigures::start_afresh(Scene& scene) {
    for (Motion& m : motion_)
        if (m.showing) leave(scene, m);
}

void HunterFigures::act(const Event& e) {
    if (e.player >= kMaxPlayers) return;
    if (motion_[e.player].own) motion_[e.player].own->act(e);
    if (e.what == What::kShot) motion_[e.player].since_shot = 0;
    if (e.what == What::kSwing) motion_[e.player].since_swing = 0;
}

bool HunterFigures::muzzle(int player, float3& at, float3& direction) const {
    if (player < 0 || player >= kMaxPlayers || !motion_[size_t(player)].showing) return false;
    const Motion& m = motion_[size_t(player)];
    at = (m.gun * float4(weapons_[m.weapon].muzzle, 1)).xyz();
    direction = m.gun.c[2].xyz();
    return true;
}

bool HunterFigures::port(int player, float3& at, float3& velocity) const {
    if (player < 0 || player >= kMaxPlayers || !motion_[size_t(player)].showing) return false;
    const Motion& m = motion_[size_t(player)];
    at = (m.gun * float4(weapons_[m.weapon].port, 1)).xyz();
    velocity = (m.gun * float4(-1.9f, 1.7f, -0.5f, 0)).xyz();
    return true;
}

void HunterFigures::update(Scene& scene, const std::vector<Client::Figure>& figures, float seconds, const HunterMotion::Ground& ground, const ShownInFull& in_full, float3 eye) {
    keep_pictures(scene, figures, in_full);
    let_go_.clear();
    // Whoever is gone first, so that their place is free for someone new.
    for (size_t i = 0; i < motion_.size(); ++i)
        if (motion_[i].showing && std::none_of(figures.begin(), figures.end(), [&](const Client::Figure& f) { return f.player == i; })) leave(scene, motion_[i]);
    for (const Client::Figure& f : figures) {
        if (f.player >= kMaxPlayers) continue;
        Motion& m = motion_[f.player];
        if (!m.showing) {
            const auto free = std::find(taken_.begin(), taken_.end(), false);
            if (free == taken_.end()) continue;
            *free = true;
            m.showing = true;
            m.seat = size_t(free - taken_.begin());
        }
        m.weapon = uint8_t(std::min(size_t(f.weapon), weapons_.size() - 1));
        m.gun_before = m.gun;
        const size_t look = guises_[f.player].look;
        if (look < bodies_.size() && bodies_[look].moves) {
            if (!m.own || m.look != look) m.own = std::make_unique<HunterMotion>(bodies_[look].moves);
            m.look = look;
            swap(scene, m.body, bodies_[look].puppets[m.seat]);
            move_model(scene, f, m, seconds, ground);
        } else {
            m.own.reset();
            swap(scene, m.body, kNone);
            move_stand_in(scene, f, m, seconds);
        }
        hold(scene, f, m, seconds, guises_[f.player].kit.outfit.weapons[m.weapon % kMostWeapons]);
        const float there = share_beside(eye, f.position);
        for (uint32_t puppet : {m.body, m.held})
            if (puppet != kNone) fade_puppet(scene, puppet, there);
    }
    slots_.finish(scene);
}

void HunterFigures::swap(Scene& scene, uint32_t& now, uint32_t wanted) {
    if (now == wanted) return;
    if (now != kNone) show_puppet(scene, now, false);
    if (wanted != kNone) show_puppet(scene, wanted, true);
    now = wanted;
}

void HunterFigures::leave(Scene& scene, Motion& m) {
    swap(scene, m.body, kNone);
    swap(scene, m.held, kNone);
    taken_[m.seat] = false;
    m = Motion();
}

void HunterFigures::hold(Scene& scene, const Client::Figure& f, Motion& m, float seconds, const SkinChoice& finish) {
    const Finished& model = finished_[m.weapon];
    swap(scene, m.held, model.puppets.empty() ? kNone : model.puppets[m.seat]);
    slots_.add(scene, weapons_[m.weapon].pieces, m.gun);
    if (m.held == kNone) return;
    if (painted_) dress_puppet(scene, m.held, painted_.materials(scene, m.weapon, finish));
    scene.puppets[m.held].place = m.gun * translation(-model.grip);
    for (size_t i = 0; m.own && i < model.gear.size(); ++i)
        if (model.gear[i] >= 0) scene.puppets[m.held].pose.joints[size_t(model.gear[i])] = m.own->gear()[i];
    if (m.own && model.gear[0] >= 0) {
        const bool magazine = m.own->has_magazine(), spare = m.own->has_spare();
        show_parts(scene, m.held, [&](const ModelPart& part) { return part.node == model.gear[0] ? magazine : part.node != model.gear[2] || spare; });
        drop_magazine(scene, f, m, seconds, scene.puppets[m.held].place);
    }
    update_puppet(scene, m.held);
}

void HunterFigures::drop_magazine(const Scene& scene, const Client::Figure& f, const Motion& m, float seconds, const float4x4& at) {
    LetGo old;
    if (!m.own->let_go(old)) return;
    Magazines::Falling fall;
    fall.weapon = m.weapon, fall.rounds = old.rounds;
    fall.at = at * old.at;
    fall.velocity = f.velocity + (at * float4(old.velocity, 0)).xyz();
    fall.spin = (at * float4(old.spin, 0)).xyz();
    // The weapon moves too, but no hand is faster than this. Anything more is a jump of the whole figure.
    const float4x4 before = m.gun_before * inverse(m.gun) * fall.at;
    const float3 swing = seconds > 0 ? (fall.at.c[3].xyz() - before.c[3].xyz()) / seconds - f.velocity : float3();
    if (length(swing) < 4) fall.velocity += swing, fall.spin += way_round(turn_of(before), turn_of(fall.at)) / seconds;
    fall.from = {f.position.x, max(fall.at.c[3].y, f.position.y + 0.3f), f.position.z};
    fall.material = scene.instances[scene.puppets[m.held].first_instance].material;
    let_go_.push_back(fall);
}

void HunterFigures::move_model(Scene& scene, const Client::Figure& f, Motion& m, float seconds, const HunterMotion::Ground& ground) {
    // On top of a crate the map's own ground is far below. Then the feet go by the figure alone.
    const bool on_map = ground && f.grounded && abs(ground(f.position) - f.position.y) < 0.25f;
    m.own->sprint_like(sprint);
    m.own->update(f, seconds, on_map ? ground : HunterMotion::Ground());
    Puppet& body = scene.puppets[m.body];
    body.pose = m.own->stance();
    body.place = m.own->place();
    update_puppet(scene, m.body);
    m.gun = body.place * m.own->weapon() * translation(finished_[m.weapon].grip);
}

// Everything below is in the figure's own space: +Z is forward and the right hand is on the -X side.
void HunterFigures::move_stand_in(Scene& scene, const Client::Figure& f, Motion& m, float seconds) {
    const Bones bones;
    const StandIns::Body& body = shapes_.body;
    const StandInWeapon& weapon = weapons_[m.weapon];

    const float speed = length(float2(f.velocity.x, f.velocity.z));
    ease(m.moving, f.sliding ? 0.f : saturate(speed / 4.5f) * (f.grounded ? 1.f : 0.25f), 12, seconds);  // Nobody runs on air.
    ease(m.slide, f.sliding ? 1.f : 0.f, 14, seconds);
    ease(m.air, f.grounded ? 0.f : 1.f, 14, seconds);
    ease(m.aim, f.aiming ? 1.f : 0.f, 16, seconds);
    ease(m.reload, f.reloading ? 1.f : 0.f, 12, seconds);
    ease(m.dazzled, f.dazzled ? 1.f : 0.f, 9, seconds);
    m.reloading_for = f.reloading ? m.reloading_for + seconds : 0;
    m.since_shot += seconds;
    m.since_swing += seconds;
    const float step = 0.55f + 0.13f * speed;  // Metres.
    m.stride = std::fmod(m.stride + kPi * speed * seconds / step, 2 * kPi);

    const float4x4 place = to_matrix(turned_by(f.yaw + kPi), f.position);
    const auto part = [&](uint32_t mesh, uint32_t material, const float4x4& at) { slots_.add(scene, mesh, material, place * at); };

    // Which way they walk, seen from their own body.
    const float3 way = speed > 0.1f ? rotate(turned_by(-f.yaw - kPi), {f.velocity.x / speed, 0, f.velocity.z / speed}) : float3(0, 0, 1);
    const float bounce = 0.035f * m.moving * cos(m.stride * 2);
    const float3 hips(0, mix(bones.hip - 0.025f - 0.02f * m.moving + bounce, 0.18f, m.slide), 0);
    const float lean = 0.06f + 0.10f * m.moving * way.z - 0.35f * m.slide;

    // Legs. Each foot is on the ground for half of the step and swings forward during the other half.
    for (int side = 0; side < 2; ++side) {
        const float out = side ? 1.f : -1.f, p = m.stride + float(side) * kPi;
        const float reach = min(step, 1.0f) * 0.42f * m.moving;
        float3 ankle = float3(out * mix(0.13f, 0.09f, m.moving), bones.ankle, out * mix(0.13f, 0.f, m.moving)) + way * (cos(p) * reach);
        const float swing = max(0.f, -sin(p)) * m.moving;
        ankle.y += 0.17f * swing + 0.16f * m.air;
        ankle = mix(ankle, float3(out * 0.10f, bones.ankle + 0.04f, 0) + way * (side ? 0.75f : 0.35f), m.slide);  // One leg out ahead, the other bent.
        const float3 hip = hips + float3(out * bones.hip_apart, 0, 0);
        const float3 knee = bend_to(hip, ankle, bones.thigh, bones.shin, {out * 0.12f, 0, 1});
        part(body.thigh, shapes_.trousers, pointing(hip, knee));
        part(body.shin, shapes_.trousers, pointing(knee, ankle));
        part(body.boot, shapes_.leather, translation(ankle) * rotation({1, 0, 0}, 0.7f * swing + 0.4f * m.air) * translation({0, -0.035f, 0.055f}));
    }

    // Upper body.
    const float4x4 torso = translation(hips) * rotation({1, 0, 0}, lean - f.pitch * 0.30f);
    part(body.pelvis, shapes_.trousers, translation(hips + float3(0, 0.02f, 0)));
    part(body.chest, shapes_.vest, torso * translation({0, 0.33f, 0}));
    const auto on_torso = [&](float3 p) { return (torso * float4(p, 1)).xyz(); };
    const float3 neck = on_torso({0, 0.555f, 0.005f});
    part(body.neck, shapes_.skin, pointing(neck, neck + float3(0, 1, 0.12f)));
    const float4x4 head = translation(neck + float3(0, 0.045f, 0.015f)) * rotation({1, 0, 0}, -f.pitch * 0.6f + 0.35f * m.dazzled);
    part(body.head, shapes_.skin, head);
    part(body.hat, shapes_.leather, head * translation({0, 0.16f, -0.008f}) * rotation({1, 0, 0}, -0.06f));

    // The weapon: held ready at the chest, or up at the eye.
    const float kick = exp(-m.since_shot * 16);
    float3 grip = mix(float3(-0.12f, -0.17f, 0.27f), float3(-0.045f, 0.155f - weapon.sight, 0.31f), m.aim);
    float up = -f.pitch, across = 0, roll = 0;
    if (!weapon.two_handed) grip = {-0.20f, -0.20f, 0.28f}, up -= 0.7f;
    grip.z -= 0.035f * kick;
    up -= 0.05f * kick;
    // Out of the way while reloading, sprinting or dazzled.
    const float lowered = max(m.dazzled, 0.35f * saturate((speed - 5) / 1.5f) * (1 - m.aim));
    grip = grip + float3(0.03f * m.reload, -0.05f * m.reload - 0.16f * lowered, -0.06f * m.reload);
    up += 0.9f * lowered - 0.35f * m.reload;
    across += 0.5f * lowered;
    roll += 0.4f * m.reload;
    if (m.since_swing < 0.55f) {
        const float t = m.since_swing / 0.55f, s = sin(kPi * sqrt(t));
        grip = grip + float3(0.30f * t - 0.05f, 0.26f * s, 0.22f * s);
        up += 1.5f * smoothstep(0.1f, 0.45f, t) * (1 - smoothstep(0.7f, 1, t)) - 0.5f * s;
        across += 0.9f * s;
    }
    const float3 shoulder_line(0, bones.shoulder - bones.hip - 0.02f, 0);
    // Aiming up and down turns the arms about the shoulders, not about the hands.
    const float4x4 arms = translation(on_torso(shoulder_line)) * rotation({1, 0, 0}, -f.pitch);
    const float3 hand_at = (arms * float4(grip, 1)).xyz();
    const float4x4 gun = translation(hand_at) * rotation({0, 1, 0}, across) * rotation({1, 0, 0}, up) * rotation({0, 0, 1}, roll);
    m.gun = place * gun;

    // Arms reach for wherever the weapon is.
    float3 hands[2] = {(gun * float4(0, -0.03f, -0.015f, 1)).xyz(), (gun * float4(weapon.support, 1)).xyz()};
    if (!weapon.two_handed) hands[1] = on_torso({0.25f, 0.10f + 0.04f * m.moving * cos(m.stride), 0.16f + 0.12f * m.moving * sin(m.stride)});
    const float fetch = m.reload * (0.5f - 0.5f * cos(m.reloading_for * 5.5f));
    hands[1] = mix(hands[1], on_torso({0.12f, 0.12f, 0.18f}), fetch);
    hands[1] = mix(hands[1], (head * float4(0.02f, 0.15f, 0.15f, 1)).xyz(), m.dazzled);
    for (int side = 0; side < 2; ++side) {
        const float out = side ? 1.f : -1.f;
        const float3 shoulder = on_torso(shoulder_line + float3(out * bones.shoulder_apart, 0, 0));
        const float3 elbow = bend_to(shoulder, hands[side], bones.upper_arm, bones.forearm, {out * 0.75f, -1, -0.25f});
        part(body.upper_arm, shapes_.cloth, pointing(shoulder, elbow));
        part(body.forearm, shapes_.cloth, pointing(elbow, hands[side]));
        part(body.hand, shapes_.leather, pointing(hands[side], hands[side] + (hands[side] - elbow)));
    }
}

}  // namespace ph
