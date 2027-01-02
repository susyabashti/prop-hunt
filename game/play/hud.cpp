#include "play/hud.h"

#include <algorithm>

namespace ph {
namespace {

// From straight ahead. Turning right is positive.
float bearing(const Actor& me, float3 way) { return -wrap_angle(std::atan2(-way.x, -way.z) - me.yaw); }

std::string name_of(const Client& client, int player) {
    return player >= 0 && player < kMaxPlayers && client.roster()[size_t(player)].present ? client.roster()[size_t(player)].name : std::string();
}

template <class T>
void grow_old(std::vector<T>& list, float seconds, float longest) {
    for (T& t : list) t.age += seconds;
    std::erase_if(list, [&](const T& t) { return t.age > longest; });
}

void add_mark(std::vector<HudHitMark>& marks, const Event& e) {
    if (e.hit == HitKind::kScenery) return;
    marks.push_back({e.hit, e.amount, 0});
    if (marks.size() > 12) marks.erase(marks.begin());
}

void look_through(const Actor& me, const std::array<HudWeapon, kWeaponSlots>& skins, const std::vector<HudHitMark>& marks, HudHunter& h) {
    for (int i = 0; i < kWeaponSlots; ++i) {
        const uint8_t weapon = me.loadout.weapon[i];
        const Weapon& w = weapon_table()[weapon];
        // A skin chosen for a weapon that comes with the next round does not go on this one.
        const HudWeapon& skin = skins[size_t(i)];
        const bool mine = skin.weapon < 0 || skin.weapon == weapon;
        h.slots[size_t(i)] = {weapon, w.magazine ? me.loaded[i] : 0, w.magazine, mine ? skin.finish : "", mine ? skin.wear : 0};
    }
    h.held = me.slot;
    h.reloading = me.reload_left > 0;
    h.reload_done = reload_done(me);
    h.aim = me.aim;
    h.spread_degrees = spread_now(me);
    h.selector = me.weapon().full_auto > 0;
    h.full_auto = h.selector && fires_on(me);
    h.inspecting = me.inspect_for > 0;
    // Fully white at first, then clearing.
    h.blinded = me.blind > 0 ? saturate(me.blind / max(0.6f * me.blind_from, 0.01f)) : 0;
    h.hit_marks = marks;
}

}  // namespace

void HudKeeper::watch(const HudInput& in, HudReplay& out) {
    if (!in.playback) return void(watched_ = nullptr);
    const Playback& p = *in.playback;
    const Replay& r = p.replay();
    if (watched_ != &r) watched_ = &r, their_marks_.clear();
    grow_old(their_marks_, float(in.seconds) * p.pace(), 1);
    for (const Event& e : p.events())
        if (e.what == What::kImpact && e.player == r.hunter) add_mark(their_marks_, e);
    out.on = true;
    out.last_catch = p.last_catch();
    out.hunter = name_of(in.client, r.hunter);
    out.prop = name_of(in.client, r.prop);
    out.hunter_colour = in.client.roster()[r.hunter].colour;
    out.form = r.form;
    std::array<HudWeapon, kWeaponSlots> skins;
    for (size_t i = 0; i < skins.size(); ++i) {
        const uint8_t weapon = p.me().loadout.weapon[i];
        const SkinChoice& skin = in.client.kit(r.hunter).outfit.weapons[weapon % kMostWeapons];
        skins[i] = {.weapon = weapon, .finish = skin.id, .wear = skin.wear};
    }
    look_through(p.me(), skins, their_marks_, out.eyes);
    out.age = p.age(), out.left = p.left();
    out.shown = p.shown(), out.caught_at = p.caught_at();
    out.caught = p.caught();
}

void HudKeeper::hear(const HudInput& in, const Event& e) {
    const Client& c = in.client;
    const int me = c.player();
    const bool mine = e.player == me;
    const auto feed = [&](HudFeedRow row) {
        feed_.insert(feed_.begin(), row);
        if (feed_.size() > 8) feed_.pop_back();
    };
    const auto sound = [&](HudSound::What what, float reach) {
        const float3 way = e.at - in.me.motion.position;
        const float distance = length(way);
        if (mine || distance > reach || (in.me.alive && distance < 0.5f)) return;
        sounds_.push_back({what, bearing(in.me, way), 1 - distance / reach, 0});
        if (sounds_.size() > 24) sounds_.erase(sounds_.begin());
    };
    switch (e.what) {
        case What::kImpact:
            if (mine) add_mark(marks_, e);
            break;
        case What::kPropHurt: {
            // A burst makes one row, not ten.
            const std::string hunter = name_of(c, e.other), prop = name_of(c, e.player);
            if (!feed_.empty() && feed_.front().what == HudFeedRow::What::kHitProp && feed_.front().hunter == hunter && feed_.front().prop == prop) feed_.front().age = 0;
            else feed({HudFeedRow::What::kHitProp, hunter, prop, -1, mine || e.other == me, 0});
            if (mine) {
                hurt_age_ = 0;
                hurt_amount_ = e.amount;
                hurt_from_ = e.direction;
            }
            break;
        }
        case What::kPropPopped:
            if (e.other == me && !mine && fired_ >= 0) ++caught_[size_t(fired_)];
            feed({HudFeedRow::What::kPoppedProp, name_of(c, e.other), name_of(c, e.player), e.detail, mine || e.other == me, 0});
            break;
        case What::kDecoyPopped: feed({HudFeedRow::What::kPoppedDecoy, name_of(c, e.other), {}, e.detail, mine || e.other == me, 0}); break;
        case What::kBlinded:
            if (e.other == me) dazzled_.push_back({e.player, c.rules().blind_seconds * float(e.amount) / 100});
            break;
        case What::kWhistle:
            if (mine) whistle_age_ = 0;
            sound(HudSound::What::kWhistle, 60);
            break;
        case What::kFootstep: sound(HudSound::What::kSteps, 14); break;
        case What::kSwing:
            if (mine) fired_ = e.detail;
            break;
        case What::kShot:
            if (mine) fired_ = e.detail;
            sound(HudSound::What::kShot, 50);
            break;
        default: break;
    }
}

void HudKeeper::fill(const HudInput& in, HudState& hud) {
    const Client& c = in.client;
    const Actor& me = in.me;
    const RoundFacts& r = c.round();
    const Rules& rules = c.rules();
    const Roster& roster = c.roster();
    const float dt = float(in.seconds);
    if (r.round != round_) {
        *this = {};
        round_ = r.round;
    }
    grow_old(feed_, dt, 7);
    grow_old(marks_, dt, 1);
    grow_old(sounds_, dt, 1.5f);
    for (auto& d : dazzled_) d.second -= dt;
    std::erase_if(dazzled_, [](const auto& d) { return d.second <= 0; });
    hurt_age_ += dt;
    whistle_age_ += dt;
    for (const Event& e : in.events) hear(in, e);

    const double now = c.server_now();
    const auto until = [&](uint32_t tick) { return tick ? float(std::max(0.0, (double(tick) - now) / kStepsPerSecond)) : 0.f; };
    const auto since = [&](uint32_t tick) { return float(std::max(0.0, (now - double(tick)) / kStepsPerSecond)); };
    const int number = c.player(), side = roster[size_t(number)].side;

    hud = {};
    hud.stage = c.stage();
    hud.in_match = hud.stage != Stage::kWaiting;
    const bool playing = hud.stage == Stage::kHiding || hud.stage == Stage::kHunt || hud.stage == Stage::kFrenzy;
    const bool hunting = hud.stage == Stage::kHunt || hud.stage == Stage::kFrenzy;
    hud.seconds_left = !hud.in_match && !r.stage_ends ? -1 : until(hunting && r.round_ends ? r.round_ends : r.stage_ends);
    // The next stage may already have begun here, a moment before the server's word for it arrives.
    hud.stage_age = Stage(r.stage) == hud.stage ? since(r.stage_began) : since(r.stage_ends);
    if (hud.stage == Stage::kHunt && Stage(r.stage) == Stage::kHiding) hud.seconds_left = max(0.f, rules.hunt_seconds - hud.stage_age);
    hud.map_name = c.map().name;
    hud.round = r.round;
    hud.wins_needed = rules.wins_needed;
    hud.my_wins = r.wins[side];
    hud.their_wins = r.wins[side ^ 1];
    // The first side hunts first, so in the lobby everyone's part is known already.
    const auto part = [&](int s) { return s == r.hunting_side ? Team::kHunters : Team::kProps; };
    hud.team = hud.in_match ? me.team : part(side);
    hud.props_hiding = r.props_left;
    hud.props_total = r.props_total;
    hud.alive = me.alive;
    hud.watching = !me.alive ? name_of(c, in.watching) : std::string();
    hud.ping_ms = c.ping_ms();
    hud.reconnecting = c.silent_for() > 1.5f;
    hud.feed = feed_;
    hud.caught = caught_;
    hud.sounds = sounds_;

    if (me.team == Team::kHunters && me.alive) {
        look_through(me, in.skins, marks_, hud.hunter);
        hud.hunter.breath = {me.breath, me.winded};
        hud.hunter.waiting_to_start = hud.stage == Stage::kHiding;
    }
    if (me.team == Team::kProps && me.form >= 0) {
        HudProp& p = hud.prop;
        p.form = me.form;
        p.health = max(0, int(me.health));
        p.max_health = form_table()[size_t(me.form)].health;
        p.hurt_age = hurt_age_;
        p.hurt_amount = hurt_amount_;
        p.hurt_from = bearing(me, hurt_from_);
        p.hunters_dazzled = int(dazzled_.size());
        p.locked = me.locked;
        p.room_denied = me.no_room > 0;
        p.form_changes = me.changes;
        p.max_form_changes = rules.form_changes;
        p.decoys = me.decoys;
        p.max_decoys = rules.decoys;
        p.flashes = me.flashes;
        p.max_flashes = rules.flashes;
        p.choosing = me.alive && hud.stage == Stage::kHiding && !me.chosen;
        for (size_t i = 0; i < 4; ++i) p.offered[i] = me.offered[i];
        p.pointing_at = me.alive && playing ? c.form_in_sight() : -1;
        if (r.whistle_at) {
            p.whistle_in = until(r.whistle_at);
            p.whistle_every = float(r.whistle_at - r.whistle_from) / kStepsPerSecond;
        }
        p.whistling = whistle_age_ < 0.8f;
        p.breath = {me.breath, me.winded};
        if (!me.alive && r.popped_at) {
            hud.popped.by = name_of(c, r.popped_by);
            hud.popped.form = r.popped_form;
            const uint32_t hunt_began = r.round_ends ? r.round_ends - uint32_t(ticks(rules.hunt_seconds)) : r.stage_began;
            hud.popped.seconds_hidden = r.popped_at > hunt_began ? float(r.popped_at - hunt_began) / kStepsPerSecond : 0;
            hud.popped.decoys_shot = r.decoys_shot;
            hud.popped.shots_missed = r.shots_missed;
        }
    }

    for (int i = 0; i < kMaxPlayers; ++i) {
        const RosterRow& row = roster[size_t(i)];
        if (!row.present) continue;
        HudPlayer p;
        p.number = i;
        p.name = row.name;
        p.team = part(row.side);
        p.colour = row.colour;
        p.honours = row.honours;
        p.you = i == number;
        p.bot = row.bot;
        p.alive = p.you ? me.alive : row.alive;
        p.connected = row.connected;
        p.muted = in.muted.contains(i);
        p.can_report = !p.you && row.known && c.roster()[size_t(number)].known;
        p.can_mute = !p.you && !row.bot && row.side == side;
        p.talking = row.talking && !p.muted;
        p.ready = row.ready;
        p.wants_rematch = row.rematch;
        if (p.you && me.team == Team::kProps && me.form >= 0) {
            p.form = me.form;
            p.health = max(0, int(me.health));
        }
        for (const SeenMate& m : c.mates())
            if (m.player == i) {
                if (const Client::Thing* t = c.thing(m.object)) p.form = t->form;
                p.health = max(0, int(m.health));
            }
        if (p.form >= 0) p.max_health = form_table()[size_t(p.form)].health;
        p.ping_ms = row.ping_ms;
        p.pops = row.pops;
        p.prop_hits = row.prop_hits;
        p.decoys_popped = row.decoys_popped;
        p.rounds_survived = row.rounds_survived;
        p.seconds_survived = row.seconds_survived;
        p.shots_baited = row.shots_baited;
        hud.players.push_back(p);
    }
    std::stable_partition(hud.players.begin(), hud.players.end(), [&](const HudPlayer& p) {
        for (const RosterRow& row : roster)
            if (row.present && row.name == p.name && row.colour == p.colour) return row.side == side;
        return false;
    });

    if (hud.stage == Stage::kRoundOver || hud.stage == Stage::kMatchOver) {
        HudRoundEnd& e = hud.round_end;
        e.winner = Team(r.winner);
        e.won = e.winner == me.team;
        e.last_prop = name_of(c, r.last_prop);
        e.last_form = r.last_form;
        e.found_by = name_of(c, r.found_by);
        if (e.winner == Team::kProps) e.found_by.clear();
        e.seconds_to_spare = float(r.ticks_to_spare) / kStepsPerSecond;
        hud.won_match = hud.stage == Stage::kMatchOver && r.match_winner == side;
        hud.results_age = in.results_age;
    }
    watch(in, hud.replay);
    hud.dark = in.dark;
}

}  // namespace ph
