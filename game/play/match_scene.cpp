#include "play/match_scene.h"

namespace ph {
namespace {

constexpr uint16_t kMyself = 0xFFFF;  // Real objects have smaller numbers.
constexpr float kSeeThrough = 0.2f;  // What is left of an object that is in the way.

// From whole steps to the moment on screen.
Pose swaying(const Pose& rest, double steps, int player) {
    // The same slow sway that everyone else sees on an unlocked Prop, so that you know about it.
    Object o;
    o.pose = rest;
    o.owner = uint8_t(player);
    o.sways = true;
    const Tick whole = Tick(steps);
    return {rest.position, blend(as_seen(o, whole).turn, as_seen(o, whole + 1).turn, float(steps - double(whole)))};
}

// Whether the camera is in the object, or so close that it would see inside. Decoys and loose objects do not stop
// the camera behind a Prop, so it can end up in one.
bool swallows(int form, const Pose& pose, float3 camera, float close) {
    const float3 size = form_table()[size_t(form)].size, at = rotate(inverse(pose.turn), camera - pose.position);
    return abs(at.x) < size.x / 2 + close && abs(at.z) < size.z / 2 + close && at.y > -close && at.y < size.y + close;
}

// Whether the straight line between two points goes through the object.
bool crosses(int form, const Pose& pose, float3 from, float3 to) {
    const float3 half = form_table()[size_t(form)].size * 0.5f;
    const Quat back = inverse(pose.turn);
    const float3 a = rotate(back, from - pose.position) - float3(0, half.y, 0);
    float3 way = rotate(back, to - from);
    // A tiny tilt keeps the division sound.
    if (abs(way.x) < 1e-5f) way.x = 1e-5f;
    if (abs(way.y) < 1e-5f) way.y = 1e-5f;
    if (abs(way.z) < 1e-5f) way.z = 1e-5f;
    const float3 one = (-half - a) / way, other = (half - a) / way, first = min(one, other), last = max(one, other);
    const float in = max(0.f, max(first.x, max(first.y, first.z))), out = min(1.f, min(last.x, min(last.y, last.z)));
    return in < out;
}

}  // namespace

float share_on_show(const Session::Camera& camera, uint16_t object, int form, const Pose& pose) {
    // The camera may come very close above the Prop that it follows. That one stays unless the camera is all but in it.
    const bool followed = camera.behind && object == (camera.object ? camera.object : kMyself);
    if (swallows(form, pose, camera.at, followed ? 0.04f : 0.12f)) return 0;
    return camera.behind && !followed && crosses(form, pose, camera.at, camera.body) ? kSeeThrough : 1.f;
}

std::unique_ptr<MatchScene> MatchScene::create(const std::string& content, MapId map, Scene& scene, std::string& error) {
    MapFile file;
    if (!find_map(content, map, file, error)) return nullptr;
    std::unique_ptr<MatchScene> s(new MatchScene(std::move(file)));
    if (!load_map_scene(content, s->map_, scene, error)) return nullptr;
    // Still things come first in a scene, and everything from here on moves.
    const Rules rules;
    const int loose = int(s->map_.rules.spots.size()) * (1 + rules.companions);
    const int most = loose + kPlayersPerSide * (1 + rules.decoys);
    if (!s->props_.load(content, map, most, scene, error)) return nullptr;
    for (int i = most - 1; i >= 0; --i) s->free_.push_back(i);
    s->shapes_ = std::make_unique<StandIns>(scene);
    s->figures_ = std::make_unique<HunterFigures>(scene, *s->shapes_, kPlayersPerSide);
    s->weapon_ = std::make_unique<WeaponView>(scene, *s->shapes_);
    s->effects_ = std::make_unique<Effects>(scene);
    return s;
}

void MatchScene::update(Scene& scene, const Session& session, float seconds) {
    clock_ += seconds;
    const HudState& hud = session.hud();
    if (hud.round != round_) {
        round_ = hud.round;
        effects_->clear();
    }
    // Morning while the Props hide, midday for the hunt, sunset for the frenzy. Results keep the last light.
    if (hud.stage != Stage::kRoundOver && hud.stage != Stage::kMatchOver) {
        const Phase phase = hud.stage == Stage::kFrenzy ? Phase::kFinalFrenzy : hud.stage == Stage::kHunt ? Phase::kActiveHunt : Phase::kHiding;
        if (lit_) scene.daylight.change_to(phase);
        else scene.daylight.set(phase);
        lit_ = true;
    }

    const Session::Camera& view = session.camera();
    const Actor& me = session.me();
    camera_.position = view.at;
    camera_.yaw = view.yaw;
    camera_.pitch = view.pitch;
    camera_.field_of_view = field_of_view * view.zoom;
    camera_.hand_field_of_view = CameraPose().hand_field_of_view * mix(1.f, 0.88f, view.first_person ? me.aim : 0.f);

    show_objects(scene, session, seconds);
    for (const Event& e : session.events()) {
        if (e.player == session.my_number()) weapon_->act(e);
        else figures_->act(e);
    }
    figures_->update(scene, session.hunters(), seconds);
    weapon_->update(scene, view.first_person && me.alive ? &me : nullptr, camera_, seconds);
    act_out(session);
    effects_->update(scene, seconds);
}

// --- Objects ---

void MatchScene::show_objects(Scene& scene, const Session& session, float seconds) {
    for (auto& [id, body] : bodies_) body.here = false;
    for (const Client::Thing& t : session.things()) show(scene, session.camera(), t.id, t.form, t.pose, seconds);
    const Actor& me = session.me();
    if (me.alive && me.team == Team::kProps && me.form >= 0)
        show(scene, session.camera(), kMyself, me.form, me.locked ? me.pose() : swaying(me.pose(), session.server_now(), session.my_number()), seconds);
    for (auto b = bodies_.begin(); b != bodies_.end();) {
        if (b->second.here) {
            ++b;
            continue;
        }
        props_.show(scene, b->second.slot, -1, {});
        free_.push_back(b->second.slot);
        b = bodies_.erase(b);
    }
}

// How an object moves is judged from what is on screen alone, and in the same way for all of them. So
// nothing here can tell a Prop from the thing it copies any sooner than your own eyes could.
void MatchScene::show(Scene& scene, const Session::Camera& camera, uint16_t id, int form, const Pose& pose, float seconds) {
    auto found = bodies_.find(id);
    if (found == bodies_.end()) {
        if (free_.empty()) return;
        Body fresh;
        fresh.slot = free_.back();
        fresh.form = form;
        fresh.last = pose.position;
        free_.pop_back();
        found = bodies_.emplace(id, fresh).first;
    }
    Body& b = found->second;
    b.here = true;
    if (b.form != form) {
        // A puff, and a bounce from squashed to stretched and back.
        const float3 size = form_table()[size_t(form)].size;
        effects_->smoke(pose.position + float3(0, size.y * 0.5f, 0), clamp(max(size.x, max(size.y, size.z)), 0.35f, 1.6f) * 0.7f);
        b.form = form;
        b.stretch = -0.15f;
        b.stretch_speed = 2.4f;
    }
    float target = 0;
    if (seconds > 0) {
        const float rise = (pose.position.y - b.last.y) / seconds;
        if (abs(rise) < 25) target = clamp(rise * 0.028f, -0.10f, 0.14f);
    }
    b.last = pose.position;
    for (float left = min(seconds, 0.1f); left > 0; left -= 0.004f) {
        const float dt = min(left, 0.004f);
        b.stretch_speed += (340 * (target - b.stretch) - 17 * b.stretch_speed) * dt;
        b.stretch += b.stretch_speed * dt;
    }
    if (abs(b.stretch) < 2e-4f && abs(b.stretch_speed) < 2e-3f) b.stretch = b.stretch_speed = 0;
    Pose at = pose;
    if (b.shaken > 0) {
        b.shaken -= seconds;
        const float much = 0.09f * saturate(b.shaken * 4), t = float(clock_) * 60;
        at.turn = unit(at.turn * Quat{much * sin(t), 0, much * cos(t * 1.3f), 1});
    }
    props_.show(scene, b.slot, form, at, 1 + b.stretch);
    // It gets out of the way quickly and comes back gently.
    const float share = share_on_show(camera, id, form, pose);
    b.there = share < b.there ? max(share, b.there - seconds * 10) : min(share, b.there + seconds * 4);
    props_.fade(scene, b.slot, b.there);
}

// --- What happened ---

void MatchScene::act_out(const Session& session) {
    for (const Event& e : session.events()) {
        switch (e.what) {
            case What::kShot:
                shot(session, e);
                break;
            case What::kImpact: {
                if (e.hit != HitKind::kScenery) {
                    effects_->hit(e.at, e.direction, e.material);
                    for (auto& [id, body] : bodies_) {
                        const float3 size = form_table()[size_t(body.form)].size;
                        const float3 away = e.at - body.last - float3(0, size.y * 0.5f, 0);
                        if (length(away) < 0.55f * max(size.x, max(size.y, size.z)) + 0.1f) body.shaken = 0.28f;
                    }
                    break;
                }
                // A mark stays only on the map itself, because anything else can move or pop. The unseen walls
                // around the map show nothing at all.
                Skip skip;
                skip.all_bodies = true;
                RayHit wall;
                const bool still = session.solids().ray(e.at + e.direction * 0.04f, -e.direction, 0.08f, skip, wall);
                if (!still || !wall.see_through) effects_->impact(e.at, e.direction, e.material, still);
                break;
            }
            case What::kPropPopped:
            case What::kDecoyPopped: {
                if (e.detail < 0 || size_t(e.detail) >= form_table().size()) break;
                const Form& form = form_table()[size_t(e.detail)];
                const float size = clamp(max(form.size.x, max(form.size.y, form.size.z)), 0.3f, 1.8f);
                const float floor = e.at.y - form.size.y * 0.5f;
                if (e.what == What::kPropPopped) effects_->burst(e.at, size, floor, form.sound);
                else effects_->confetti(e.at, size, floor);
                break;
            }
            case What::kFlashUsed:
                effects_->glare(e.at + float3(0, 0.4f, 0));
                break;
            default: break;
        }
    }
}

void MatchScene::shot(const Session& session, const Event& e) {
    if (e.detail < 0 || size_t(e.detail) >= weapon_table().size()) return;
    const Weapon& w = weapon_table()[size_t(e.detail)];
    const bool mine = e.player == session.my_number();
    float3 from = e.at, along = e.direction;
    if (mine) from = weapon_->muzzle();
    else if (figures_->muzzle(e.player, from, along) && w.loudness > 0.7f) effects_->flash(from, along);
    Skip skip;
    for (int pellet = 0; pellet < std::min(w.pellets, 5); ++pellet) {
        const float3 way = pellet_direction(e.direction, float(e.amount) / 1000.f, e.seed, pellet);
        RayHit hit;
        const float far = session.solids().ray(e.at, way, w.range, skip, hit) ? hit.distance : w.range;
        effects_->tracer(from, e.at + way * far);
    }
}

}  // namespace ph
