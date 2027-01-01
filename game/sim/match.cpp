#include "sim/match.h"

#include <algorithm>

namespace ph {

Pose as_seen(const Object& o, Tick now) {
    if (!o.sways) return on_grid(o.pose);
    const double t = double(now) / kStepsPerSecond, phase = double(o.owner) * 1.7;
    const auto wave = [&](double v) { return sin(float(std::fmod(v, 2 * double(kPi)))); };  // Late in a match a float is too coarse for the time itself.
    const float forward = 0.018f * wave(t * 2.1 + phase), sideways = 0.014f * wave(t * 1.5 + phase * 2);
    return on_grid({o.pose.position, unit(o.pose.turn * Quat{forward * 0.5f, 0, sideways * 0.5f, 1})});
}

Match::Match(Map map, const Rules& rules, uint32_t seed)
    : map_(std::move(map)), rules_(rules), solids_(map_.solids, match_shapes(), map_.waters), random_state_(seed ? seed : 1) {
    for (int i = 0; i < kMaxPlayers; ++i) players_[size_t(i)].colour = uint8_t(i);
    begin(Stage::kWaiting, 0);
}

uint32_t Match::random_bits() {
    random_state_ ^= random_state_ << 13;
    random_state_ ^= random_state_ >> 17;
    random_state_ ^= random_state_ << 5;
    return random_state_;
}

// --- Players ---

int Match::add_player(const std::string& name, bool bot) {
    int on_side[2] = {0, 0}, total = 0;
    for (const Player& p : players_)
        if (p.present) ++on_side[p.side], ++total;
    if (total >= rules_.team_size * 2) return -1;
    for (int i = 0; i < kMaxPlayers; ++i) {
        Player& p = players_[size_t(i)];
        if (p.present) continue;
        const uint8_t colour = p.colour;
        p = {};
        p.colour = colour;
        p.present = true;
        p.bot = bot;
        p.ready = bot;
        p.name = name;
        p.side = on_side[1] < on_side[0] ? 1 : 0;
        const Stage s = round_.stage;
        // Hunters can walk in at any time. A Prop has to wait for the next round once the hunt is on.
        if (s == Stage::kHiding || ((s == Stage::kHunt || s == Stage::kFrenzy) && team_of(p.side) == Team::kHunters)) spawn(i);
        else p.actor.team = s == Stage::kWaiting ? Team::kNone : team_of(p.side);
        return i;
    }
    return -1;
}

void Match::remove_player(int player) {
    Player& p = players_[size_t(player)];
    if (p.object) remove_object(p.object);
    const uint8_t colour = p.colour;
    p = {};
    p.colour = colour;
    copy_bodies();
}

void Match::set_side(int player, int side) {
    Player& p = players_[size_t(player)];
    if (!p.present || p.side == side || (round_.stage != Stage::kWaiting && round_.stage != Stage::kMatchOver)) return;
    int there = 0;
    for (const Player& q : players_) there += q.present && !q.bot && q.side == side;
    if (there >= rules_.team_size) return;
    // Trade places with a bot if the side is full.
    int all = 0;
    for (const Player& q : players_) all += q.present && q.side == side;
    if (all >= rules_.team_size)
        for (Player& q : players_)
            if (q.present && q.bot && q.side == side) {
                q.side = p.side;
                break;
            }
    p.side = uint8_t(side);
}

int Match::living_props() const {
    int n = 0;
    for (const Player& p : players_) n += p.present && p.actor.alive && p.actor.team == Team::kProps;
    return n;
}
int Match::count_props() const {
    int n = 0;
    for (const Player& p : players_) n += p.present && p.actor.team == Team::kProps;
    return n;
}

bool Match::force_form(int player, int form) {
    Player& p = players_[size_t(player)];
    if (!take_form(p.actor, form, around(player))) return false;
    p.actor.health = int16_t(form_table()[size_t(form)].health);
    p.actor.next_random = int16_t(random_form(form));
    remove_object(p.object);
    p.object = add_object(form, p.actor.pose(), Object::Kind::kProp, uint8_t(player)).id;
    copy_bodies();
    return true;
}

// --- Objects ---

uint16_t Match::new_id() {
    for (size_t tries = 0; tries < ids_.size(); ++tries) {
        const uint16_t id = ids_[next_id_];
        next_id_ = (next_id_ + 1) % ids_.size();
        if (!object(id)) return id;
    }
    return 0;
}

const Object* Match::object(uint16_t id) const {
    for (const Object& o : objects_)
        if (o.id == id) return &o;
    return nullptr;
}

Object& Match::add_object(int form, const Pose& pose, Object::Kind kind, uint8_t owner) {
    Object o;
    o.id = new_id();
    o.form = uint16_t(form);
    o.pose = on_grid(pose);
    o.kind = kind;
    o.owner = owner;
    objects_.push_back(o);
    return objects_.back();
}

void Match::remove_object(uint16_t id) {
    objects_.erase(std::remove_if(objects_.begin(), objects_.end(), [&](const Object& o) { return o.id == id; }), objects_.end());
}

void Match::clear_path(float3 from, float3 to, float wide) {
    const float3 way = to - from;
    std::erase_if(objects_, [&](const Object& o) {
        const float along = saturate(dot(o.pose.position - from, way) / dot(way, way));
        const float3 size = form_table()[o.form].size, off = o.pose.position - from - way * along;
        return o.kind == Object::Kind::kLoose && length(float2(off.x, off.z)) < wide + 0.5f * max(size.x, size.z);
    });
}

// Moves living Props' objects to where their players are, and tells the solids about everything.
void Match::copy_bodies() {
    for (Object& o : objects_)
        if (o.kind == Object::Kind::kProp) {
            const Actor& a = players_[o.owner].actor;
            o.pose = a.pose();
            o.sways = !a.locked;
            o.hangs = a.locked && a.hung;
        }
    std::vector<Body>& bodies = solids_.bodies();
    bodies.clear();
    for (const Object& o : objects_) bodies.push_back({o.id, o.form, as_seen(o, now_), o.kind == Object::Kind::kProp});
}

int Match::random_form(int not_this, int tier) {
    std::vector<int> choices;
    for (int f : forms_of(map_.id))
        if (f != not_this && (tier == 0 || form_table()[size_t(f)].tier == tier)) choices.push_back(f);
    return choices.empty() ? not_this : choices[random_bits() % choices.size()];
}

namespace {

// Whether there is ground under enough of it, and on all sides of its middle. Otherwise it would hang over an
// edge, and players would take it for a Prop.
bool stands_firmly(const Solids& solids, ShapeId shape, const Pose& at, const Skip& skip) {
    const float3 size = solids.shape(shape).size;
    int held = 0, left = 0, right = 0, front = 0, behind = 0;
    for (int x = -1; x <= 1; ++x)
        for (int z = -1; z <= 1; ++z) {
            const float3 from = at.position + rotate(at.turn, {float(x) * 0.33f * size.x, 0.05f, float(z) * 0.33f * size.z});
            RayHit hit;
            if (!solids.ray(from, {0, -1, 0}, 0.08f, skip, hit)) continue;
            ++held;
            left += x < 0, right += x > 0, front += z > 0, behind += z < 0;
        }
    return held >= 5 && left && right && front && behind;
}

}  // namespace

void Match::scatter_objects() {
    objects_.clear();
    ids_.resize(1023);
    for (size_t i = 0; i < ids_.size(); ++i) ids_[i] = uint16_t(i + 1);
    for (size_t i = ids_.size() - 1; i > 0; --i) std::swap(ids_[i], ids_[random_bits() % (i + 1)]);
    next_id_ = 0;
    solids_.bodies().clear();
    // Whoever starts a round between a wall and a few crates has to be able to walk away.
    const auto in_the_way = [&](int form, float3 at) {
        const float3 size = form_table()[size_t(form)].size;
        const float reach = 0.5f * length(float2(size.x, size.z)) + kClearOfStarts;
        for (const std::vector<Spawn>* side : {&map_.hunter_spawns, &map_.prop_spawns})
            for (const Spawn& start : *side)
                if (abs(start.at.y - at.y) < 2 && length(float2(start.at.x - at.x, start.at.z - at.z)) < reach) return true;
        return false;
    };
    auto place = [&](float3 at, int tier, float yaw_degrees) {
        const int form = random_form(-1, tier);
        const float off = (random() - 0.5f) * 50, about = random() < 0.3f ? 180.f : 0.f;
        const Quat turn = turned_by(radians(yaw_degrees + off + about));
        Pose rest;
        // Let it down onto the map, never onto another object, and then away from its neighbours.
        Skip map_only;
        map_only.all_bodies = true;
        const auto let_down = [&] {
            SweepHit hit;
            if (!make_room(solids_, ShapeId(form), turn, map_only, at, 0.7f) || !solids_.sweep(ShapeId(form), {at, turn}, {0, -1.2f, 0}, map_only, hit) || hit.normal.y < 0.6f) return false;
            at.y -= hit.distance - 0.002f;
            return true;
        };
        if (!let_down() || !make_room(solids_, ShapeId(form), turn, {}, at, 0.7f)) return;
        const float before = at.y;
        if (!let_down() || abs(at.y - before) > 0.3f || !solids_.fits(ShapeId(form), {at, turn}, {})) return;
        if (!find_rest(solids_, ShapeId(form), {at, turn}, {}, rest) || !stands_firmly(solids_, ShapeId(form), rest, map_only)) return;
        if (in_the_way(form, rest.position)) return;
        const Object& o = add_object(form, rest, Object::Kind::kLoose, kNobody);
        solids_.bodies().push_back({o.id, o.form, o.pose, false});
    };
    for (const LooseSpot& spot : map_.spots) {
        if (random() > rules_.loose_fill) continue;
        int tier = 0;
        do tier = 1 + int(random_bits() % 3);
        while (!(spot.tiers >> (tier - 1) & 1));
        place(spot.at, tier, spot.yaw);
        // Smaller things gather around it, as they do on a market square.
        const int more = int(random_bits() % uint32_t(rules_.companions + 1));
        for (int i = 0; i < more; ++i) {
            const float angle = random() * 2 * kPi, away = 0.7f + random() * 0.9f;
            const float3 at = spot.at + float3(cos(angle) * away, 0, sin(angle) * away);
            RayHit wall;
            if (solids_.ray(spot.at, normalize(at - spot.at), away, {0, false, true, {}}, wall)) continue;
            const int tier_near = !(spot.tiers & 1) ? 3 : 2 + int(random_bits() % 2);
            place(at, tier_near, random() * 360);
        }
    }
}

// --- Rounds ---

void Match::begin(Stage stage, float seconds) {
    round_.stage = stage;
    round_.stage_began = now_;
    round_.stage_ends = seconds > 0 ? now_ + Tick(ticks(seconds)) : 0;
    Event e;
    e.what = What::kStageBegan;
    e.detail = int16_t(stage);
    say(e);
}

void Match::spawn(int player) {
    Player& p = players_[size_t(player)];
    if (p.object) remove_object(p.object);
    p.object = 0;
    p.popped_at = 0;
    p.popped_by = kNobody;
    p.popped_form = -1;
    p.decoys_shot = p.shots_missed = 0;
    p.last_hurt = 0;
    Actor a;
    a.team = team_of(p.side);
    a.alive = true;
    const std::vector<Spawn>& places = a.team == Team::kHunters ? map_.hunter_spawns : map_.prop_spawns;
    // Another place every round, or everyone would soon know who starts where.
    size_t before = first_place_;
    for (int i = 0; i < player; ++i) before += players_[size_t(i)].present && players_[size_t(i)].side == p.side;
    const Spawn& place = places[before % places.size()];
    a.motion.position = place.at + float3(0, 0.05f, 0);
    a.yaw = place.yaw;
    if (a.team == Team::kHunters) {
        make_room(solids_, hunter_shape(), {}, {}, a.motion.position, 2);
        give_weapons(a, p.loadout);
    } else {
        a.changes = int8_t(rules_.form_changes);
        a.decoys = int8_t(rules_.decoys);
        a.flashes = int8_t(rules_.flashes);
        const int tiers[4] = {1, 2, 3, 3};
        for (int i = 0; i < 4; ++i) {
            int form = 0;
            for (int tries = 0; tries < 20; ++tries) {
                form = random_form(-1, tiers[i]);
                if (std::find(a.offered, a.offered + i, form) == a.offered + i) break;
            }
            a.offered[i] = int16_t(form);
        }
        a.turn = turned_by(a.yaw + kPi);
        // Start as the medium one. It always finds room.
        if (!take_form(a, a.offered[1], {solids_, rules_, round_.stage, 0})) a.form = a.offered[1];
        a.next_random = int16_t(random_form(a.form));
        a.health = int16_t(form_table()[size_t(a.form)].health);
    }
    p.actor = a;
    if (a.team == Team::kProps) p.object = add_object(a.form, a.pose(), Object::Kind::kProp, uint8_t(player)).id;
}

void Match::begin_round() {
    ++round_.round;
    if (round_.round > 1) round_.hunting_side ^= 1;
    round_.winner = Team::kNone;
    round_.last_prop = round_.found_by = kNobody;
    round_.last_form = -1;
    round_.ticks_to_spare = 0;
    round_.whistle_at = round_.whistle_from = 0;
    round_.round_ends = 0;
    begin(Stage::kHiding, rules_.hiding_seconds);
    scatter_objects();
    first_place_ = random_bits();
    for (int i = 0; i < kMaxPlayers; ++i) players_[size_t(i)].object = 0;
    for (int i = 0; i < kMaxPlayers; ++i)
        if (players_[size_t(i)].present) spawn(i);
    copy_bodies();
    for (Past& p : past_) p = {};
}

void Match::end_round(Team winner) {
    round_.winner = winner;
    round_.ticks_to_spare = round_.round_ends > now_ ? round_.round_ends - now_ : 0;
    round_.whistle_at = 0;
    for (int i = 0; i < kMaxPlayers; ++i) {
        Player& p = players_[size_t(i)];
        if (!p.present || p.actor.team != Team::kProps || !p.actor.alive) continue;
        ++p.score.rounds_survived;
        round_.last_prop = uint8_t(i);
        round_.last_form = p.actor.form;
    }
    const int side = winner == Team::kHunters ? round_.hunting_side : round_.hunting_side ^ 1;
    const float replay = round_.found_by != kNobody ? rules_.last_catch_seconds : 0;
    if (++round_.wins[size_t(side)] >= rules_.wins_needed) {
        round_.match_winner = int8_t(side);
        begin(Stage::kMatchOver, rules_.match_over_seconds + replay);
        for (Player& p : players_) p.wants_rematch = p.bot;
    } else {
        begin(Stage::kRoundOver, rules_.round_over_seconds + replay);
    }
}

void Match::advance_round() {
    const bool due = round_.stage_ends && now_ >= round_.stage_ends;
    switch (round_.stage) {
        case Stage::kWaiting: {
            int here[2] = {0, 0};
            bool all_ready = true;
            for (const Player& p : players_)
                if (p.present) {
                    ++here[p.side];
                    all_ready = all_ready && p.ready;
                }
            const bool enough = here[0] > 0 && here[1] > 0 && (all_ready || start_early);
            if (!enough) round_.stage_ends = 0;
            else if (!round_.stage_ends) round_.stage_ends = now_ + Tick(ticks(rules_.waiting_seconds));
            else if (due) begin_round();
            break;
        }
        case Stage::kHiding:
            if (!due) break;
            round_.round_ends = now_ + Tick(ticks(rules_.hunt_seconds));
            begin(Stage::kHunt, rules_.hunt_seconds - rules_.frenzy_seconds);
            round_.whistle_from = now_;
            round_.whistle_at = now_ + Tick(ticks(mix(rules_.whistle_every_min, rules_.whistle_every_max, random())));
            break;
        case Stage::kHunt:
        case Stage::kFrenzy:
            if (living_props() == 0) end_round(Team::kHunters);
            else if (now_ >= round_.round_ends) end_round(Team::kProps);
            else if (due && round_.stage == Stage::kHunt) begin(Stage::kFrenzy, rules_.frenzy_seconds);
            break;
        case Stage::kRoundOver:
            if (due) begin_round();
            break;
        case Stage::kMatchOver: {
            bool again = true, any = false;
            for (const Player& p : players_)
                if (p.present) {
                    any = true;
                    again = again && p.wants_rematch;
                }
            if (!(any && again && now_ > round_.stage_began + Tick(ticks(3))) && !due) break;
            const bool rematch = any && again;
            round_ = {};
            objects_.clear();
            for (Player& p : players_) {
                p.score = {};
                p.object = 0;
                p.actor = {};
                p.ready = p.bot || rematch;
                p.wants_rematch = false;
            }
            copy_bodies();
            begin(Stage::kWaiting, 0);
            break;
        }
    }
}

// --- One step ---

void Match::step(const std::array<Input, kMaxPlayers>& inputs) {
    ++now_;
    events_.clear();
    advance_round();

    std::vector<Event> happened;
    std::vector<std::pair<int, Event>> all;
    for (int i = 0; i < kMaxPlayers; ++i) {
        Player& p = players_[size_t(i)];
        if (!p.present || !p.actor.alive) continue;
        happened.clear();
        step_actor(p.actor, inputs[size_t(i)], around(i), happened);
        for (Event& e : happened) {
            e.player = uint8_t(i);
            e.object = p.object;
            all.push_back({i, e});
        }
        if (p.actor.team == Team::kProps && (round_.stage == Stage::kHunt || round_.stage == Stage::kFrenzy)) ++p.score.ticks_survived;
    }
    copy_bodies();
    remember();
    for (const auto& [player, event] : all) handle(player, inputs[size_t(player)], event);
    if (round_.whistle_at && now_ >= round_.whistle_at) whistle();
    if (round_.stage == Stage::kRoundOver || round_.stage == Stage::kMatchOver) laugh();
    copy_bodies();
}

void Match::remember() {
    Past& now = past_[now_ % kPast];
    now.tick = now_;
    for (int i = 0; i < kMaxPlayers; ++i) {
        const Player& p = players_[size_t(i)];
        const Object* o = p.object ? object(p.object) : nullptr;
        if (o && p.actor.alive) now.props[size_t(i)] = {true, p.object, p.actor.form, as_seen(*o, now_)};
        else now.props[size_t(i)] = {};
    }
}

// Whoever is still there when the round is over, one after the other. If the last catch is shown first, they wait for its end.
void Match::laugh() {
    Tick when = round_.stage_began + Tick(ticks(0.8f + (round_.found_by != kNobody ? rules_.last_catch_seconds : 0)));
    for (int i = 0; i < kMaxPlayers; ++i) {
        const Player& p = players_[size_t(i)];
        if (!p.present || !p.actor.alive || p.actor.team != Team::kProps) continue;
        if (now_ == when) {
            Event e;
            e.what = What::kLaugh;
            e.player = uint8_t(i);
            e.detail = p.look[PropPart::kLaugh];
            e.at = p.actor.motion.position;
            say(e);
        }
        when += Tick(ticks(0.45f));
    }
}

void Match::whistle() {
    for (int i = 0; i < kMaxPlayers; ++i) {
        Player& p = players_[size_t(i)];
        if (!p.present || !p.actor.alive || p.actor.team != Team::kProps) continue;
        Event e;
        e.what = What::kWhistle;
        e.player = uint8_t(i);
        e.object = p.object;
        // Never depends on the form. That would give it away. Not the same one twice in a row.
        const int which = p.last_whistle < 0 ? int(random_bits() % kWhistles) : (p.last_whistle + 1 + int(random_bits() % (kWhistles - 1))) % kWhistles;
        p.last_whistle = int8_t(which);
        e.detail = int16_t(which);
        e.seed = random_bits() & 0xFF;
        e.at = p.actor.motion.position + float3(0, form_table()[size_t(p.actor.form)].size.y * 0.5f, 0);
        say(e);
    }
    round_.whistle_from = now_;
    round_.whistle_at = now_ + Tick(ticks(mix(rules_.whistle_every_min, rules_.whistle_every_max, random())));
}

// Turns what a player did into what it means for everyone.
void Match::handle(int player, const Input& input, Event e) {
    Player& p = players_[size_t(player)];
    if (!p.actor.alive) return;  // Popped earlier in this same step.
    switch (e.what) {
        case What::kShot:
            say(e);
            resolve_shot(player, input, e);
            return;
        case What::kBlow:
            resolve_blow(player, input, e);
            return;
        case What::kFormChange: {
            // Health carries over as a share, so changing form never heals.
            const int before = form_table()[p.object ? object(p.object)->form : uint16_t(p.actor.form)].health;
            const int after = form_table()[size_t(p.actor.form)].health;
            p.actor.health = int16_t(std::max(1, (p.actor.health * after + before - 1) / before));
            // The number stays, so that whoever is looking sees a puff of smoke and not one thing gone and another there.
            // Hunters have numbers of their own for everything, and lose this one when it changes out of their sight.
            const uint16_t same = p.object;
            remove_object(same);
            Object& now = add_object(p.actor.form, p.actor.pose(), Object::Kind::kProp, uint8_t(player));
            if (same) now.id = same;
            p.object = now.id;
            e.object = p.object;
            if (p.actor.next_random < 0 || p.actor.next_random == p.actor.form) p.actor.next_random = int16_t(random_form(p.actor.form));
            say(e);
            return;
        }
        case What::kNoRoom:
            p.actor.next_random = int16_t(random_form(p.actor.form));  // Perhaps the next one fits.
            say(e);
            return;
        case What::kDecoyDropped: {
            Pose pose = p.actor.locked ? p.actor.rest : p.actor.pose();
            Skip skip;
            skip.self = p.object;
            skip.living = true;
            Pose rest;
            if (!p.actor.locked && find_rest(solids_, ShapeId(p.actor.form), pose, skip, rest)) pose = rest;
            Object& decoy = add_object(p.actor.form, pose, Object::Kind::kDecoy, uint8_t(player));
            decoy.hangs = p.actor.locked && p.actor.hung;
            decoy.health = int16_t(std::max(1.f, float(form_table()[size_t(p.actor.form)].health) * rules_.decoy_health));
            e.object = decoy.id;
            e.at = pose.position;
            say(e);
            return;
        }
        case What::kFlashUsed:
            say(e);
            resolve_flash(player, e);
            return;
        default:
            say(e);
    }
}

Match::Struck Match::strike(float3 from, float3 direction, float range, float seen) const {
    Struck s;
    Skip living;
    living.living = true;
    s.any = solids_.shot(from, direction, range, living, s.hit);
    float nearest = s.any ? s.hit.distance : range;
    if (s.any && s.hit.body) {
        s.object = uint16_t(s.hit.body);
        const Object* o = object(s.object);
        s.kind = o && o->kind == Object::Kind::kDecoy ? HitKind::kDecoy : HitKind::kScenery;
    }
    // Living Props are tested where the shooter saw them, blended between two remembered steps.
    const Tick whole = Tick(seen);
    const Past &a = past_[whole % kPast], &b = past_[(whole + 1) % kPast];
    for (int i = 0; i < kMaxPlayers; ++i) {
        if (!players_[size_t(i)].actor.alive || players_[size_t(i)].actor.team != Team::kProps) continue;
        Past::Prop then = a.tick == whole ? a.props[size_t(i)] : past_[now_ % kPast].props[size_t(i)];
        if (!then.there) continue;
        if (a.tick == whole && b.tick == whole + 1 && b.props[size_t(i)].object == then.object) {
            const float t = seen - float(whole);
            then.pose.position = mix(then.pose.position, b.props[size_t(i)].pose.position, t);
            then.pose.turn = blend(then.pose.turn, b.props[size_t(i)].pose.turn, t);
        }
        RayHit hit;
        if (!solids_.ray_at(ShapeId(then.form), then.pose, from, direction, range, hit) || hit.distance >= nearest) continue;
        nearest = hit.distance;
        s.any = true;
        s.hit = hit;
        s.prop = i;
        s.object = then.object;
        s.kind = HitKind::kProp;
    }
    if (s.any && s.object) s.hit.material = s.prop >= 0 ? form_table()[size_t(players_[size_t(s.prop)].actor.form)].sound : object(s.object) ? form_table()[object(s.object)->form].sound : Material::kWood;
    return s;
}

namespace {
float seen_tick(const Input& input, Tick now, float furthest_seconds) {
    const float earliest = float(now) - furthest_seconds * kStepsPerSecond;
    const float asked = input.seen ? float(double(input.seen) / 256.0) : float(now);
    return clamp(asked, max(earliest, 1.f), float(now));
}
}  // namespace

HitKind Match::damage_prop(int prop, int by, int damage, float3 from) {
    Player& p = players_[size_t(prop)];
    Player& shooter = players_[size_t(by)];
    ++shooter.score.prop_hits;
    p.actor.health = int16_t(p.actor.health - damage);
    p.last_hurt = now_;
    Event e;
    e.player = uint8_t(prop);
    e.other = uint8_t(by);
    e.object = p.object;
    e.amount = int16_t(damage);
    e.at = p.actor.motion.position + float3(0, form_table()[size_t(p.actor.form)].size.y * 0.5f, 0);
    e.direction = normalize(from - e.at);
    e.material = form_table()[size_t(p.actor.form)].sound;
    e.detail = p.actor.form;
    if (p.actor.health > 0) {
        e.what = What::kPropHurt;
        say(e);
        return HitKind::kProp;
    }
    ++shooter.score.pops;
    p.actor.health = 0;
    p.actor.alive = false;
    p.popped_at = now_;
    p.popped_by = uint8_t(by);
    p.popped_form = p.actor.form;
    round_.last_prop = uint8_t(prop);
    round_.last_form = p.actor.form;
    round_.found_by = uint8_t(by);
    e.what = What::kPropPopped;
    say(e);
    remove_object(p.object);
    p.object = 0;
    return HitKind::kPop;
}

HitKind Match::damage_decoy(uint16_t id, int by, int damage, float3 from) {
    for (Object& o : objects_) {
        if (o.id != id) continue;
        o.health = int16_t(o.health - damage);
        Player& owner = players_[o.owner];
        ++owner.decoys_shot;
        ++owner.score.shots_baited;
        if (o.health > 0) return HitKind::kDecoy;
        ++players_[size_t(by)].score.decoys_popped;
        Event e;
        e.what = What::kDecoyPopped;
        e.player = o.owner;
        e.other = uint8_t(by);
        e.object = o.id;
        e.detail = int16_t(o.form);
        e.amount = owner.look[PropPart::kBurst];
        e.at = o.pose.position + rotate(o.pose.turn, {0, form_table()[o.form].size.y * 0.5f, 0});
        e.direction = normalize(from - e.at);
        e.material = form_table()[o.form].sound;
        say(e);
        remove_object(id);
        return HitKind::kDecoy;
    }
    return HitKind::kScenery;
}

void Match::resolve_shot(int player, const Input& input, const Event& shot) {
    const Weapon& w = weapon_table()[size_t(shot.detail)];
    const float seen = seen_tick(input, now_, rules_.furthest_rewind);
    // Pellets that hit the same thing count as one blow.
    struct Total {
        int prop;
        uint16_t object;
        float damage = 0;
        Event impact;
    };
    std::vector<Total> totals;
    std::array<bool, kMaxPlayers> hit_prop = {}, near_prop = {};
    for (int pellet = 0; pellet < w.pellets; ++pellet) {
        const float3 direction = pellet_direction(shot.direction, float(shot.amount) / 1000.f, shot.seed, pellet);
        const Struck s = strike(shot.at, direction, w.range, seen);
        const float reached = s.any ? s.hit.distance : w.range;
        for (int i = 0; i < kMaxPlayers; ++i) {
            const Player& p = players_[size_t(i)];
            if (!p.actor.alive || p.actor.team != Team::kProps) continue;
            if (s.prop == i) hit_prop[size_t(i)] = true;
            const float3 middle = p.actor.motion.position + float3(0, form_table()[size_t(p.actor.form)].size.y * 0.5f, 0);
            const float3 closest = shot.at + direction * clamp(dot(middle - shot.at, direction), 0, reached);
            if (length(closest - middle) < 1.4f) near_prop[size_t(i)] = true;
        }
        if (!s.any) continue;
        Total* total = nullptr;
        for (Total& t : totals)
            if (t.prop == s.prop && t.object == s.object && s.object) total = &t;
        if (!total) {
            Event impact;
            impact.what = What::kImpact;
            impact.player = uint8_t(player);
            impact.hit = s.kind;
            impact.at = s.hit.point;
            impact.direction = s.hit.normal;
            impact.material = s.hit.material;
            impact.object = s.object;
            impact.detail = shot.detail;
            totals.push_back({s.prop, s.object, 0, impact});
            total = &totals.back();
        }
        total->damage += damage_at(w, s.hit.distance);
    }
    for (int i = 0; i < kMaxPlayers; ++i)
        if (near_prop[size_t(i)] && !hit_prop[size_t(i)]) {
            ++players_[size_t(i)].shots_missed;
            ++players_[size_t(i)].score.shots_baited;
        }
    for (Total& t : totals) {
        const int damage = int(t.damage + 0.5f);
        if (t.prop >= 0 && players_[size_t(t.prop)].actor.alive) t.impact.hit = damage_prop(t.prop, player, damage, shot.at);
        else if (t.impact.hit == HitKind::kDecoy) t.impact.hit = damage_decoy(t.object, player, damage, shot.at);
        t.impact.amount = int16_t(t.impact.hit == HitKind::kScenery ? 0 : damage);
        if (t.impact.hit != HitKind::kScenery) players_[size_t(player)].actor.fight = 1;  // Shooting at a decoy they believe in one.
        say(t.impact);
    }
}

void Match::resolve_blow(int player, const Input& input, const Event& blow) {
    const Weapon& w = weapon_table()[size_t(blow.detail)];
    const float seen = seen_tick(input, now_, rules_.furthest_rewind);
    const float3 side = normalize(cross(blow.direction, {0, 1, 0})), up = cross(side, blow.direction);
    Struck best;
    // The middle first, then a ring around it. Something alive or fake beats plain scenery.
    for (int i = 0; i < 9; ++i) {
        const float a = kPi / 4 * float(i), out = i ? w.swing_radius : 0;
        const float3 way = normalize(blow.direction * w.swing_reach + (side * cos(a) + up * sin(a)) * out);
        const Struck s = strike(blow.at, way, w.swing_reach, seen);
        if (s.any && (!best.any || int(s.kind) > int(best.kind))) best = s;
    }
    if (!best.any) return;
    Event impact;
    impact.what = What::kImpact;
    impact.player = uint8_t(player);
    impact.hit = best.kind;
    impact.at = best.hit.point;
    impact.direction = best.hit.normal;
    impact.material = best.hit.material;
    impact.object = best.object;
    impact.detail = blow.detail;
    const int damage = int(w.damage);
    if (best.prop >= 0) impact.hit = damage_prop(best.prop, player, damage, blow.at);
    else if (best.kind == HitKind::kDecoy) impact.hit = damage_decoy(best.object, player, damage, blow.at);
    impact.amount = int16_t(impact.hit == HitKind::kScenery ? 0 : damage);
    if (impact.hit != HitKind::kScenery) players_[size_t(player)].actor.fight = 1;
    say(impact);
}

void Match::resolve_flash(int player, const Event& flash) {
    for (int i = 0; i < kMaxPlayers; ++i) {
        Player& p = players_[size_t(i)];
        if (!p.present || !p.actor.alive || p.actor.team != Team::kHunters) continue;
        const Eye eye = hunter_eye(p.actor);
        const float3 way = flash.at - eye.at;
        const float distance = length(way);
        if (distance > rules_.flash_radius) continue;
        Skip skip;
        skip.living = true;
        RayHit hit;
        if (distance > 0.3f && solids_.ray(eye.at, way / distance, distance - 0.2f, skip, hit)) continue;
        // Full strength facing it, about a third with your back to it.
        const float facing = saturate(0.65f + 0.75f * dot(eye.direction, way / max(distance, 0.01f)));
        const float strength = max(0.3f, facing) * mix(1.f, 0.6f, distance / rules_.flash_radius);
        p.actor.blind = max(p.actor.blind, rules_.blind_seconds * strength);
        p.actor.blind_from = max(p.actor.blind, 0.01f);
        p.actor.fight = 1;
        p.actor.slowed = max(p.actor.slowed, rules_.slow_seconds * strength);
        Event e;
        e.what = What::kBlinded;
        e.player = uint8_t(i);
        e.other = uint8_t(player);
        e.amount = int16_t(strength * 100);
        e.at = eye.at;
        say(e);
    }
}

}  // namespace ph
