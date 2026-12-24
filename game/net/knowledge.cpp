#include "net/knowledge.h"

#include <algorithm>

namespace ph {
namespace {

bool crosses(float3 from, float3 to, float3 half) {
    float begin = 0, end = 1;
    const float a[3] = {from.x, from.y, from.z}, d[3] = {to.x - from.x, to.y - from.y, to.z - from.z}, h[3] = {half.x, half.y, half.z};
    for (int i = 0; i < 3; ++i) {
        if (abs(d[i]) < 1e-6f) {
            if (abs(a[i]) > h[i]) return false;
            continue;
        }
        const float s = (-h[i] - a[i]) / d[i], t = (h[i] - a[i]) / d[i];
        begin = max(begin, min(s, t));
        end = min(end, max(s, t));
        if (begin > end) return false;
    }
    return true;
}

float3 corner(const Region& r, int i) { return {i & 1 ? r.hi.x : r.lo.x, i & 2 ? r.hi.y : r.lo.y, i & 4 ? r.hi.z : r.lo.z}; }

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
    // Only what can be seen: a shape, somewhere. An unlocked Prop sways, which can be seen too.
    return {o.id, o.form, to_grid(o.sways ? swaying(o.pose, match.now(), o.owner) : o.pose)};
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

bool might_see(const Map& map, const Region& eyes, const Region& thing) {
    // If every line between a corner of one region and a corner of the other crosses the same wall,
    // then so does every line between them.
    for (int index : map.blinds) {
        const StaticSolid& wall = map.solids[size_t(index)];
        const Quat back = inverse(wall.pose.turn);
        const float3 half = wall.shape.size * 0.5f - float3(0.06f, 0.06f, 0.06f);
        if (half.x <= 0 || half.y <= 0 || half.z <= 0) continue;
        const auto local = [&](float3 p) { return rotate(back, p - wall.pose.position) - float3(0, wall.shape.size.y * 0.5f, 0); };
        float3 from[8], to[8];
        for (int i = 0; i < 8; ++i) from[i] = local(corner(eyes, i)), to[i] = local(corner(thing, i));
        bool all = true;
        for (int i = 0; i < 64 && all; ++i) all = crosses(from[i / 8], to[i % 8], half);
        if (all) return false;
    }
    return true;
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
    // Everywhere the eye may get to before the next few messages arrive.
    const float3 eye = me.motion.position + float3(0, kHunterEye, 0), soon = eye + me.motion.velocity * 0.25f;
    const float3 margin(0.7f, 0.6f, 0.7f);
    const Region eyes{float3(min(eye.x, soon.x), min(eye.y, soon.y), min(eye.z, soon.z)) - margin, float3(max(eye.x, soon.x), max(eye.y, soon.y), max(eye.z, soon.z)) + margin};
    const auto visible = [&](const SeenObject& o) { return might_see(match.map(), eyes, region_of(o)); };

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
        if (visible(it->seen) || visible(now)) {
            it->seen = now;
        } else {
            it->real = 0;
            it->still_there = false;
        }
    }
    known_.erase(std::remove_if(known_.begin(), known_.end(), [&](const Known& k) { return !k.still_there && visible(k.seen); }), known_.end());

    std::vector<SeenObject> shown;
    for (const Known& k : known_) shown.push_back(k.seen);
    std::sort(shown.begin(), shown.end(), by_id);
    int room = most - objects_that_differ(shown, base.objects);
    // Nearest first.
    std::sort(unknown.begin(), unknown.end(), [&](const Object* a, const Object* b) { return length(a->pose.position - eye) < length(b->pose.position - eye); });
    for (const Object* o : unknown) {
        if (room <= 0) break;
        SeenObject s = describe(match, *o);
        if (!visible(s)) continue;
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
    const float3 ear = me.actor.motion.position + float3(0, hunter ? kHunterEye : 0.5f, 0);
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
            const bool quiet = e.what == What::kFootstep || e.what == What::kJump || e.what == What::kLand || e.what == What::kDryFire;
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
