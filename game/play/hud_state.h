// Everything the menus and the in-match interface may show, filled in by the game once per frame.
// It only ever holds what this player is allowed to know. For example, a Hunter never finds a living
// Prop's form in here.
#pragma once
#include <array>
#include <cstdint>
#include <string>
#include <vector>

#include "net/outfit.h"
#include "sim/honours.h"
#include "sim/match_words.h"

namespace ph {

struct HudFeedRow {
    enum class What : uint8_t { kHitProp, kPoppedProp, kPoppedDecoy };
    What what = What::kPoppedProp;
    std::string hunter, prop;  // Player names. `prop` is empty for a decoy.
    int form = -1;             // What the Prop looked like, once it has popped. -1 when it must stay secret.
    bool you = false;          // You are one of the two.
    float age = 0;             // Seconds.
};

struct HudPlayer {
    int number = -1;           // Their place in the match. Session::mute() wants it.
    std::string name;
    Team team = Team::kNone;
    int colour = 0;            // 0 to 11. Stays with the player all match.
    Honours honours;           // The badges beside their name.
    bool you = false, bot = false, alive = true, connected = true;
    bool talking = false;      // Never for somebody you muted.
    bool can_mute = false, muted = false;  // People on your team can be muted, by you and for you only.
    bool can_report = false;   // They have an account on our servers, and so do you.
    bool ready = false;        // In the lobby.
    bool wants_rematch = false;  // When the match is over.
    int form = -1;             // Teammates only, and only for Props. -1 when it must stay secret.
    int health = 0, max_health = 0;  // Teammates only.
    int ping_ms = 0;
    int pops = 0, prop_hits = 0, decoys_popped = 0;       // As a Hunter, whole match.
    int rounds_survived = 0, seconds_survived = 0, shots_baited = 0;  // As a Prop, whole match.
};

struct HudWeapon {
    int weapon = -1;           // Index into weapon_table(). -1 for an empty slot.
    int loaded = 0, magazine = 0;  // Both 0 for melee.
    std::string finish;        // Empty for bare metal.
    float wear = 0;            // 0 factory new to 1 battle-scarred.
};

struct HudHitMark {
    HitKind kind = HitKind::kScenery;
    int damage = 0;
    float age = 0;
};

// What is left for running.
struct HudBreath {
    float left = 1;                  // 1 rested to 0 out of breath.
    bool winded = false;             // Has to walk until there is enough of it again.
};

struct HudHunter {
    std::array<HudWeapon, 3> slots;  // Primary, sidearm, melee.
    int held = 0;
    bool reloading = false;
    float reload_done = 0;           // 0 to 1.
    float aim = 0;                   // 0 from the hip to 1 fully aimed.
    float spread_degrees = 0;        // Half angle, for a crosshair that opens and closes.
    bool selector = false, full_auto = false;  // Whether the weapon in the hands has one, and where it stands.
    bool inspecting = false;         // The interface fades out while this is set.
    bool waiting_to_start = false;   // Hiding stage: cover the view.
    float blinded = 0;               // 0 to 1, from a flash.
    HudBreath breath;
    std::vector<HudHitMark> hit_marks;  // Newest last.
};

struct HudProp {
    int form = 0;
    int health = 0, max_health = 0;
    float hurt_age = 100;            // Seconds since the last hit.
    int hurt_amount = 0;
    float hurt_from = 0;             // Radians from straight ahead, turning right is positive.
    int hunters_dazzled = 0;         // Blinded by your flash right now.
    bool locked = false;
    bool room_denied = false;        // The last form change did not fit. True for about a second.
    int form_changes = 0, max_form_changes = 0;
    int decoys = 0, max_decoys = 0;
    int flashes = 0, max_flashes = 0;
    bool choosing = false;           // Starting forms are on offer.
    std::array<int, 4> offered = {-1, -1, -1, -1};
    int pointing_at = -1;            // Form under the aim point that can be copied.
    float whistle_in = -1;           // Seconds. Below 0 means no whistle is due.
    float whistle_every = 0;         // The full length of the current countdown.
    bool whistling = false;
    HudBreath breath;
};

// Shown after you pop, until the round ends.
struct HudPopped {
    std::string by;
    int form = -1;
    float seconds_hidden = 0;        // This round.
    int decoys_shot = 0;             // Yours.
    int shots_missed = 0;            // Shots that passed close to you or hit something beside you.
};

// How the round ended.
struct HudRoundEnd {
    Team winner = Team::kNone;
    bool won = false;
    std::string last_prop;           // The last one standing, or the last to be found.
    int last_form = -1;
    std::string found_by;            // Empty if the last Prop survived.
    float seconds_to_spare = 0;      // Left on the clock when it ended.
};

// A replay on show: how a Prop was caught, through the Hunter's eyes.
struct HudReplay {
    bool on = false;
    bool last_catch = false;         // The last one of the round, for everybody. Otherwise it is how you were caught.
    std::string hunter, prop;        // Player names.
    int hunter_colour = 0;
    int form = -1;                   // What the Prop looked like.
    HudHunter eyes;                  // That Hunter's weapons, aim and hit marks.
    float age = 0, left = 0;         // Seconds.
    float shown = 0, caught_at = 1;  // How far along it is, and where in it the catch comes, 0 to 1.
    bool caught = false;             // It has come to that.
};

// For the option that shows sounds on screen.
struct HudSound {
    enum class What : uint8_t { kWhistle, kSteps, kShot };
    What what = What::kWhistle;
    float direction = 0;             // Radians from straight ahead, turning right is positive.
    float nearness = 0;              // 0 far to 1 here.
    float age = 0;
};

struct HudState {
    bool in_match = false;           // Not in the lobby.
    Stage stage = Stage::kWaiting;
    float seconds_left = 0;          // In this stage. During the hunt it counts through the frenzy to the end of the round.
                                     // Below 0 in a lobby that waits for someone.
    float stage_age = 0;             // Seconds since this stage began.
    std::string map_name;
    int round = 0, wins_needed = 4;
    int my_wins = 0, their_wins = 0;
    Team team = Team::kNone;         // In the lobby, what you start as.
    int props_hiding = 0, props_total = 0;
    bool alive = false;
    std::string watching;            // The teammate you follow after popping.
    HudHunter hunter;                // Read when team is kHunters.
    HudProp prop;                    // Read when team is kProps.
    HudPopped popped;                // Read when team is kProps and alive is false.
    std::array<uint8_t, kMostWeapons> caught = {};  // Props you caught in this round with each weapon.
    std::vector<HudFeedRow> feed;    // Newest first.
    std::vector<HudPlayer> players;  // Everyone, your team first.
    std::vector<HudSound> sounds;
    HudRoundEnd round_end;           // Read in kRoundOver and kMatchOver.
    float results_age = 0;           // Seconds since all the results came up. Below 0 while only the headline shows, because the
                                     // last catch comes first.
    HudReplay replay;
    float dark = 0;                  // 0 to 1: how far the picture is faded out, just before and after it jumps to a replay and back.
    bool won_match = false;
    int ping_ms = 0;
    bool reconnecting = false;       // Nothing has arrived from the server for a while.
};

}  // namespace ph
