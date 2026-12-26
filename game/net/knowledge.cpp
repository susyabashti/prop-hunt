#include "net/knowledge.h"

#include <algorithm>

namespace ph {
namespace {

// Points across a region, no further apart than `apart`.
void sample(const Region& r, float apart, std::vector<float3>& out) {
    out.clear();
    const float3 size = r.hi - r.lo;
    const auto count = [&](float length) { return max(1, int(std::ceil(length / apart))); };
    const int nx = count(size.x), ny = count(size.y), nz = count(size.z);
    for (int y = 0; y <= ny; ++y)
        for (int z = 0; z <= nz; ++z)
            for (int x = 0; x <= nx; ++x) {
                // Lines from the inside are no different from lines from the edge.
                if (x > 0 && x < nx && y > 0 && y < ny && z > 0 && z < nz) continue;
                out.push_back(r.lo + size * float3(float(x) / float(nx), float(y) / float(ny), float(z) / float(nz)));
            }
}

Region region_of(const SeenObject& o) {
    const Pose pose = from_grid(o.pose);
    const float3 size = form_table()[o.form].size;
    Region r{pose.position, pose.position};
    for (int i = 0; i < 8; ++i) {
        const float3 at = pose.position + rotate(pose.turn, {(i & 1 ? 0.5f : -0.5f) * size.x, i & 2 ? size.y : 0.f, (i & 4 ? 0.5f : -0.5f) * size.z});
        r.lo = {min(r.lo.x, at.x), min(r.lo.y, at.y), min(r.lo.z, at.z)};
        r.hi = {max(r.hi.x, at.x), max(r.hi.y, at.y), max(r.hi.z, at.z)};
    }
    const float3 margin(0.05f, 0.05f, 0.05f);
    return {r.lo - margin, r.hi + margin};
}

SeenObject describe(const Match& match, const Object& o) {
    // Only what can be seen: a shape, somewhere.
    return {o.id, o.form, to_grid(as_seen(o, match.now()))};
}

bool by_id(const SeenObject& a, const SeenObject& b) { return a.id < b.id; }

uint32_t scramble(uint32_t v) {
    v ^= v >> 16;
    v *= 0x7feb352du;
    v ^= v >> 15;
    v *= 0x846ca68bu;
    return v ^ v >> 16;
}

// People cannot hear exactly where a sound comes from, and neither may a cheat. The error grows with
// distance. It is always the same for the same place, so listening for longer does not average it out.
float3 heard_at(float3 at, float3 ear, uint32_t blur) {
    const float error = min(1.5f, 0.1f + 0.08f * length(at - ear));
    const auto cell = [](float v) { return uint32_t(int32_t(std::floor(v * 2))); };
    const uint32_t h = scramble(blur ^ scramble(cell(at.x) + 1000003u * cell(at.y) + 19349663u * cell(at.z)));
    const float angle = float(h & 0xFFFF) / 65536.f * 2 * kPi, away = sqrt(float(h >> 16) / 65536.f) * error;
    return at + float3(cos(angle) * away, 0, sin(angle) * away);
}

}  // namespace

Sight::Sight(const Map& map) {
    for (int index : find_blinds(map)) {
        const StaticSolid& s = map.solids[size_t(index)];
        // A little smaller than it is, so that nothing at its edge is lost.
        const float3 half = s.shape.size * 0.5f - float3(0.05f, 0.05f, 0.05f);
        if (half.x <= 0 || half.y <= 0 || half.z <= 0) continue;
        const float3 middle = s.pose.position + rotate(s.pose.turn, {0, s.shape.size.y * 0.5f, 0});
        Region around{middle, middle};
        for (int i = 0; i < 8; ++i) {
            const float3 at = middle + rotate(s.pose.turn, {i & 1 ? half.x : -half.x, i & 2 ? half.y : -half.y, i & 4 ? half.z : -half.z});
            around = {min(around.lo, at), max(around.hi, at)};
        }
        walls_.push_back({middle, half, inverse(s.pose.turn), abs(s.pose.turn.w) > 0.99999f, around});
    }
}

bool Sight::blocks(const Wall& w, float3 from, float3 to) {
    float3 a = from - w.middle, d = to - from;
    if (!w.straight) a = rotate(w.back, a), d = rotate(w.back, d);
    float begin = 0, end = 1;
    const float p[3] = {a.x, a.y, a.z}, v[3] = {d.x, d.y, d.z}, h[3] = {w.half.x, w.half.y, w.half.z};
    for (int i = 0; i < 3; ++i) {
        if (abs(v[i]) < 1e-6f) {
            if (abs(p[i]) > h[i]) return false;
            continue;
        }
        const float s = (-h[i] - p[i]) / v[i], t = (h[i] - p[i]) / v[i];
        begin = max(begin, min(s, t));
        end = min(end, max(s, t));
        if (begin > end) return false;
    }
    return true;
}

bool Sight::may_see(const Region& eyes, const Region& thing) const {
    // Only walls near the lines between the two can be in the way.
    thread_local std::vector<const Wall*> between;
    between.clear();
    const Region all{min(eyes.lo, thing.lo), max(eyes.hi, thing.hi)};
    for (const Wall& w : walls_)
        if (w.around.lo.x <= all.hi.x && w.around.hi.x >= all.lo.x && w.around.lo.y <= all.hi.y && w.around.hi.y >= all.lo.y && w.around.lo.z <= all.hi.z && w.around.hi.z >= all.lo.z)
            between.push_back(&w);
    if (between.empty()) return true;

    // Most of the time one wall hides it all. What a wall hides from a point has no hollows, and neither does the
    // set of points that it hides something from. So a wall that is in the way of all lines between the corners
    // is in the way of every other line as well.
    const auto corner = [](const Region& r, int i) { return float3(i & 1 ? r.hi.x : r.lo.x, i & 2 ? r.hi.y : r.lo.y, i & 4 ? r.hi.z : r.lo.z); };
    const float3 from_middle = (eyes.lo + eyes.hi) * 0.5f, to_middle = (thing.lo + thing.hi) * 0.5f;
    for (const Wall* w : between) {
        bool whole = blocks(*w, from_middle, to_middle);
        for (int i = 0; i < 64 && whole; ++i) whole = blocks(*w, corner(eyes, i & 7), corner(thing, i >> 3));
        if (whole) return false;
    }

    // Several walls together may still hide it.
    thread_local std::vector<float3> from, to;
    sample(eyes, 0.6f, from);
    sample(thing, 0.6f, to);
    const auto hides_all_from = [&](const Wall& w, float3 a) {
        for (int i = 0; i < 8; ++i)
            if (!blocks(w, a, corner(thing, i))) return false;
        return true;
    };
    const Wall* last = between.front();
    for (float3 a : from) {
        if (hides_all_from(*last, a)) continue;
        for (float3 b : to) {
            if (blocks(*last, a, b)) continue;
            const auto w = std::find_if(between.begin(), between.end(), [&](const Wall* wall) { return blocks(*wall, a, b); });
            if (w == between.end()) return true;
            last = *w;
        }
    }
    return false;
}

uint32_t Knowledge::random_bits() {
    random_ ^= random_ << 13;
    random_ ^= random_ >> 17;
    random_ ^= random_ << 5;
    return random_;
}

uint16_t Knowledge::new_alias() {
    for (;;) {
        const uint16_t id = uint16_t(random_bits() >> 8 & 1023);
        if (id && std::none_of(known_.begin(), known_.end(), [&](const Known& k) { return k.seen.id == id; })) return id;
    }
}

void Knowledge::look(const Match& match, int viewer, const View& base, int most, View& out) {
    const Player& me = match.players()[size_t(viewer)];
    const RoundState& r = match.round();
    out.tick = match.now();
    out.me = me.actor;
    out.my_object = me.object;
    out.objects.clear();
    out.hunters.clear();
    out.mates.clear();
    if (round_ != r.round) {
        round_ = r.round;
        known_.clear();
        unseen_.clear();
        blur_ = random_bits();
    }

    RoundFacts& f = out.round;
    f = {};
    f.stage = uint8_t(r.stage);
    f.stage_began = r.stage_began;
    f.stage_ends = r.stage_ends;
    f.round_ends = r.round_ends;
    f.round = uint8_t(r.round);
    f.wins[0] = uint8_t(r.wins[0]);
    f.wins[1] = uint8_t(r.wins[1]);
    f.hunting_side = r.hunting_side;
    f.props_left = uint8_t(match.living_props());
    f.props_total = uint8_t(match.count_props());
    if (me.actor.team == Team::kProps) {
        f.whistle_at = r.whistle_at;
        f.whistle_from = r.whistle_from;
        if (me.popped_at) {
            f.popped_at = me.popped_at;
            f.popped_by = me.popped_by;
            f.popped_form = me.popped_form;
            f.decoys_shot = uint8_t(min(me.decoys_shot, 255));
            f.shots_missed = uint8_t(min(me.shots_missed, 255));
        }
    }
    const bool over = r.stage == Stage::kRoundOver || r.stage == Stage::kMatchOver;
    if (over) {
        f.winner = uint8_t(r.winner);
        f.match_winner = r.match_winner;
        f.last_prop = r.last_prop;
        f.found_by = r.found_by;
        f.last_form = r.last_form;
        f.ticks_to_spare = r.ticks_to_spare;
    }

    const std::array<Player, kMaxPlayers>& players = match.players();
    for (int i = 0; i < kMaxPlayers; ++i) {
        const Player& p = players[size_t(i)];
        if (i == viewer || !p.present || !p.actor.alive) continue;
        const Actor& a = p.actor;
        if (a.team == Team::kHunters) {
            SeenHunter h;
            h.player = uint8_t(i);
            h.x = int32_t(std::lround(a.motion.position.x * kGridPerMetre));
            h.y = int32_t(std::lround(a.motion.position.y * kGridPerMetre));
            h.z = int32_t(std::lround(a.motion.position.z * kGridPerMetre));
            Input way;
            way.set_look(a.yaw, a.pitch);
            h.yaw = way.yaw;
            h.pitch = way.pitch;
            h.weapon = a.loadout.weapon[a.slot];
            h.aiming = a.aim > 0.5f;
            h.grounded = a.motion.grounded;
            h.reloading = a.reload_left > 0;
            h.dazzled = a.blind > 0;
            h.sliding = a.slide_for > 0;
            out.hunters.push_back(h);
        } else if (a.team == Team::kProps && me.actor.team == Team::kProps) {
            out.mates.push_back({uint8_t(i), p.object, a.health});
        }
    }

    if (me.actor.team == Team::kHunters) {
        look_as_hunter(match, viewer, base, most, out);
    } else if (me.actor.team == Team::kProps) {
        // Props see everything. New things are held back only to keep messages small.
        std::vector<SeenObject> all;
        for (const Object& o : match.objects()) all.push_back(describe(match, o));
        std::sort(all.begin(), all.end(), by_id);
        int room = most;
        for (const SeenObject& o : all) {
            const SeenObject* had = base.object(o.id);
            const Object* real = match.object(o.id);
            if (had && *had == o) out.objects.push_back(o);
            else if (real->kind != Object::Kind::kLoose || room > 0) out.objects.push_back(o), --room;
        }
    }
}

void Knowledge::look_as_hunter(const Match& match, int viewer, const View& base, int most, View& out) {
    const RoundState& r = match.round();
    const Actor& me = match.players()[size_t(viewer)].actor;
    if (r.stage == Stage::kWaiting || r.stage == Stage::kHiding) {
        known_.clear();
        return;
    }
    // Everywhere the eye may get to before the next few messages arrive, in steps of a quarter metre.
    const float3 eye = hunter_eye(me).at, soon = eye + me.motion.velocity * 0.25f;
    // A slide takes the eye down and up again faster than messages travel.
    const float lowest = me.low > 0 ? me.motion.position.y + Slide().eye : eye.y, highest = me.motion.position.y + kHunterEye;
    const float3 margin(0.6f, 0.4f, 0.6f);
    const auto down = [](float v) { return std::floor(v * 4) / 4; };
    const auto up = [](float v) { return std::ceil(v * 4) / 4; };
    const float3 lo = float3(min(eye.x, soon.x), min(lowest, soon.y), min(eye.z, soon.z)) - margin, hi = float3(max(eye.x, soon.x), max(highest, soon.y), max(eye.z, soon.z)) + margin;
    const Region eyes{{down(lo.x), down(lo.y), down(lo.z)}, {up(hi.x), up(hi.y), up(hi.z)}};
    if (length(eyes.lo - eyes_.lo) + length(eyes.hi - eyes_.hi) > 0.001f) {
        eyes_ = eyes;
        ++stand_;
    }
    // After a step to the side most things are still out of sight. Looking again at each of them a little later,
    // and not at all of them at once, keeps this quick. The margin above is worth more steps than that.
    unseen_.erase(std::remove_if(unseen_.begin(), unseen_.end(), [&](const Unseen& u) { return u.stand != stand_ && match.now() - u.when >= 3 + u.real % 5u; }), unseen_.end());
    const auto visible = [&](const SeenObject& o, uint16_t real) {
        for (const Unseen& u : unseen_)
            if (u.real == real && u.pose == o.pose) return false;
        if (sight_->may_see(eyes, region_of(o))) return true;
        unseen_.push_back({real, o.pose, match.now(), stand_});
        return false;
    };

    // What is known already, compared with how things really are.
    for (Known& k : known_) k.still_there = false;
    std::vector<const Object*> unknown;
    for (const Object& o : match.objects()) {
        const auto it = std::find_if(known_.begin(), known_.end(), [&](const Known& k) { return k.real == o.id; });
        if (it == known_.end()) {
            unknown.push_back(&o);
            continue;
        }
        SeenObject now = describe(match, o);
        now.id = it->seen.id;
        it->still_there = true;
        if (now == it->seen) continue;
        if (visible(it->seen, 0) || visible(now, o.id)) {
            it->seen = now;
        } else {
            it->real = 0;
            it->still_there = false;
        }
    }
    known_.erase(std::remove_if(known_.begin(), known_.end(), [&](const Known& k) { return !k.still_there && visible(k.seen, 0); }), known_.end());

    std::vector<SeenObject> shown;
    for (const Known& k : known_) shown.push_back(k.seen);
    std::sort(shown.begin(), shown.end(), by_id);
    int room = most - objects_that_differ(shown, base.objects);
    // Nearest first.
    std::sort(unknown.begin(), unknown.end(), [&](const Object* a, const Object* b) { return length(a->pose.position - eye) < length(b->pose.position - eye); });
    for (const Object* o : unknown) {
        if (room <= 0) break;
        SeenObject s = describe(match, *o);
        if (!visible(s, o->id)) continue;
        s.id = new_alias();
        known_.push_back({s, o->id, true});
        shown.push_back(s);
        --room;
    }
    std::sort(shown.begin(), shown.end(), by_id);
    out.objects = std::move(shown);
}

void Knowledge::listen(const Match& match, int viewer, std::vector<Event>& out) {
    const Player& me = match.players()[size_t(viewer)];
    const Stage stage = match.round().stage;
    const bool hunter = me.actor.team == Team::kHunters;
    const float3 ear = hunter ? hunter_eye(me.actor).at : me.actor.motion.position + float3(0, 0.5f, 0);
    // A popped Prop goes on watching its team, wherever they are.
    const auto near = [&](const Event& e, float reach) { return !me.actor.alive || length(e.at - ear) < reach; };

    for (Event e : match.events()) {
        const bool mine = e.player == viewer;
        const bool from_prop = e.player < kMaxPlayers && match.players()[e.player].actor.team == Team::kProps;
        if (e.what == What::kStageBegan) {
            out.push_back(e);
            continue;
        }
        if (me.actor.team == Team::kNone) continue;
        // Hunters wait outside while the Props hide. Nothing gets through.
        if (hunter && stage == Stage::kHiding && from_prop) continue;

        // Only the server knows these.
        switch (e.what) {
            case What::kImpact:
                if (!mine) {
                    e.amount = 0;
                    if (e.hit == HitKind::kDecoy) e.hit = HitKind::kScenery;
                }
                if (hunter) e.object = 0;
                out.push_back(e);
                continue;
            case What::kPropHurt:
                if (hunter) {
                    // Everyone reads who was hit in the feed, but not where or as what.
                    Event told;
                    told.what = e.what;
                    told.player = e.player;
                    told.other = e.other;
                    out.push_back(told);
                } else {
                    out.push_back(e);
                }
                continue;
            case What::kPropPopped:
                e.object = 0;
                out.push_back(e);
                continue;
            case What::kDecoyPopped:
                e.object = 0;
                if (hunter) e.player = kNobody;
                out.push_back(e);
                continue;
            case What::kBlinded:
                if (hunter) e.other = kNobody;
                out.push_back(e);
                continue;
            case What::kWhistle:
                if (!hunter) {
                    out.push_back(e);
                    continue;
                }
                break;
            default:
                // The player's own machine has already shown everything it did itself.
                if (mine) continue;
        }

        if (!from_prop) {
            const bool quiet = e.what == What::kFootstep || e.what == What::kSlide || e.what == What::kJump || e.what == What::kLand || e.what == What::kDryFire;
            if (!quiet || near(e, 30)) out.push_back(e);
            continue;
        }
        float reach = 12;
        if (e.what == What::kNoRoom) continue;
        if (e.what == What::kWhistle || e.what == What::kFlashUsed) reach = 1000;
        if (e.what == What::kLocked || e.what == What::kUnlocked) reach = 7;
        if (!near(e, reach)) continue;
        if (hunter) {
            // A sound, somewhere. Forms would tell which object to look for, so only its weight is told.
            Event sound;
            sound.what = e.what;
            sound.at = e.what == What::kFlashUsed ? e.at : heard_at(e.at, ear, blur_);
            sound.amount = e.amount;
            if (e.what == What::kWhistle) sound.detail = e.detail, sound.seed = e.seed;
            else if (e.what == What::kFootstep || e.what == What::kJump || e.what == What::kLand) sound.detail = e.detail;
            e = sound;
        }
        out.push_back(e);
    }
}

}  // namespace ph
