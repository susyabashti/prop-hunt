#include "sim/deeds.h"

#include <algorithm>

namespace ph {
namespace {

uint8_t one_more(uint8_t n) { return uint8_t(std::min(n + 1, 255)); }
bool within(Tick now, Tick then, float seconds) { return then && float(now - then) < seconds * kStepsPerSecond; }
int weapon_in_hand(const Actor& a) { return a.loadout.weapon[a.slot]; }

}  // namespace

WeaponDeeds& DeedWatcher::with(Watched& w, int weapon) {
    for (WeaponDeeds& d : w.deeds.weapons)
        if (d.weapon == weapon) return d;
    return w.deeds.weapons.emplace_back(WeaponDeeds{.weapon = uint8_t(weapon)});
}

void DeedWatcher::begin(const Match& match) {
    for (int i = 0; i < kMaxPlayers; ++i) {
        all_[size_t(i)] = {};
        all_[size_t(i)].deeds.round = uint8_t(match.round().round);
        all_[size_t(i)].hidden_before = match.players()[size_t(i)].score.ticks_survived;
    }
    counting_ = true;
}

void DeedWatcher::caught(const Match& match, int prop, int by) {
    Watched& hunter = all_[size_t(by)];
    Watched& hidden = all_[size_t(prop)];
    const Tick now = match.now();
    hunter.landed.push_back(now);
    const auto recent = [&](std::vector<Tick>& all) {
        std::erase_if(all, [&](Tick t) { return !within(now, t, kClean); });
        return all.size();
    };
    WeaponDeeds& best = with(hunter, weapon_in_hand(match.players()[size_t(by)].actor));
    best.catches = one_more(best.catches);
    // A weapon without shots, such as a mallet, is always clean.
    if (recent(hunter.landed) * 2 >= recent(hunter.fired)) best.clean = one_more(best.clean);
    for (int i = 0; i < kMaxPlayers; ++i) {
        if (i == by || !within(now, hidden.hurt_by[size_t(i)], kHelp)) continue;
        WeaponDeeds& helper = with(all_[size_t(i)], hidden.hurt_with[size_t(i)]);
        helper.helped = one_more(helper.helped);
    }
    hidden.hurt = 0;
    hidden.hurt_by = {};
}

void DeedWatcher::end(const Match& match, int people) {
    const RoundState& round = match.round();
    for (int i = 0; i < kMaxPlayers; ++i) {
        const Player& p = match.players()[size_t(i)];
        Watched& w = all_[size_t(i)];
        RoundDeeds& d = w.deeds;
        d.round = uint8_t(round.round);
        d.people = uint8_t(people);
        d.took_part = p.present && float(w.busy) >= kLeastPlaying * kStepsPerSecond;
        d.won = p.present && match.team_of(p.side) == round.winner;
        d.match_over = round.stage == Stage::kMatchOver;
        d.match_won = p.present && d.match_over && round.match_winner == p.side;
        d.seconds_hidden = uint16_t(clamp(float(p.score.ticks_survived - w.hidden_before) / kStepsPerSecond, 0, 65535));
        d.survived = p.present && p.actor.alive && p.actor.team == Team::kProps;
        if (w.hurt && d.survived) d.escapes = one_more(d.escapes);
    }
    counting_ = false;
    ended_ = true;
}

void DeedWatcher::watch(const Match& match, const std::array<Input, kMaxPlayers>& inputs, int people) {
    ended_ = false;
    const Tick now = match.now();
    // First what happened, because a new round only begins once the old one has ended.
    for (const Event& e : match.events()) {
        if (e.what == What::kStageBegan) {
            const Stage stage = Stage(e.detail);
            if (stage == Stage::kHiding) begin(match);
            if ((stage == Stage::kRoundOver || stage == Stage::kMatchOver) && counting_) end(match, people);
        }
        if (!counting_ || e.player >= kMaxPlayers) continue;
        Watched& w = all_[e.player];
        switch (e.what) {
            case What::kShot: w.fired.push_back(now); break;
            case What::kPropHurt:
                w.hurt = now;
                if (e.other >= kMaxPlayers) break;
                w.hurt_by[e.other] = now;
                w.hurt_with[e.other] = uint8_t(weapon_in_hand(match.players()[e.other].actor));
                all_[e.other].landed.push_back(now);
                break;
            case What::kPropPopped:
                if (e.other < kMaxPlayers) caught(match, e.player, e.other);
                w.hurt = 0;
                break;
            case What::kDecoyPopped: w.deeds.decoys_shot = one_more(w.deeds.decoys_shot); break;
            default: break;
        }
    }
    if (!counting_) return;
    for (int i = 0; i < kMaxPlayers; ++i) {
        Watched& w = all_[size_t(i)];
        const Input& in = inputs[size_t(i)];
        const Actor& a = match.players()[size_t(i)].actor;
        w.busy += a.alive && (in.buttons || in.right || in.forward || in.yaw != w.yaw || in.pitch != w.pitch);
        w.yaw = in.yaw, w.pitch = in.pitch;
        if (w.hurt && a.alive && !within(now, w.hurt, kEscape)) w.deeds.escapes = one_more(w.deeds.escapes), w.hurt = 0;
        for (std::vector<Tick>* all : {&w.fired, &w.landed})
            if (all->size() > 600) all->erase(all->begin(), all->begin() + 300);
    }
}

}  // namespace ph
