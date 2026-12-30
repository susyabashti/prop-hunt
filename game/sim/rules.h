// Every number that shapes a match, in one place. From sections 1 and 4 of the spec.
#pragma once
#include "sim/walker.h"

namespace ph {

struct Rules {
    int team_size = 4;               // 4 to 6.
    int wins_needed = 4;
    float waiting_seconds = 5;       // From enough players to the first round.
    float hiding_seconds = 30;
    float hunt_seconds = 210;        // Includes the frenzy.
    float frenzy_seconds = 30;       // The last part of the hunt.
    float round_over_seconds = 8;
    float match_over_seconds = 45;   // For the scores, what they paid, and a barrel.
    float last_catch_seconds = 8;    // Both last this much longer to show everyone the last catch. 0 leaves it out.

    float whistle_every_min = 20, whistle_every_max = 25;

    int form_changes = 3;
    int decoys = 3;
    int flashes = 1;
    float decoy_health = 0.35f;      // Of the form it copies.
    float copy_reach = 14;           // How far away a Prop can copy something.
    float action_pause = 0.35f;      // Between form changes, decoys and flashes.

    float flash_radius = 8;
    float blind_seconds = 2.8f;      // Looking straight at it from up close.
    float slow_seconds = 2.5f;
    float slow_speed = 0.6f;

    float frenzy_speed = 1.08f;      // Hunters only.
    float frenzy_reload = 1.2f;

    float furthest_rewind = 0.2f;    // Seconds a shot may look back to match what the shooter saw.
    float loose_fill = 0.8f;         // Share of the map's spots that hold something each round.
    int companions = 3;              // Up to this many smaller things gather around each.
};

// How each size of Prop moves. Tiny ones are quicker and turn tighter.
inline Gait prop_gait(int tier) {
    Gait g;
    if (tier == 1) g.walk = 4.0f, g.sprint = 5.6f, g.ground_response = 10;
    else if (tier == 2) g.walk = 4.5f, g.sprint = 6.4f, g.ground_response = 13;
    else g.walk = 5.0f, g.sprint = 7.4f, g.ground_response = 19;
    return g;
}

inline int ticks(float seconds) { return int(seconds * kStepsPerSecond + 0.5f); }

}  // namespace ph
