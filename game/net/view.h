// What one player is shown of the match, in the same whole numbers that travel over the network.
// Nothing about a player's view exists outside this, so what is not in here cannot leak.
#pragma once
#include <array>

#include "core/grid.h"
#include "net/bits.h"
#include "sim/match.h"

namespace ph {

struct SeenObject {
    uint16_t id = 0;       // For a Hunter these are made up for that Hunter alone.
    uint16_t form = 0;
    GridPose pose;
    uint8_t smoke = 0;     // Of the last change of form that this viewer saw, see PropPart::kSmoke. For a Hunter it is 0 until then, so it gives nobody away.
    bool operator==(const SeenObject&) const = default;
};

struct SeenHunter {
    uint8_t player = 0;
    int32_t x = 0, y = 0, z = 0;
    uint16_t yaw = 0;
    int16_t pitch = 0;
    uint8_t weapon = 0;
    bool aiming = false, grounded = true, reloading = false, dazzled = false, sliding = false, crouching = false, winded = false;
    uint8_t breath = 15;   // How much is left for running, from 0 to 15.
    bool empty = false;    // The weapon is shot empty. Some then stand open.
    bool operator==(const SeenHunter&) const = default;

    float3 position() const { return float3(float(x), float(y), float(z)) / kGridPerMetre; }
    float yaw_radians() const { return float(yaw) * (2 * kPi / 65536.f); }
    float pitch_radians() const { return float(pitch) * (kPi / 2 / 32767.f); }
};

// What everyone can see of a Hunter.
SeenHunter from_outside(int player, const Actor& hunter);

// A living Prop on your own team.
struct SeenMate {
    uint8_t player = 0;
    uint16_t object = 0;
    int16_t health = 0;
    bool operator==(const SeenMate&) const = default;
};

struct RoundFacts {
    uint8_t stage = 0;
    uint32_t stage_began = 0, stage_ends = 0, round_ends = 0;
    uint8_t round = 0;
    uint8_t wins[2] = {0, 0};
    uint8_t hunting_side = 0;
    uint32_t whistle_at = 0, whistle_from = 0;  // Props only.
    uint8_t winner = 0;
    int8_t match_winner = -1;
    uint8_t last_prop = kNobody, found_by = kNobody;
    int16_t last_form = -1;
    uint32_t ticks_to_spare = 0;
    uint8_t props_left = 0, props_total = 0;
    uint32_t popped_at = 0;                     // You, this round.
    uint8_t popped_by = kNobody;
    int16_t popped_form = -1;
    uint8_t decoys_shot = 0, shots_missed = 0;  // Yours. Only known once you have popped.
    bool operator==(const RoundFacts&) const = default;
};

struct View {
    Tick tick = 0;
    RoundFacts round;
    std::vector<SeenObject> objects;  // By id.
    std::vector<SeenHunter> hunters;  // By player. Without yourself.
    std::vector<SeenMate> mates;      // By player. Without yourself.
    Actor me;                         // Exact, so that running ahead of the server gives the same answers.
    uint16_t my_object = 0;

    const SeenObject* object(uint16_t id) const;
};

bool same(const Actor& a, const Actor& b);

// Writes only what differs from `base`, which the other end must have too.
void write_view(BitWriter& out, const View& view, const View& base);
bool read_view(BitReader& in, View& view, const View& base);

void write_rules(BitWriter& out, const Rules& rules);
void read_rules(BitReader& in, Rules& rules);

// How many objects would have to be written.
int objects_that_differ(const std::vector<SeenObject>& a, const std::vector<SeenObject>& b);

}  // namespace ph
