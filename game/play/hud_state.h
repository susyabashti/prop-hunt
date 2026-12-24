// Everything the menus and the in-match interface may show, filled in by the game once per frame.
// It only ever holds what this player is allowed to know. For example, a Hunter never finds a living
// Prop's form in here.
#pragma once
#include <array>
#include <cstdint>
#include <string>
#include <vector>

namespace ph {

enum class Team : uint8_t { kNone, kHunters, kProps };

enum class Stage : uint8_t {
    kWaiting,    // Not enough players yet, or the lobby countdown.
    kHiding,     // Props hide, Hunters cannot see.
    kHunt,
    kFrenzy,     // The last part of the hunt.
    kRoundOver,
    kMatchOver,
};

// What a shot hit. The four hit marks in art/screens.
enum class HitKind : uint8_t { kScenery, kDecoy, kProp, kPop };

struct HudFeedRow {
    enum class What : uint8_t { kHitProp, kPoppedProp, kPoppedDecoy };
    What what = What::kPoppedProp;
    std::string hunter, prop;  // Player names. `prop` is empty for a decoy.
    int form = -1;             // What the Prop looked like, once it has popped. -1 when it must stay secret.
    bool you = false;          // You are one of the two.
    float age = 0;             // Seconds.
};

struct HudPlayer {
    std::string name;
    Team team = Team::kNone;
    bool you = false, bot = false, alive = true, connected = true;
    int form = -1;             // Teammates only, and only for Props. -1 when it must stay secret.
    int health = 0, max_health = 0;  // Teammates only.
    int ping_ms = 0;
    int pops = 0, prop_hits = 0, decoys_popped = 0;       // As a Hunter, whole match.
    int rounds_survived = 0, seconds_survived = 0, shots_baited = 0;  // As a Prop, whole match.
};

struct HudWeapon {
    int weapon = -1;           // Index into weapon_table(). -1 for an empty slot.
    int loaded = 0, magazine = 0;  // Both 0 for melee.
};

struct HudHitMark {
    HitKind kind = HitKind::kScenery;
    int damage = 0;
    float age = 0;
};

struct HudHunter {
    std::array<HudWeapon, 3> slots;  // Primary, sidearm, melee.
    int held = 0;
    bool reloading = false;
    float reload_done = 0;           // 0 to 1.
    float aim = 0;                   // 0 from the hip to 1 fully aimed.
    float spread_degrees = 0;        // Half angle, for a crosshair that opens and closes.
    bool inspecting = false;         // The interface fades out while this is set.
    bool waiting_to_start = false;   // Hiding stage: cover the view.
    float blinded = 0;               // 0 to 1, from a flash.
    std::vector<HudHitMark> hit_marks;  // Newest last.
};

struct HudProp {
    int form = 0;
    int health = 0, max_health = 0;
    float hurt_age = 100;            // Seconds since the last hit.
    int hurt_amount = 0;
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
    bool in_match = false;
    Stage stage = Stage::kWaiting;
    float seconds_left = 0;          // In this stage. During the hunt it counts through the frenzy to the end of the round.
    float stage_age = 0;             // Seconds since this stage began.
    int round = 0, wins_needed = 4;
    int my_wins = 0, their_wins = 0;
    Team team = Team::kNone;
    int props_hiding = 0, props_total = 0;
    bool alive = false;
    std::string watching;            // The teammate you follow after popping.
    HudHunter hunter;                // Read when team is kHunters.
    HudProp prop;                    // Read when team is kProps.
    std::vector<HudFeedRow> feed;    // Newest first.
    std::vector<HudPlayer> players;  // Everyone, your team first.
    std::vector<HudSound> sounds;
    Team round_winner = Team::kNone;
    bool won_round = false, won_match = false;
    int ping_ms = 0;
    bool reconnecting = false;       // Nothing has arrived from the server for a while.
};

}  // namespace ph
