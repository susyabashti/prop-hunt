#include "play/match_scene.h"

#include <chrono>
#include <filesystem>
#include <future>
#include <map>
#include <mutex>

#include "play/armory.h"
#include "sim/swim.h"

namespace ph {
namespace {

constexpr uint16_t kMyself = 0xFFFF;  // Real objects have smaller numbers.
constexpr uint32_t kFirstHunter = 0x10000;
const SolidShape kHunterFeet{SolidShape::Kind::kCylinder, {0.56f, 1.7f, 0.56f}};  // As wide as a stride, and not as the shape that bumps into walls.
constexpr float kUsualShake = 0.6f;  // What the setting is to begin with, for which the clips that turn the head are made.
constexpr float kSeeThrough = 0.2f;  // What is left of an object that is in the way.

// A model that is being made on a thread of its own, or why it could not be.
using Loading = std::future<std::pair<std::shared_ptr<const Model>, std::string>>;

template <class F>
Loading load(F make) {
    return std::async(std::launch::async, [make] {
        std::string why;
        std::shared_ptr<const Model> model = make(why);
        return std::pair(std::move(model), std::move(why));
    });
}

bool finish(std::vector<Loading>& all, std::vector<std::shared_ptr<const Model>>& models, std::string& error) {
    for (Loading& l : all) {
        auto [model, why] = l.get();
        if (!model) return error = why, false;
        models.push_back(std::move(model));
    }
    return true;
}

// Empty without movements. With a reason if something is wrong.
std::pair<HunterLook, std::string> load_look(const HunterKind& kind) {
    HunterLook look;
    std::string why;
    if (!std::filesystem::exists(kind.moves)) return {look, why};
    // While a scene is on show, the next one is made for a player who changed their looks. Both have the same Hunters.
    struct Known {
        std::weak_ptr<const Model> model;
        std::weak_ptr<const HunterMoves> moves;
    };
    static std::mutex mutex;
    static std::map<std::string, Known> all;
    const std::string name = kind.model + " " + kind.moves;
    {
        std::lock_guard lock(mutex);
        const Known& known = all[name];
        look.model = known.model.lock(), look.moves = known.moves.lock();
        if (look.model && look.moves) return {look, why};
        look = {};
    }
    const std::shared_ptr<const Model> moves = load_model(kind.moves, why);
    if (moves) look.model = load_model(kind.model, why);
    if (look.model) look.moves = read_hunter_moves(*look.model, *moves, why);
    if (look.moves) {
        std::lock_guard lock(mutex);
        all[name] = {look.model, look.moves};
    }
    return {look, look.moves ? "" : why};
}

// The scene on show and the next one are on the same map most of the time, and then they share it.
std::shared_ptr<const SeenSurface> seen_surface(MapId map, const Scene& scene) {
    static std::mutex mutex;
    static std::array<std::weak_ptr<const SeenSurface>, kMapCount> all;
    std::lock_guard lock(mutex);
    auto& known = all[size_t(map)];
    auto surface = known.lock();
    if (!surface) known = surface = std::make_shared<const SeenSurface>(still_triangles(scene));
    return surface;
}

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

// The map right below a place. False if there is nothing near.
bool ground_below(const Session& session, float3 at, float far, RayHit& hit) {
    Skip skip;
    skip.all_bodies = true;
    return session.solids().ray(at, {0, -1, 0}, far, skip, hit);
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

constexpr float kLaughLasts = 1.5f;

// A Prop laughs last: two hops, a spin, or a wobble from side to side. With a whistle it only stretches a little.
Pose laughing(Pose at, int laugh, float t) {
    const float part = saturate(t / kLaughLasts);
    if (laugh == kLaughHop) {
        const float hop = part * 3 - ph::floor(part * 3);
        at.position.y += (part < 1 ? 4 * hop * (1 - hop) : 0) * 0.26f * (1 - 0.3f * part);
    } else if (laugh == kLaughSpin) {
        at.turn = unit(around({0, 1, 0}, 4 * kPi * smoothstep(0, 1, part)) * at.turn);
        at.position.y += 0.10f * sin(part * kPi);
    } else if (laugh == kLaughWobble) {
        at.turn = unit(at.turn * around({0, 0, 1}, 0.24f * sin(part * 8 * kPi) * (1 - part)));
    }
    return at;
}

}  // namespace

float share_on_show(const Session::Camera& camera, uint16_t object, int form, const Pose& pose) {
    // The camera may come very close above the Prop that it follows. That one stays unless the camera is all but in it.
    const bool followed = camera.behind && object == (camera.object ? camera.object : kMyself);
    if (swallows(form, pose, camera.at, followed ? 0.04f : 0.12f)) return 0;
    return camera.behind && !followed && crosses(form, pose, camera.at, camera.body) ? kSeeThrough : 1.f;
}

bool learn_bursts(const std::string& content, Effects& effects, Scene& scene, std::string& error) {
    std::vector<ClutterKind> kinds;
    if (!load_clutter_kinds(content, kinds, error)) return false;
    const auto bursts = prop_parts(PropPart::kBurst);
    std::vector<Effects::Burst> all;
    std::vector<std::string> files;
    for (size_t b = 1; b < bursts.size(); ++b) {
        const auto k = std::find_if(kinds.begin(), kinds.end(), [&](const ClutterKind& kind) { return kind.id == bursts[b].id; });
        if (k == kinds.end()) return error = std::string("nothing loose is called ") + bursts[b].id, false;
        using Kind = Effects::Burst;
        const bool flat = k->size.y < 0.6f * min(k->size.x, k->size.z), tall = k->size.y > 1.3f * max(k->size.x, k->size.z);
        const bool thin = k->shape == ClutterKind::Shape::kBox;
        all.push_back({0, 0, k->size, k->flutters ? Kind::kLight : tall ? Kind::kLong : flat || thin ? Kind::kFlat : Kind::kRound});
        files.push_back(k->model);
    }
    std::vector<LooseShape> shapes;
    if (!load_loose_shapes(files, scene, shapes, error)) return false;
    for (size_t b = 0; b < all.size(); ++b) {
        all[b].mesh = shapes[b].mesh, all[b].material = shapes[b].material;
        effects.learn(int(b) + 1, all[b]);
    }
    return true;
}

std::unique_ptr<MatchScene> MatchScene::create(const std::string& content, MapId map, const Kit* you, Scene& scene, std::string& error) {
    MapFile file;
    if (!find_map(content, map, file, error)) return nullptr;
    // Every weapon, because you may choose another one at any time. They load while the map does.
    std::vector<Loading> yours, theirs;
    for (int w = 0; you && w < int(weapon_table().size()); ++w) {
        yours.push_back(load([=](std::string& why) { return first_person_weapon(content, w, you->outfit.weapons[size_t(w)], you->outfit.gloves, you->outfit.hunter, why); }));
        theirs.push_back(load([=](std::string& why) { return carried_weapon(content, w, {}, why); }));
    }
    // And every Hunter, because anyone may join. Who has no movements yet is shown with stand-in shapes.
    std::vector<HunterKind> hunters;
    if (you && (hunters = load_hunter_kinds(content, error)).empty()) return nullptr;
    std::vector<std::future<std::pair<HunterLook, std::string>>> looking;
    for (const HunterKind& h : hunters) looking.push_back(std::async(std::launch::async, [h] { return load_look(h); }));
    HandShapes hands;
    std::string no_hands;
    std::future<bool> gripping;
    if (you) gripping = std::async(std::launch::async, [&] { return load_hand_shapes(content, hands, no_hands); });
    std::unique_ptr<MatchScene> s(new MatchScene(std::move(file)));
    s->hunters_ = std::move(hunters);
    s->content_ = content;
    if (you) s->you_ = *you, s->painted_ = you->outfit.weapons;
    if (!load_map_scene(content, s->map_, scene, error)) return nullptr;
    s->surface_ = seen_surface(map, scene);
    // Still things come first in a scene, and everything from here on moves.
    const Rules rules;
    const int loose = int(s->map_.rules.spots.size()) * (1 + rules.companions);
    const int most = loose + kPlayersPerSide * (1 + rules.decoys);
    if (!s->props_.load(content, map, most, scene, error)) return nullptr;
    for (int i = most - 1; i >= 0; --i) s->free_.push_back(i);
    s->shapes_ = std::make_unique<StandIns>(scene);
    std::vector<std::shared_ptr<const Model>> in_hand, carried;
    if (!finish(yours, in_hand, error) || !finish(theirs, carried, error)) return nullptr;
    std::vector<HunterLook> looks;
    for (auto& l : looking) {
        auto [look, why] = l.get();
        if (!why.empty()) return error = why, nullptr;
        looks.push_back(std::move(look));
    }
    s->figures_ = std::make_unique<HunterFigures>(scene, *s->shapes_, kPlayersPerSide, looks, carried, !you ? PaintedWeapons::Mix() : [content](int weapon, const SkinChoice& finish) {
        std::string why;
        return weapon_paint(content, weapon, finish, SeenFrom::kCarried, why);
    });
    s->weapon_ = std::make_unique<WeaponView>(scene, *s->shapes_, in_hand);
    if (you && !s->weapon_->load_counter(content, scene, error)) return nullptr;
    if (you) s->weapon_->expect(scene, {you->loadout.weapon, you->loadout.weapon + kWeaponSlots});
    if (you && !gripping.get()) return error = no_hands, nullptr;
    if (you) s->guest_ = std::make_unique<GuestHands>(scene, hands, content);
    s->effects_ = std::make_unique<Effects>(scene);
    if (you && !learn_bursts(content, *s->effects_, scene, error)) return nullptr;
    ClutterPlan plan;
    if (!load_clutter(content, map, plan, error)) return nullptr;
    std::vector<std::string> files;
    std::vector<int> which;
    for (const ClutterKind& k : plan.kinds) files.push_back(k.model);
    for (const ClutterThing& t : plan.things) which.push_back(t.kind);
    if (!s->clutter_on_show_.load(files, which, scene, error)) return nullptr;
    std::vector<const SceneModel*> weapons;
    for (size_t w = 0; w < weapon_table().size(); ++w) weapons.push_back(s->weapon_->model(scene, int(w)));
    s->magazines_ = std::make_unique<Magazines>(scene, weapons, plan);
    s->clutter_ = std::make_unique<Clutter>(s->map_.rules.solids, std::move(plan));
    std::vector<SolidShape> movers;
    for (int form : forms_of(map)) movers.push_back(form_table()[size_t(form)].shape());
    s->clutter_->expect(movers);
    return s;
}

// To a replay and back. The same numbers may stand for other things there, and nobody ran from one place to the other.
void MatchScene::start_afresh(Scene& scene) {
    for (auto& [id, body] : bodies_) {
        props_.show(scene, body.slot, -1, {});
        free_.push_back(body.slot);
    }
    bodies_.clear();
    feet_ = {};
    shaking_.stop();
    effects_->clear_air();
    figures_->start_afresh(scene);
    weapon_->start_afresh();
}

void MatchScene::update(Scene& scene, const Session& session, float seconds, const ShownInFull& in_full) {
    seconds *= session.pace();
    clock_ += seconds;
    turn_wheels(scene, clock_);
    const HudState& hud = session.hud();
    if (hud.round != round_) {
        round_ = hud.round;
        effects_->clear();
        brushes_.clear();
        clutter_->reset();
        feet_ = {};
        trails_ = {};
        shaking_.stop();
    }
    if (session.cuts() != cuts_) cuts_ = session.cuts(), start_afresh(scene);
    // Morning while the Props hide, midday for the hunt, sunset for the frenzy. Results keep the last light.
    if (hud.stage != Stage::kRoundOver && hud.stage != Stage::kMatchOver) {
        const Phase phase = hud.stage == Stage::kFrenzy ? Phase::kFinalFrenzy : hud.stage == Stage::kHunt ? Phase::kActiveHunt : Phase::kHiding;
        if (lit_) scene.daylight.change_to(phase);
        else scene.daylight.set(phase);
        lit_ = true;
    }

    Session::Camera view = session.camera();
    if (look_from) view = {.at = look_from->position};
    const Actor& me = session.me();
    camera_.position = view.at;
    camera_.yaw = view.yaw;
    camera_.pitch = view.pitch;
    camera_.field_of_view = field_of_view * view.zoom;
    // Down in a slide the head tips over a little, and the view opens up with the speed.
    const float low = view.first_person && !reduce_motion ? smoothstep(0, 1, me.low) * (1 - 0.7f * me.aim) : 0;
    camera_.roll = radians(2.6f) * low;
    camera_.field_of_view *= 1 + 0.05f * low * saturate(length(float2(me.motion.velocity.x, me.motion.velocity.z)) / 7);
    for (const Event& e : session.events()) shaking_.feel(jolt_of(e, session.own_number(), me));
    shaking_.update(camera_, seconds, shake);
    if (look_from) camera_ = *look_from;

    show_objects(scene, session, seconds);
    for (const Event& e : session.events()) {
        if (e.player == session.own_number()) weapon_->act(e, me);
        else figures_->act(e);
    }
    if (!hunters_.empty()) dress(scene, session, in_full);
    std::vector<Client::Figure> seen = session.hunters();
    for (Client::Figure& f : seen) f.wet = session.solids().water_above(f.position);
    figures_->update(scene, seen, seconds, [&](float3 at) {
        RayHit hit;
        return ground_below(session, at + float3(0, 0.5f, 0), 1, hit) ? hit.point.y : at.y;
    }, in_full, view.at);
    weapon_->nods = shake / kUsualShake;
    weapon_->afloat = Swim().carries(session.solids().water_above(me.motion.position), kHunterEye + 0.15f, Swim().hunter, me.motion.grounded, me.motion.velocity.y);
    weapon_->under = session.solids().water_above(view.at) > 0;
    weapon_->bare = session.replaying() && guest_ && guest_->ready();
    if (counted_ != caught) counted_ = caught, since_ = {};
    const size_t held = me.loadout.weapon[me.slot];
    const bool mine = !session.replay() || session.replay()->hunter == session.my_number();
    weapon_->caught = mine && caught[held] >= 0 ? caught[held] + since_[held] : -1;
    weapon_->update(scene, view.first_person && me.alive ? &me : nullptr, camera_, seconds, session.frenzy(), hud.hunter.waiting_to_start && me.team == Team::kHunters, session.own_number());
    if (weapon_->bare && weapon_->in_use()) guest_->hold(scene, weapon_->in_use()->puppet());
    else if (guest_) guest_->put_away(scene);
    act_out(session);
    show_barrels(session, seconds);
    show_clutter(scene, session, seconds);
    Skip skip;
    skip.all_bodies = true;  // Pieces fall through objects, which could move away beneath them.
    effects_->update(scene, seconds, [&](float3 from, float3 to, float3& at, float3& normal) {
        RayHit hit;
        const float far = length(to - from);
        if (!session.solids().ray(from, (to - from) / far, far, skip, hit)) return false;
        at = hit.point, normal = hit.normal;
        return true;
    }, [&](float3 from, float3 direction, float length, float3& normal) { return session.solids().light(from, direction, length, normal); });
}

void MatchScene::sprint_like(Sprint way) { figures_->sprint = way, weapon_->sprint_like(way); }

bool MatchScene::wear(const Kit& you) {
    if (!(you.outfit.gloves == you_.outfit.gloves) || you.outfit.hunter != you_.outfit.hunter) return false;
    you_ = you;
    return true;
}

// Everyone's looks, and which of them need their pictures in full.
void MatchScene::dress(Scene& scene, const Session& session, const ShownInFull& in_full) {
    const int me = session.my_number();
    const Replay* const replay = session.replay();
    for (int p = 0; p < kMaxPlayers; ++p)
        figures_->wear(p, hunter_of(hunters_, session.kit(p).outfit.hunter, p), session.kit(p), (p != me || replay) && session.hunts(p));
    // What you hold, and what you will hold in the next round. In a replay, what that Hunter held.
    std::vector<uint8_t> mine, theirs;
    if (replay) theirs.assign(std::begin(replay->views.front().me.loadout.weapon), std::end(replay->views.front().me.loadout.weapon));
    mine = theirs;
    if (session.hunts(me)) mine.insert(mine.end(), std::begin(you_.loadout.weapon), std::end(you_.loadout.weapon));
    if (session.me().team == Team::kHunters) mine.insert(mine.end(), std::begin(session.me().loadout.weapon), std::end(session.me().loadout.weapon));
    weapon_->expect(scene, mine);
    if (guest_) {
        GuestHands::Guest guest;
        if (replay) guest = {hunters_[hunter_of(hunters_, session.kit(replay->hunter).outfit.hunter, replay->hunter)].id, session.kit(replay->hunter).outfit.gloves};
        guest_->expect(scene, replay && replay->hunter != me ? &guest : nullptr, in_full);
    }
    for (size_t w = 0; w < weapon_table().size(); ++w) {
        const bool lent = std::find(theirs.begin(), theirs.end(), w) != theirs.end();
        const SkinChoice& finish = (lent ? session.kit(replay->hunter) : you_).outfit.weapons[w];
        if (mixing_[w].valid()) {
            if (mixing_[w].wait_for(std::chrono::seconds(0)) == std::future_status::ready) weapon_->repaint(scene, int(w), mixing_[w].get());
        } else if (!(painted_[w] == finish)) {
            painted_[w] = finish;
            mixing_[w] = std::async(std::launch::async, [content = content_, w, finish = painted_[w]] {
                std::string why;
                return weapon_paint(content, int(w), finish, SeenFrom::kInHand, why);
            });
        }
    }
}

// --- The ground ---

namespace {

// How far water reaches around a place on it, at least and up to 3 metres.
float water_around(const Session& session, float3 at) {
    float room = 3;
    RayHit hit;
    for (int i = 0; i < 8; ++i) {
        const float a = kPi / 4 * float(i);
        for (float r = 0.2f; r < room; r *= 1.35f)
            if (!ground_below(session, at + float3(r * sin(a), 0.1f, r * cos(a)), 0.2f, hit) || hit.material != Material::kWater) room = r / 1.17f;
    }
    return room;
}
float floor_below(const Session& session, float3 at) {
    RayHit hit;
    return ground_below(session, at, 12, hit) ? hit.point.y : at.y - 12;
}

}  // namespace

// The same in water that is deep enough to swim in. Says whether there is any. Below the surface nothing is seen of it.
bool MatchScene::touch_water(const Session& session, Footing& f, float3 foot, float3 before, float radius, float weight, float tall, float seconds) {
    const Solids& solids = session.solids();
    const float deep = solids.water_above(foot);
    // Whoever comes out of it leaves the water where they were.
    const float was = deep > 0 ? 0 : solids.water_above(before);
    if (deep <= 0 && was <= 0) return false;
    const float3 at = deep > 0 ? foot + float3(0, deep, 0) : before + float3(0, was, 0);
    const float down = (before.y - foot.y) / seconds, along = length(float2(foot.x - before.x, foot.z - before.z)) / seconds;
    const auto room = [&] {
        float far = 3;
        for (int i = 0; i < 8; ++i)
            for (float r = 0.2f; r < far; r *= 1.35f)
                if (solids.water_above(at + float3(r * sin(kPi / 4 * float(i)), -0.05f, r * cos(kPi / 4 * float(i)))) <= 0) far = r / 1.17f;
        return far;
    };
    f.next_ring -= seconds;
    const bool out = deep > tall && !f.under;  // Gone below.
    if (solids.water_above(before) <= 0 && down > 1.2f) {
        effects_->splash(at, radius * (1 + 0.10f * min(down, 9.f)), saturate(down / 8) * weight, room());
        f.next_ring = 0.25f;
    } else if (deep <= 0 ? down < -1 : out || (f.under && deep < tall)) {  // Jumped out, dived or came up again.
        effects_->splash(at, radius, 0.35f * weight, room());
        f.next_ring = 0.2f;
    } else if (f.next_ring <= 0 && deep < tall && (along > 0.4f || abs(down) > 0.4f)) {
        f.next_ring = along > 3 ? 0.13f : 0.20f;
        effects_->splash(at, radius * 0.8f, (0.06f + 0.28f * saturate(along / 5)) * weight, room());
    }
    f.under = deep > tall;
    f.falling = 0;
    return true;
}

// Dust or a splash where something comes down, and rings behind whatever moves through water. A Hunter must
// not learn anything here that their eyes don't show them, so only what is on screen counts.
void MatchScene::touch_ground(const Session& session, Footing& f, float3 foot, float radius, float weight, float tall, float seconds, bool slides) {
    const float3 moved = foot - f.last;
    f.last = foot;
    if (!f.known || seconds <= 0 || length(moved) > 30 * seconds + 0.5f) {
        f = {foot, 0, 0, true};
        return;
    }
    const float down = -moved.y / seconds, along = length(float2(moved.x, moved.z)) / seconds;
    if (touch_water(session, f, foot, foot - moved, radius, weight, tall, seconds)) return;
    f.falling = max(f.falling, down);
    f.next_ring -= seconds;
    const bool lands = f.falling > 1.8f && down < 0.3f * f.falling, wades = along > 0.8f && f.next_ring <= 0;
    if (!lands && !wades) return;
    const float speed = f.falling;
    if (lands || down <= 0) f.falling = 0;
    RayHit ground;
    if (!ground_below(session, foot + float3(0, 0.12f, 0), 0.32f, ground)) return;
    if (lands) {
        effects_->land(ground.point, radius, saturate((speed - 1) / 7) * weight, ground.material, ground.material == Material::kWater ? water_around(session, ground.point) : 0);
        f.next_ring = 0.2f;
    } else if (slides && ground.material != Material::kWater) {
        f.next_ring = 0.03f;
        effects_->scrape(ground.point, moved / seconds, ground.material);
    } else {
        f.next_ring = slides ? 0.06f : 0.19f;
        if (ground.material == Material::kWater) effects_->splash(ground.point, radius * 0.6f, 0.10f + 0.35f * saturate(along / 7) * weight, water_around(session, ground.point));
    }
}

// Smoke goes on rising from every barrel that is hot, and Hunters leave dust and part the grass.
void MatchScene::show_barrels(const Session& session, float seconds) {
    float3 at, along;
    for (const Client::Figure& f : session.hunters())
        if (figures_->muzzle(f.player, at, along)) effects_->hold(f.player, at, along, seconds);
    const Actor& me = session.me();
    if (session.camera().first_person && me.alive) effects_->hold(session.own_number(), weapon_->muzzle(), look_direction(camera_), seconds);
    float3 port, out;
    weapon_->port(port, out);
    for (int cases = weapon_->take_cases(); cases > 0; --cases) effects_->eject(port, out, me.loadout.weapon[me.slot], floor_below(session, port));
}

// --- Objects ---

void MatchScene::show_objects(Scene& scene, const Session& session, float seconds) {
    scene.pushes.clear();
    movers_.clear();
    for (auto& [id, body] : bodies_) body.here = false;
    for (const Client::Thing& t : session.things()) show(scene, session, t.id, t.form, t.smoke, t.pose, seconds);
    const Actor& me = session.me();
    if (me.alive && me.team == Team::kProps && me.form >= 0)
        show(scene, session, kMyself, me.form, session.my_look()[PropPart::kSmoke], me.locked ? me.pose() : swaying(me.pose(), session.server_now(), session.my_number()), seconds);
    for (auto b = bodies_.begin(); b != bodies_.end();) {
        if (b->second.here) {
            ++b;
            continue;
        }
        props_.show(scene, b->second.slot, -1, {});
        free_.push_back(b->second.slot);
        b = bodies_.erase(b);
    }
    std::array<bool, kMaxPlayers> here = {};
    const auto walks = [&](int player, float3 foot, bool slides, bool crouches) {
        here[size_t(player)] = true;
        scene.pushes.push_back(float4(foot, 0.30f));
        touch_ground(session, feet_[size_t(player)], foot, 0.26f, 0.8f, kHunterEye, seconds, slides);
        // Treading water makes small rings.
        Footing& f = feet_[size_t(player)];
        if (const float deep = session.solids().water_above(foot); f.next_ring < -0.9f && deep > 1 && deep < kHunterEye) f.next_ring = 0, effects_->splash(foot + float3(0, deep, 0), 0.2f, 0.02f);
        brushes_.go(scene, trails_[size_t(player)], foot, (slides ? Slide{}.eye : crouches ? Crouch{}.eye : kHunterEye) + 0.15f, 1, seconds);
        movers_.push_back({kFirstHunter + uint32_t(player), kHunterFeet, {foot, {}}, true});
    };
    for (const Client::Figure& f : session.hunters())
        if (f.player < kMaxPlayers) walks(f.player, f.position, f.sliding, f.crouching);
    if (me.alive && me.team == Team::kHunters) walks(session.own_number(), me.motion.position, me.slide_for > 0, me.crouched);
    for (size_t i = 0; i < here.size(); ++i)
        if (!here[i]) feet_[i] = {}, trails_[i] = {};
    brushes_.update(scene, seconds);
}

// How an object moves is judged from what is on screen alone, and in the same way for all of them. So
// nothing here can tell a Prop from the thing it copies any sooner than your own eyes could.
void MatchScene::show(Scene& scene, const Session& session, uint16_t id, int form, int smoke, const Pose& pose, float seconds) {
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
    const float3 size = form_table()[size_t(form)].size;
    if (b.form != form) {
        // A puff large enough for the old shape and the new one, and a bounce.
        effects_->change_form(pose.position, max(size, form_table()[size_t(b.form)].size), prop_parts(PropPart::kSmoke)[size_t(smoke)].colour);
        b.form = form;
        b.bounce.change_form();
    }
    const float wide = max(size.x, size.z) * 0.5f;
    scene.pushes.push_back(float4(pose.position, wide));
    movers_.push_back({id, form_table()[size_t(form)].shape(), pose});
    touch_ground(session, b.footing, pose.position, wide, clamp(0.45f + size.x * size.y * size.z * 2, 0.45f, 1.f), size.y, seconds);
    brushes_.go(scene, b.trail, pose.position, size.y, ClothBrushes::weight(size), seconds);
    if (seconds > 0) b.bounce.update((pose.position.y - b.last.y) / seconds, seconds);
    b.last = pose.position;
    Pose at = pose;
    if (b.shaken > 0) {
        b.shaken -= seconds;
        const float much = 0.09f * saturate(b.shaken * 4), t = float(clock_) * 60;
        at.turn = unit(at.turn * Quat{much * sin(t), 0, much * cos(t * 1.3f), 1});
    }
    if (b.laugh >= 0) {
        b.laughed += seconds;
        at = laughing(at, b.laugh, b.laughed);
        if (b.laughed > kLaughLasts) b.laugh = -1;
    }
    props_.show(scene, b.slot, form, at, b.bounce.height(), b.struck * b.struck);
    b.struck = max(b.struck - seconds / 0.22f, 0.f);
    // It gets out of the way quickly and comes back gently.
    const float share = share_on_show(session.camera(), id, form, pose);
    b.there = share < b.there ? max(share, b.there - seconds * 10) : min(share, b.there + seconds * 4);
    props_.fade(scene, b.slot, b.there);
}

// The small things that lie about. Nothing about them comes from the server, so they can say no more than what is on
// screen already.
void MatchScene::show_clutter(Scene& scene, const Session& session, float seconds) {
    Magazines::Falling magazine;
    if (weapon_->let_go(magazine)) {
        magazine.material = weapon_->model(scene, magazine.weapon)->first_material;
        magazines_->let_go(*clutter_, magazine);
    }
    for (const Magazines::Falling& theirs : figures_->let_go()) magazines_->let_go(*clutter_, theirs);
    clutter_->update(seconds, movers_);
    magazines_->show(scene, *clutter_, session.camera().at);
    for (const Clutter::Knock& k : clutter_->knocks())
        if (k.material == Material::kWater) effects_->splash(k.at, 0.06f, 0.25f * saturate(k.speed / 4), water_around(session, k.at));
    for (int i = 0; i < clutter_->size(); ++i) {
        const float3 size = clutter_->kind(i).size;
        const Pose& at = clutter_->pose(i);
        const float near = length(at.position + rotate(at.turn, {0, size.y * 0.5f, 0}) - session.camera().at) - 0.5f * max(size.x, max(size.y, size.z));
        clutter_on_show_.place(scene, i, at, saturate((near - 0.06f) / 0.08f));
    }
}

// --- What happened ---

// The object whose surface is nearest to a point, or null if none is as close as that.
MatchScene::Body* MatchScene::body_at(float3 at, float close) {
    Body* found = nullptr;
    for (auto& [id, body] : bodies_) {
        const float3 size = form_table()[size_t(body.form)].size;
        const float gap = length(at - body.last - float3(0, size.y * 0.5f, 0)) - 0.55f * max(size.x, max(size.y, size.z));
        if (gap < close) close = gap, found = &body;
    }
    return found;
}

void MatchScene::act_out(const Session& session) {
    for (const Event& e : session.events()) {
        if ((e.what == What::kShot || e.what == What::kSwing) && e.player < kMaxPlayers) shot_from_[e.player] = e.at;
        switch (e.what) {
            case What::kShot:
                shot(session, e);
                break;
            case What::kImpact: {
                clutter_->burst(e.at, 0.3f, 2.5f);
                if (e.hit != HitKind::kScenery) {
                    // The nearest object is the one that was hit. It rattles, glows for a moment, and loses chips.
                    Body* const struck = body_at(e.at, 0.1f);
                    if (struck) struck->shaken = 0.28f, struck->struck = 1;
                    effects_->hit(e.at, e.direction, e.material, struck ? struck->form : -1);
                    break;
                }
                // A mark stays only on the map itself, because anything else can move or pop. The unseen walls
                // around the map show nothing at all.
                Skip skip;
                skip.all_bodies = true;
                RayHit wall;
                const bool still = session.solids().ray(e.at + e.direction * 0.04f, -e.direction, 0.08f, skip, wall);
                if (still && wall.see_through) break;
                float3 at = e.at, facing = e.direction;
                const float3 way = e.player < kMaxPlayers ? e.at - shot_from_[e.player] : -e.direction;
                if (still) surface_->meet(dot(way, e.direction) < 0 ? normalize(way) : -e.direction, at, facing);
                effects_->impact(at, facing, e.material, e.detail, still);
                break;
            }
            case What::kStageBegan:
                if (Stage(e.detail) == Stage::kHiding) since_ = {};
                break;
            case What::kPropPopped:
            case What::kDecoyPopped: {
                if (e.what == What::kPropPopped && e.other == session.my_number() && !session.replaying()) ++since_[session.me().loadout.weapon[session.me().slot]];
                if (e.detail < 0 || size_t(e.detail) >= form_table().size()) break;
                const float floor = floor_below(session, e.at);
                clutter_->burst(e.at, 1.2f, 2.5f);
                // `direction` points at the shooter, so the pieces fly the other way.
                if (e.what == What::kPropPopped) effects_->pop(e.at, e.detail, -e.direction, floor);
                else effects_->pop_decoy(e.at, e.detail, floor, e.amount);
                break;
            }
            case What::kLaugh: {
                // It is over, so now it may show itself.
                Body* who = nullptr;
                float nearest = 0.6f;
                for (auto& [id, body] : bodies_) {
                    if ((id == kMyself) != (e.player == session.own_number())) continue;
                    if (const float away = length(e.at - body.last); away < nearest) nearest = away, who = &body;
                }
                if (!who) break;
                who->laugh = e.detail, who->laughed = 0;
                if (e.detail < kLaughHop) who->bounce.speed = 2.6f;
                break;
            }
            case What::kFlashUsed:
                clutter_->burst(e.at, 3, 5);
                effects_->bang(e.at + float3(0, 0.4f, 0), floor_below(session, e.at + float3(0, 0.2f, 0)), soften_flashes);
                break;
            default: break;
        }
    }
}

void MatchScene::shot(const Session& session, const Event& e) {
    if (e.detail < 0 || size_t(e.detail) >= weapon_table().size()) return;
    const Weapon& w = weapon_table()[size_t(e.detail)];
    const bool mine = e.player == session.own_number();
    float3 from = e.at, along = e.direction;
    if (mine) from = weapon_->muzzle(), along = look_direction(camera_);
    if (mine || figures_->muzzle(e.player, from, along)) effects_->fire(e.player, from, along, e.detail);
    float3 port, out;  // Your own cases come out when your weapon throws them.
    if (!mine && figures_->port(e.player, port, out)) effects_->eject(port, out, e.detail, floor_below(session, port));
    Skip skip;
    for (int pellet = 0; pellet < std::min(w.pellets, 5); ++pellet) {
        const float3 way = pellet_direction(e.direction, float(e.amount) / 1000.f, e.seed, pellet);
        RayHit hit;
        const float far = session.solids().shot(e.at, way, w.range, skip, hit) ? hit.distance : w.range;
        effects_->tracer(from, e.at + way * far);
        clutter_->shot(e.at, way, far, w.pellets > 1 ? 0.8f : 2.5f);
    }
}

}  // namespace ph
