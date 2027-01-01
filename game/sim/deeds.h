// What each player did in a round, for the XP they get for it. It only watches the match: nothing in there depends on it.
// The server tells everyone theirs once the round is over, so nobody learns from it where somebody hides.
// What it all is worth is in progress/progress.h.
#pragma once
#include <array>
#include <vector>

#include "sim/honours.h"
#include "sim/match.h"

namespace ph {

struct WeaponDeeds {
    uint8_t weapon = 0;              // Into weapon_table().
    uint8_t catches = 0;
    uint8_t helped = 0;              // They hit a Prop that a teammate caught soon after.
    uint8_t clean = 0;               // Catches in which at least half of the last shots landed.
    bool operator==(const WeaponDeeds&) const = default;
};

struct RoundDeeds {
    uint8_t round = 0;               // From 1.
    uint8_t people = 0;              // In the match when the round ended, with this player. The others were computer players.
    bool took_part = false;          // Rather than having left the game alone.
    bool won = false;
    bool match_over = false, match_won = false;
    uint16_t feats = 0;              // One bit for each Badge that this round alone can earn. For kGhost it takes every round of a match.
    // As a Prop.
    bool hid = false;                // This was a round of hiding for them.
    bool survived = false;
    bool tiny = false;               // As something tiny, at the end.
    uint16_t seconds_hidden = 0;
    uint8_t escapes = 0;             // Hit, and then either not found for a while or there until the end.
    uint8_t decoys_shot = 0;
    // As a Hunter. Only weapons with something to count.
    uint8_t late_catches = 0;        // In the Final Frenzy.
    std::vector<WeaponDeeds> weapons;
    bool did(Badge b) const { return feats >> int(b) & 1; }
    bool operator==(const RoundDeeds&) const = default;
};

class DeedWatcher {
public:
    // After each step of the match, with what the players pressed for it. `people` is how many of them are connected.
    void watch(const Match& match, const std::array<Input, kMaxPlayers>& inputs, int people);
    // Somebody else has this place now.
    void forget(int player) { all_[size_t(player)] = {}; }
    // Whether a round ended in the last step, and then what each player did in it.
    bool round_ended() const { return ended_; }
    const RoundDeeds& deeds(int player) const { return all_[size_t(player)].deeds; }

    // Shots that this player has fired in the round, and how many of them hit a Prop.
    struct Aim {
        int shots = 0, hits = 0;
    };
    Aim aim(int player) const { return {all_[size_t(player)].shots, all_[size_t(player)].hits}; }

    static constexpr float kEscape = 20, kHelp = 20, kClean = 5;  // Seconds: without another hit, from the hit to the catch, and which shots count.
    static constexpr float kQuick = 10, kLast = 5;                // Seconds: in which three catches are quick, and that are left when a catch is the last one.
    static constexpr int kThree = 3;                              // Catches, and also how many Props it takes for "all of them" to mean something.
    static constexpr int kBarelyAlive = 5;                        // Health.
    static constexpr float kStill = 0.3f;                         // Metres that still count as not moving. Landing and sliding off an edge take a little.
    static constexpr float kLeastPlaying = 1;                     // Seconds of moving, looking around or pressing anything that count as taking part.

private:
    struct Watched {
        RoundDeeds deeds;
        int busy = 0;                // Steps.
        uint16_t yaw = 0;            // Where they looked last.
        int16_t pitch = 0;
        int hidden_before = 0;       // Score::ticks_survived when the hunt began.
        Tick hurt = 0;               // As a Prop. 0 when they have got away.
        std::array<Tick, kMaxPlayers> hurt_by = {};  // The last hit by each Hunter.
        std::array<uint8_t, kMaxPlayers> hurt_with = {};
        std::vector<Tick> fired, landed;             // As a Hunter, in the last few seconds.
        std::vector<Tick> catches;
        int shots = 0, hits = 0;
        bool missed = false, unhurt = true;          // A shot that hit no Prop. Nobody hit this Prop.
        bool still = false;                          // As a Prop that has not moved or changed since the hunt began.
        float3 hid_at;
        int hid_as = -1;
    };
    WeaponDeeds& with(Watched& w, int weapon);
    void begin(const Match& match);
    void end(const Match& match, int people);
    void caught(const Match& match, int prop, int by);
    uint16_t feats(const Match& match, int player) const;

    std::array<Watched, kMaxPlayers> all_;
    bool counting_ = false, ended_ = false;
    bool late_ = false;              // The Final Frenzy has begun.
};

}  // namespace ph
