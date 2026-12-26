#include "net/replay.h"

#include <algorithm>

#include "net/protocol.h"

namespace ph {
namespace {

constexpr int kMostViews = 1000;
constexpr Tick kKept = Tick((kReplayBefore + 1) * kStepsPerSecond);  // A little longer than shown, because a Hunter sees everything late.

SeenHunter from_outside(int player, const Actor& a) {
    SeenHunter h;
    h.player = uint8_t(player);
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
    return h;
}

bool hunts(const Actor& a) { return a.alive && a.team == Team::kHunters; }

void write_part(BitWriter& out, const std::vector<View>& views, const View& base, const std::vector<std::pair<Tick, Event>>& events, Tick from) {
    out.number(uint32_t(views.size()));
    const View* before = &base;
    Tick tick = from;
    for (const View& v : views) {
        out.number(v.tick - tick);
        write_view(out, v, *before);
        before = &v, tick = v.tick;
    }
    out.number(uint32_t(events.size()));
    tick = from;
    for (const auto& [when, e] : events) {
        out.number(when - tick);
        write_event(out, e);
        tick = when;
    }
}

bool read_part(BitReader& in, Replay& r, Tick from) {
    const uint32_t views = in.number();
    if (views > kMostViews) return false;
    Tick tick = from;
    for (uint32_t i = 0; i < views; ++i) {
        static const View kNothing;
        View v;
        v.tick = tick += in.number();
        if (!read_view(in, v, r.views.empty() ? kNothing : r.views.back()) || !hunts(v.me)) return false;
        r.views.push_back(std::move(v));
    }
    const uint32_t events = in.number();
    if (events > 4000) return false;
    tick = from;
    for (uint32_t i = 0; i < events; ++i) {
        Event e;
        tick += in.number();
        if (!read_event(in, e)) return false;
        r.events.push_back({tick, e});
    }
    return in.ok();
}

}  // namespace

bool noticed(Event& e, bool from_prop, const Replay& r, const Actor& hunter) {
    const bool own = e.player == r.hunter, of_caught = e.player == r.prop;
    const float away = length(e.at - hunter_eye(hunter).at);
    e.object = 0;
    switch (e.what) {
        case What::kStageBegan:
        case What::kBlow:
        case What::kNoRoom: return false;
        case What::kImpact:
            if (own) return true;
            e.amount = 0;
            if (e.hit == HitKind::kDecoy) e.hit = HitKind::kScenery;
            return true;
        case What::kPropHurt: return of_caught;
        case What::kPropPopped: return true;
        case What::kDecoyPopped: e.player = kNobody; return true;
        case What::kBlinded: e.other = kNobody; return true;
        default: break;
    }
    if (!from_prop) {
        const bool quiet = e.what == What::kFootstep || e.what == What::kJump || e.what == What::kLand || e.what == What::kDryFire;
        return own || !quiet || away < 30;
    }
    const float reach = e.what == What::kWhistle || e.what == What::kFlashUsed ? 1000.f : e.what == What::kLocked || e.what == What::kUnlocked ? 7.f : 12.f;
    if (away > reach) return false;
    // The others are still hiding.
    if (!of_caught) e.player = kNobody;
    if (e.what == What::kFormChange || e.what == What::kDecoyDropped) e.detail = 0;
    return true;
}

const Recorder::Moment* Recorder::moment(Tick tick) const {
    if (moments_.empty() || tick < moments_.front().tick) return nullptr;
    const size_t i = (tick - moments_.front().tick) / kReplayEvery;
    return i < moments_.size() ? &moments_[i] : nullptr;
}

void Recorder::watch(const Match& match, const std::array<Input, kMaxPlayers>& inputs) {
    fresh_.clear();
    const Stage stage = match.round().stage;
    if (stage == Stage::kWaiting || stage == Stage::kHiding) {
        moments_.clear(), happened_.clear(), unfinished_.clear();
        last_ = nullptr;
        return;
    }
    remember(match);
    for (const Event& e : match.events())
        if (e.what == What::kPropPopped && e.player < kMaxPlayers && e.other < kMaxPlayers) begin(match, e, inputs[e.other]);
    std::erase_if(unfinished_, [&](const std::shared_ptr<Take>& t) {
        if (match.now() < t->replay.to) return false;
        write(*t, t->replay.popped + 1, t->replay.to);
        return true;
    });
}

void Recorder::remember(const Match& match) {
    const Tick now = match.now();
    for (const Event& e : match.events())
        happened_.push_back({now, e, e.player < kMaxPlayers && match.players()[e.player].actor.team == Team::kProps});
    while (!happened_.empty() && happened_.front().tick + kKept < now) happened_.pop_front();
    if (now % kReplayEvery) return;
    Moment m;
    // The oldest one gives its place, and its memory, to the new one.
    if (!moments_.empty() && moments_.front().tick + kKept < now) m = std::move(moments_.front()), moments_.pop_front();
    m.tick = now;
    for (size_t i = 0; i < m.hunters.size(); ++i) {
        const Player& p = match.players()[i];
        m.hunters[i] = p.present && hunts(p.actor) ? p.actor : Actor();
    }
    m.objects.clear();
    for (const Object& o : match.objects()) m.objects.push_back({o.id, o.form, to_grid(as_seen(o, now))});
    std::sort(m.objects.begin(), m.objects.end(), [](const SeenObject& a, const SeenObject& b) { return a.id < b.id; });
    moments_.push_back(std::move(m));
}

void Recorder::begin(const Match& match, const Event& popped, const Input& input) {
    const Actor& hunter = match.players()[popped.other].actor;
    if (moments_.empty() || !hunts(hunter)) return;
    const Tick now = match.now();
    const auto take = std::make_shared<Take>();
    take->number = number_++;
    take->round = match.round().round;
    take->object = popped.object;
    if (input.seen) take->behind = clamp(float(double(now) - double(input.seen) / 256.0), 0, match.rules().furthest_rewind * kStepsPerSecond);
    Replay& r = take->replay;
    r.hunter = popped.other;
    r.prop = popped.player;
    r.form = popped.detail;
    r.weapon = hunter.loadout.weapon[hunter.slot];
    r.frenzy = match.round().stage == Stage::kFrenzy;
    r.popped = now;
    r.to = now + Tick(ticks(kReplayAfter));
    const Tick before = Tick(ticks(kReplayBefore));
    r.from = std::max(moments_.front().tick, now > before ? now - before : 0);
    if (!write(*take, r.from, now)) return;
    unfinished_.push_back(take);
    fresh_.push_back(take);
    last_ = take;
}

// What the Hunter had on screen. Everything but themselves reached them a little late, and so it does here. Otherwise
// shots at something that runs would seem to go behind it.
bool Recorder::picture(const Take& take, Tick tick, View& out) const {
    const Moment* const now = moment(tick);
    if (!now || !hunts(now->hunters[take.replay.hunter])) return false;
    const Moment* then = moment(tick - Tick(take.behind + 0.5f));
    if (!then) then = &moments_.front();
    out = {};
    out.tick = tick;
    out.me = now->hunters[take.replay.hunter];
    for (size_t i = 0; i < then->hunters.size(); ++i)
        if (i != take.replay.hunter && hunts(then->hunters[i])) out.hunters.push_back(from_outside(int(i), then->hunters[i]));
    // What was shot is gone in the moment of the shot.
    size_t still = 0;
    for (const SeenObject& o : then->objects) {
        while (still < now->objects.size() && now->objects[still].id < o.id) ++still;
        const bool gone = still == now->objects.size() || now->objects[still].id != o.id;
        if (!gone && !(o.id == take.object && tick >= take.replay.popped)) out.objects.push_back(o);
    }
    return true;
}

bool Recorder::write(Take& take, Tick from, Tick to) {
    Replay& r = take.replay;
    std::vector<View> views;
    for (Tick t = from + (from % kReplayEvery ? 1 : 0); t <= to; t += kReplayEvery) {
        View v;
        if (!picture(take, t, v)) break;  // The Hunter has left.
        views.push_back(std::move(v));
    }
    std::vector<std::pair<Tick, Event>> events;
    for (const Happened& h : happened_) {
        if (h.tick < from || h.tick > to) continue;
        const Moment* const m = moment(h.tick);
        Event e = h.event;
        if (m && hunts(m->hunters[r.hunter]) && noticed(e, h.from_prop, r, m->hunters[r.hunter])) events.push_back({h.tick, e});
    }
    const int part = take.ready;
    BitWriter out;
    if (part == 0) {
        out.bits(r.hunter, 4), out.bits(r.prop, 4);
        out.bits(uint16_t(r.form), 16);
        out.bits(r.weapon, 5);
        out.flag(r.frenzy);
        out.u32(r.from), out.number(r.popped - r.from), out.number(r.to - r.popped);
    }
    write_part(out, views, take.latest, events, from);
    take.parts[size_t(part)] = out.bytes();
    ++take.ready;
    if (views.empty()) return false;
    take.latest = std::move(views.back());
    return true;
}

// --- The other end ---

void ReplayPieces::add(const Piece& p) {
    const bool begins = int(p.number) != number_;
    if (begins) {
        if (p.part != 0) return;
        forget();
        number_ = p.number;
        replay_ = std::make_shared<Replay>();
    }
    if (!replay_ || p.part != part_) return;
    so_far_.insert(so_far_.end(), p.bytes.begin(), p.bytes.end());
    if (so_far_.size() > kLargestReplayPart) return replay_.reset();
    if (!p.ends) return;

    Replay& r = *replay_;
    BitReader in(so_far_);
    bool ok = true;
    if (part_ == 0) {
        r.hunter = uint8_t(in.bits(4)), r.prop = uint8_t(in.bits(4));
        r.form = int16_t(in.bits(16));
        r.weapon = uint8_t(in.bits(5));
        r.frenzy = in.flag();
        r.from = in.u32();
        r.popped = r.from + in.number();
        r.to = r.popped + in.number();
        ok = r.hunter < kMaxPlayers && r.prop < kMaxPlayers && r.form >= 0 && size_t(r.form) < form_table().size() && r.weapon < weapon_table().size() && r.to - r.from < kMostViews;
    }
    ok = ok && read_part(in, r, part_ == 0 ? r.from : r.popped + 1) && !r.views.empty();
    so_far_.clear();
    if (!ok) {
        // Without its end it is still worth showing, up to there.
        if (part_ > 0) r.whole = true;
        return replay_.reset();
    }
    shown_ = replay_;
    if (++part_ == kReplayParts) r.whole = true, replay_.reset();
}

}  // namespace ph
