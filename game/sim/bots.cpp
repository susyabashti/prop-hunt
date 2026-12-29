#include "sim/bots.h"

namespace ph {
namespace {

// How suspicious something has to be before a Hunter goes after it. With this and the numbers in Bot::hunt(),
// Hunters and Props of the same skill win about as many rounds each, on every map. tools/bot_matches.cpp measures that.
constexpr float kSuspicious = 1.93f;
constexpr float kInTheAir = 0.12f;  // How often a Prop hides in the middle of a jump.
constexpr float kWalksFor = 12;   // Seconds that it takes the trouble to walk to something suspicious.
constexpr float kSeesUp = 28 * kPi / 180;  // How far above the middle of the picture it still sees things.
constexpr float kRemembers = 30;  // Seconds that a Hunter remembers where a whistle came from.

bool in_the_open(const Match& match, float3 from, float3 to, uint32_t target) {
    const float3 way = to - from;
    const float distance = length(way);
    if (distance < 0.2f) return true;
    Skip skip;
    skip.self = target;
    return match.solids().clear(from, way / distance, distance - 0.05f, skip);
}

float3 middle_of(const Object& o) { return o.pose.position + rotate(o.pose.turn, {0, form_table()[o.form].size.y * 0.5f, 0}); }

}  // namespace

Input Bot::think(const Match& match, int player) {
    Input in;
    const Player& p = match.players()[size_t(player)];
    const Actor& me = p.actor;
    if (!me.alive) return in;
    player_ = player;
    if (round_ != match.round().round) {
        round_ = match.round().round;
        start_round(match, me);
    }
    if (me.motion.grounded) {
        stood_ = me.motion.position;
    } else if (match.solids().water_above(me.motion.position) > 0) {
        // The ways lead over the floor of the pool. Whoever swims follows them from above.
        Skip map_only;
        map_only.all_bodies = true;
        RayHit floor;
        if (match.solids().ray(me.motion.position + float3(0, 0.05f, 0), {0, -1, 0}, 10, map_only, floor)) stood_ = floor.point;
    }
    if (me.team == Team::kHunters) hunt(match, me, in);
    else hide(match, p, in);
    in.buttons |= take_over(me, yaw_, pitch_);
    in.set_look(yaw_, pitch_);
    in.seen = match.now() * 256;
    return in;
}

void Bot::start_round(const Match& match, const Actor& me) {
    yaw_ = me.yaw;
    pitch_ = 0;
    path_.clear();
    seen_.clear();
    heard_ = {};
    trail_.clear();
    blocked_at_ = 0;
    target_ = 0;
    sure_ = false;
    next_check_ = match.now() + Tick(ticks(match.rules().hiding_seconds + random() * 12));
    plan_ = Plan::kChoose;
    plan_since_ = match.now();
    patience_ = 0.5f + random() * 3;
    health_ = me.health;
    last_at_ = stood_ = me.motion.position;
    stuck_ = 0;
    whistled_ = 0;
    resting_ = airy_ = false;
    glance_ = match.now() + Tick(ticks(random() * 6));
}

void Bot::go_to(const Match& match, const Actor& me, float3 where) {
    goal_ = where;
    // Loose objects, decoys and Props alike. What it can step over does not count.
    std::vector<Paths::Thing> things;
    things.reserve(match.objects().size());
    const uint32_t self = match.around(player_).self;
    for (const Object& o : match.objects())
        if (o.id != self) things.push_back({o.pose, form_table()[o.form].size});
    // Nor through where it could not get on a moment ago.
    if (blocked_at_ && match.now() - blocked_at_ < Tick(ticks(20))) things.push_back({{blocked_, {}}, {0.7f, 1.2f, 0.7f}, 40});
    // In the middle of a jump the nearest place to stand may be the top of a railing.
    path_ = paths_->find(me.motion.grounded ? me.motion.position : stood_, where, things);
    step_ = 0;
    nearing_ = size_t(-1);
    stuck_ = 0;
    planned_ = match.now();
}

void Bot::look_at(float3 eye, float3 target, float quickness, float2 kick) {
    const float3 way = normalize(target - eye);
    const float yaw = atan2(-way.x, -way.z) + radians(kick.y), pitch = asin(clamp(way.y, -1, 1)) - radians(kick.x);
    const float follow = 1 - exp(-quickness * kStepSeconds);
    yaw_ = wrap_angle(yaw_ + wrap_angle(yaw - yaw_) * follow);
    pitch_ += (pitch - pitch_) * follow;
}

float Bot::way_round(const Match& match, const Actor& me, float3 way, float left) const {
    const bool hunter = me.team == Team::kHunters;
    const ShapeId shape = hunter ? hunter_shape() : ShapeId(me.form);
    const Pose from{me.motion.position + float3(0, Gait().step_up + 0.03f, 0), hunter ? Quat{} : me.turn};
    Skip skip;
    skip.living = true;
    skip.self = match.around(player_).self;
    skip = skip_overlapping(match.solids(), shape, from, skip);
    const float ahead = min(1.1f, left);
    // Straight on if possible, then ever further round, on the side it has already chosen first.
    const float side = side_;
    float best = 0, furthest = -1;
    for (float turn : {0.f, 0.45f, -0.45f, 0.9f, -0.9f, 1.35f, -1.35f, 1.9f, -1.9f}) {
        SweepHit hit;
        const float3 there = rotate(turned_by(turn * side), way);
        if (!match.solids().sweep(shape, from, there * ahead, skip, hit)) return turn * side;
        if (hit.distance > furthest + 0.1f) furthest = hit.distance, best = turn * side;
    }
    return best;
}

float Bot::straight_ahead(const Actor& me) const {
    const float3 from = me.motion.position;
    const float3 way = normalize(float3(me.motion.velocity.x, 0, me.motion.velocity.z));
    float far = 0;
    for (size_t i = step_; i < path_.size(); ++i) {
        const float3 to = path_[i] - from, flat(to.x, 0, to.z);
        const float along = dot(flat, way);
        if (abs(to.y) > 0.3f || length(flat - way * along) > 0.4f) break;
        far = along;
    }
    return far;
}

bool Bot::follow(const Match& match, const Actor& me, Input& in, bool sprint) {
    const float3 at = me.motion.position;
    while (step_ < path_.size()) {
        const float3 left = path_[step_] - at;
        // Cutting corners is fine on the flat, but at the foot of a staircase it leads into its side.
        // The last point may be the thing itself, which can stand higher.
        const bool last = step_ + 1 == path_.size(), climbs = !last && path_[step_ + 1].y - path_[step_].y > 0.15f;
        const float near = climbs ? 0.18f : last ? 0.3f : 0.45f;
        if (length(float2(left.x, left.z)) > near || (!last && left.y > 0.45f)) break;
        ++step_;
    }
    if (step_ >= path_.size()) return true;
    const float3 straight(path_[step_].x - at.x, 0, path_[step_].z - at.z);
    const float left = length(straight);
    // Fell off the way, or gets no closer to the next point: look for another one from here. A point far below is
    // a drop that belongs to the way.
    if (step_ != nearing_ || left < nearest_ - 0.15f) nearing_ = step_, nearest_ = left, nearer_ = match.now();
    const Tick waited = match.now() - nearer_;
    const auto blocked = [&] {
        blocked_ = path_[step_];
        blocked_at_ = match.now();
        return true;
    };
    if (path_[step_].y - at.y > 1.3f || left > 3) return true;
    if (waited > Tick(ticks(2.5f))) return blocked();
    if (waited > Tick(ticks(0.9f))) {
        // Furniture all across the way. Over it, then.
        steer_ = 0;
        if (waited % 45 < 3) in.buttons |= kJump;
    } else if (match.now() - looked_ >= 6) {
        looked_ = match.now();
        steer_ = way_round(match, me, normalize(straight), left);
        if (steer_ != 0) side_ = steer_ < 0 ? -1.f : 1.f;
        if (steer_ != 0 && step_ + 1 == path_.size() && left < 1.4f) return true;  // Next to what it came to see.
    }
    const float3 way = rotate(turned_by(steer_), normalize(straight));
    const float3 forward(-sin(yaw_), 0, -cos(yaw_)), right(cos(yaw_), 0, -sin(yaw_));
    float2 stick(dot(way, right), dot(way, forward));

    // Still stuck: hop once in a while, step aside, then find another way.
    const float moved = length(at - last_at_);
    last_at_ = at;
    stuck_ = moved < 0.012f ? stuck_ + kStepSeconds : max(0.f, stuck_ - kStepSeconds * 2);
    if (stuck_ > 0.3f && int(stuck_ * 60) % 60 == 20) in.buttons |= kJump;
    if (stuck_ > 0.5f) {
        const float side = int(stuck_ * 2) & 1 ? 0.9f : -0.9f;
        stick = float2(stick.x * 0.4f + stick.y * side, stick.y * 0.4f - stick.x * side);
    }
    if (stuck_ > 2.5f) return blocked();
    in.set_move(stick);
    if (sprint && stick.y > 0.5f) in.buttons |= kSprint;
    // Hunters slide now and then, where there is room for it and nothing to keep an eye on.
    if (sprint && me.team == Team::kHunters && !target_ && match.now() >= next_slide_ && steer_ == 0 && stick.y > 0.95f && length(me.motion.velocity) > 5.5f) {
        const bool room = straight_ahead(me) > 6.5f;
        if (room) in.buttons |= kSlide;
        next_slide_ = match.now() + Tick(ticks(room ? 15 + 30 * random() : 0.5f));
    }
    return false;
}

// --- Hunting ---

float Bot::near_whistle(const Heard& whistle, float3 at) const {
    const float3 off = at - whistle.at;
    return (0.3f + 0.55f * skill_) * exp(-dot(off, off) / (2 * whistle.blur * whistle.blur));
}

// Of a few places, the one furthest from where it has been in the last minute or so.
float3 Bot::somewhere_new(const Actor& me) {
    float3 best = me.motion.position;
    float best_away = -1;
    for (int i = 0; i < 5; ++i) {
        const float3 at = paths_->anywhere(uint32_t(random() * 1e6f));
        float away = 14;  // Any further makes no difference.
        for (const float3& was : trail_) {
            // Another floor is another room.
            const float3 off = at - was;
            away = min(away, length(float3(off.x, off.y * 3, off.z)));
        }
        if (away > best_away) best_away = away, best = at;
    }
    return best;
}

void Bot::hunt(const Match& match, const Actor& me, Input& in) {
    const Stage stage = match.round().stage;
    if (stage != Stage::kHunt && stage != Stage::kFrenzy) return;
    const Eye eye = hunter_eye(me);
    const float3 forward = look_towards(yaw_, 0);
    if (match.now() % 150 == 0) {
        if (trail_.size() >= 28) trail_.erase(trail_.begin());
        trail_.push_back(me.motion.position);
    }

    // Listen. A whistle makes whatever stands near it suspicious.
    const Event* nearest_whistle = nullptr;
    for (const Event& e : match.events())
        if (e.what == What::kWhistle && length(e.at - eye.at) < 18 && (!nearest_whistle || length(e.at - eye.at) < length(nearest_whistle->at - eye.at))) nearest_whistle = &e;
    if (nearest_whistle) {
        // Ears give a direction and a rough distance, not a spot on the floor.
        const float blur = 1.6f + length(nearest_whistle->at - eye.at) * 0.3f * (1.4f - skill_);
        const float3 heard = nearest_whistle->at + float3{random() - 0.5f, 0, random() - 0.5f} * (2 * blur);
        heard_[size_t(whistles_heard_++) % heard_.size()] = {heard, blur, match.now()};
        for (auto& [id, m] : seen_) m.suspicion += near_whistle(heard_[size_t(whistles_heard_ - 1) % heard_.size()], m.at);
        if (!sure_ && random() < 0.6f && length(heard - eye.at) > 5) go_to(match, me, heard);
    }
    for (const Event& e : match.events()) {
        if (e.what == What::kImpact && e.object && e.object == target_ && &match.players()[e.player].actor == &me) {
            if (e.hit == HitKind::kScenery) {
                seen_[target_].cleared = true;
                seen_[target_].suspicion = 0;
                target_ = 0;
            } else if (e.hit == HitKind::kProp) {
                sure_ = true;
            }
        }
    }

    // Look around. Only a few things each step, because looking costs time.
    const std::vector<Object>& objects = match.objects();
    const bool blind = me.blind > 0.4f;
    for (size_t k = 0; k < objects.size() && !blind; ++k) {
        const Object& o = objects[k];
        if ((k + match.now()) % 6 && o.id != target_) continue;
        const float3 at = middle_of(o), way = at - eye.at;
        const float distance = length(way);
        // Nobody sees what is overhead without looking up.
        if (distance > 26 || dot(normalize(way), forward) < 0.5f || asin(clamp(way.y / distance, -1, 1)) > eye.pitch + kSeesUp || !in_the_open(match, eye.at, at, o.id)) continue;
        auto [entry, is_new] = seen_.try_emplace(o.id, Memory{at, false, 0.2f + random() * 0.5f, 0});
        Memory& m = entry->second;
        const bool watched = match.now() - m.when < 20;
        if (!is_new && !watched && length(at - m.at) > 0.5f) {
            // It went somewhere else out of sight. Nobody could tell that this is the same thing, only that it is new here.
            m = {at, false, 0.2f + random() * 0.5f, 0};
            is_new = true;
        }
        m.when = match.now();
        if (is_new && match.now() - match.round().stage_began > Tick(ticks(12))) m.suspicion += 0.3f;
        // It comes into view after a whistle from about there, as when a Hunter walks into the room next door.
        if (is_new)
            for (const Heard& h : heard_)
                if (h.blur > 0 && match.now() - h.when < Tick(ticks(kRemembers))) m.suspicion += near_whistle(h, at);
        const float moved = length(at - m.at);
        if (moved > 0.04f) {
            // Barrels do not walk. But far off, or at the edge of what it sees, that is easy to miss.
            m.suspicion += moved * (2 + 5 * skill_) * saturate(1.2f - distance / 20) * saturate(dot(normalize(way), forward) * 2 - 0.9f);
            m.cleared = false;
        }
        if (o.sways && distance < 9) m.suspicion += 0.02f * skill_;
        // Nothing hangs in the air by itself. Up close that is plain to see.
        if (o.hangs && distance < 18) m.suspicion += (0.05f + 0.15f * skill_) * (1 - distance / 18);
        m.at = at;
    }

    // Choose something to check.
    const Object* target = target_ ? match.object(target_) : nullptr;
    if (target_ && !target) {
        // It popped or changed. Look where it was.
        if (sure_) go_to(match, me, last_known_);
        target_ = 0;
        sure_ = false;
    }
    if (!target_) {
        sure_ = false;
        float best = 0.9f;
        const bool idle = match.now() >= next_check_;  // Time for a shot at something that only might be a Prop.
        for (const auto& [id, m] : seen_) {
            const Object* o = match.object(id);
            if (!o || m.cleared || (m.suspicion < kSuspicious && !idle)) continue;
            const float distance = length(m.at - eye.at);
            const float score = m.suspicion * 2 + 3.f / (2 + distance) + 0.15f * float((id * 7 + uint32_t(random_)) % 8) / 8;
            if (score > best && distance < 24) best = score, target_ = id;
        }
        if (target_) {
            next_check_ = match.now() + Tick(ticks((6.f + random() * 12) * (1.5f - skill_)));
            target_since_ = facing_since_ = match.now();
            shots_at_target_ = 0;
            kneels_ = random() < 0.5f;
            target = match.object(target_);
        }
    }

    bool visible = false;
    if (target) {
        // Out of sight it is where it was last seen, as far as anyone knows.
        float3 at = middle_of(*target);
        visible = !blind && in_the_open(match, eye.at, at, target_);
        if (visible) last_known_ = at;
        else at = seen_[target_].at;
        const float distance = length(at - eye.at);
        const float reach = me.weapon().slot() == WeaponSlot::kMelee ? 1.3f : me.weapon().pellets > 1 ? 6.f : 13.f;
        if (match.now() % 20 == 0) wobble_ = float2{random() - 0.5f, random() - 0.5f} * (0.9f * (1.2f - skill_));
        const float3 size = form_table()[target->form].size;
        const float3 side = normalize(cross(at - eye.at, {0, 1, 0}));
        const float slack = min(1.f, 0.3f + max(size.x, size.y) * 0.5f);
        // They pull part of a kick back down, a moment after it came. Good shooters pull back most of it.
        if (visible) look_at(eye.at, at + side * (wobble_.x * slack) + float3(0, wobble_.y * slack, 0), 3 + 7 * skill_, me.kicked * (0.3f + 0.5f * skill_));
        const float off = acos(clamp(dot(eye.direction, normalize(at - eye.at)), -1, 1));
        const float wide = atan2(0.5f * max(size.x, size.y) + 0.12f, distance);
        const Tick thinking = Tick(ticks(0.35f + 0.6f * (1 - skill_)));
        if (visible && distance < reach && off < wide && match.now() - target_since_ > thinking) {
            // Short bursts from further away, or everything after the first few shots goes over it.
            const int most = distance < 4 ? 100 : distance < 8 ? 10 : 6;
            if (me.burst >= most) resting_ = true;
            if (me.burst == 0 && me.kicked.x < 1.5f) resting_ = false;
            const bool press = !resting_ && (fires_on(me) || match.now() % 8 < 2);
            if (press) in.buttons |= kFire;
            if (!me.held || !(me.held & kFire)) ++shots_at_target_;
        }
        if (distance > 7 && distance < reach && visible) in.buttons |= kAim;
        // Full auto for what is close, single shots for the rest.
        if (me.weapon().full_auto > 0 && visible && !(me.held & kFireMode) && (fires_on(me) ? distance > 8 : distance < 5)) in.buttons |= kFireMode;
        // Walking there from another room takes a while. Once it is in front of it, a few seconds have to do.
        const bool on_the_way = !visible && step_ < path_.size() && match.now() - target_since_ < Tick(ticks(kWalksFor));
        if (on_the_way) facing_since_ = match.now();
        if (match.now() - facing_since_ > Tick(ticks(sure_ ? 9.f : 4.5f))) {
            // Cannot get a clear shot. Leave it for later.
            seen_[target_].suspicion *= 0.3f;
            target_ = 0;
        }
        if (visible && distance < reach * 0.8f && !sure_) {
            path_.clear();
        } else if (match.now() - planned_ > 20 && (path_.empty() || length(goal_ - at) > 1.5f)) {
            go_to(match, me, at);
        }
    }
    if (!target && match.now() - planned_ > 20 && (path_.empty() || step_ >= path_.size())) go_to(match, me, somewhere_new(me));
    if (!path_.empty() && step_ < path_.size()) {
        if (!visible) {
            // On its way it looks up now and then, because a Prop can hang anywhere.
            const float3 there = path_[std::min(path_.size() - 1, step_ + 2)] + float3(0, 1.1f, 0);
            if (match.now() > glance_ + Tick(ticks(0.8f))) glance_ = match.now() + Tick(ticks(3 + 5 * random()));
            const bool up = match.now() >= glance_;
            look_at(eye.at, there + float3(0, up ? length(float2(there.x - eye.at.x, there.z - eye.at.z)) * 0.55f : 0, 0), 6);
        }
        if (follow(match, me, in, !visible)) path_.clear();
    }
    // Down on one knee it shoots better at what is further away. Not on the run, where the same key slides.
    const bool low = target && visible && kneels_ && length(last_known_ - eye.at) > 6 && !(in.buttons & kSprint) && length(me.motion.velocity) < 3;
    if (low != me.crouched && !(me.held & kSlide) && me.slide_for == 0) in.buttons |= kSlide;
    const Weapon& w = me.weapon();
    if (w.magazine && me.loaded[me.slot] < w.magazine / 3 && !(in.buttons & kFire)) in.buttons |= kReload;
    if (w.magazine && me.loaded[me.slot] == 0 && sure_ && visible && me.slot == 0 && me.reload_left > 0.8f) in.choice = 2;
    if (me.slot != 0 && !visible) in.choice = 1;
}

// --- Hiding ---

void Bot::hide(const Match& match, const Player& player, Input& in) {
    const Actor& me = player.actor;
    const Stage stage = match.round().stage;
    const Tick now = match.now();
    const float waited = float(now - plan_since_) * kStepSeconds;
    auto change_plan = [&](Plan plan, float patience) {
        plan_ = plan;
        plan_since_ = now;
        patience_ = patience;
    };
    auto press = [&](Button b) {
        if (!pressed_) in.buttons |= b;
        pressed_ = !pressed_;
    };

    // Hunters it can see.
    const float3 eye = me.motion.position + float3(0, 0.5f, 0);
    float nearest = 1e9f;
    float3 threat;
    for (const Player& p : match.players()) {
        if (!p.present || !p.actor.alive || p.actor.team != Team::kHunters) continue;
        const float3 at = p.actor.motion.position + float3(0, 1.4f, 0);
        const float distance = length(at - eye);
        if (distance < nearest && distance < 25 && (distance < 4 || in_the_open(match, eye, at, player.object))) nearest = distance, threat = at;
    }
    const bool hurt = me.health < health_;
    for (const Event& e : match.events())
        if (e.what == What::kWhistle && &match.players()[e.player] == &player && random() < 0.15f) whistled_ = now;
    health_ = me.health;

    auto pick_place = [&](bool away) {
        // The best of a few random spots: far from Hunters, and not in the middle of nowhere.
        float3 best = paths_->anywhere(uint32_t(random() * 1e6f));
        float best_score = -1e9f;
        for (int i = 0; i < 6; ++i) {
            const LooseSpot& spot = match.map().spots[size_t(random() * float(match.map().spots.size() - 1))];
            const float3 at = spot.at + float3{random() - 0.5f, 0, random() - 0.5f} * 1.6f;
            float score = random() * 6 - 0.25f * length(at - me.motion.position);
            if (away && nearest < 1e8f) score += min(12.f, length(at - threat)) + 4 * dot(normalize(at - me.motion.position), normalize(me.motion.position - threat));
            if (spot.at.y > 1 && spot.at.y < 2) score -= 20;  // Shelves need a jump that bots cannot make.
            if (score > best_score) best_score = score, best = at;
        }
        go_to(match, me, best);
    };

    if (stage == Stage::kHiding && !me.chosen && waited > patience_) {
        in.choice = uint8_t(1 + int(random() * 3.99f));
        return;
    }
    switch (plan_) {
        case Plan::kChoose:
            if (me.chosen || stage != Stage::kHiding) {
                pick_place(false);
                change_plan(Plan::kGo, 14);
            }
            break;
        case Plan::kGo:
        case Plan::kFlee: {
            if (me.locked) {
                press(kLock);
                break;
            }
            if (!path_.empty() && step_ < path_.size()) look_at(eye, path_[std::min(path_.size() - 1, step_ + 1)] + float3(0, 0.3f, 0), 10);
            const bool there = path_.empty() || follow(match, me, in, plan_ == Plan::kFlee || nearest < 1e8f || waited > 4);
            if (plan_ == Plan::kFlee) {
                if (nearest < 6 && me.flashes > 0 && me.pause <= 0) press(kFlash);
                else if (nearest > 1e8f && waited > 0.8f && me.pause <= 0 && me.changes > 0 && random() < 0.05f) press(kChange);
                else if (waited > 0.5f && me.decoys > 1 && me.pause <= 0 && random() < 0.02f) press(kDecoy);
            }
            if (there || waited > patience_) {
                if (nearest < 7 && plan_ == Plan::kFlee && waited < 12) {
                    pick_place(true);
                } else {
                    change_plan(Plan::kHold, 0.6f + random() * 2);
                    airy_ = random() < kInTheAir;
                    whistled_ = 0;
                }
            }
            break;
        }
        case Plan::kHold:
            if (hurt) {
                pick_place(true);
                change_plan(Plan::kFlee, 14);
                break;
            }
            if (!me.locked) {
                if (!me.motion.grounded && match.solids().water_above(me.motion.position) > 0) in.buttons |= kSlide;  // Down to the floor of the pool.
                if (airy_ && !me.hung && waited < 3) {
                    // Up, and freeze near the top.
                    if (me.motion.grounded) press(kJump);
                    else if (me.motion.velocity.y < 2) press(kLock), airy_ = !me.lock_waiting;
                } else if (!me.lock_waiting && me.motion.grounded) {
                    press(kLock);
                }
                break;
            }
            // Everyone just heard where it is. If nobody is looking, leave a decoy and move on.
            if (whistled_ && now - whistled_ > Tick(ticks(patience_))) {
                whistled_ = 0;
                if (nearest > 1e8f) {
                    if (me.decoys > 0 && random() < 0.6f) press(kDecoy);
                    pick_place(false);
                    change_plan(Plan::kGo, 14);
                }
            }
            break;
    }
}

}  // namespace ph
