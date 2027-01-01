// The match itself: players, rounds, objects and who won. The server runs one of these and it alone
// decides. It knows everything, so nothing here may be shown to a player without going through
// knowledge.h first.
#pragma once
#include <array>
#include <string>

#include "core/grid.h"
#include "sim/prop_looks.h"
#include "sim/actor.h"
#include "sim/map.h"

namespace ph {

constexpr int kMaxPlayers = 12;
constexpr float kClearOfStarts = 1.2f;  // Metres around every starting place where no loose object stands.

struct Score {
    int pops = 0, prop_hits = 0, decoys_popped = 0;                      // As a Hunter.
    int rounds_survived = 0, ticks_survived = 0, shots_baited = 0;       // As a Prop.
};

struct Player {
    bool present = false;
    bool bot = false;
    bool connected = true;
    std::string name;
    uint8_t side = 0;               // 0 or 1. Sides swap roles after every round.
    uint8_t colour = 0;
    bool ready = false, wants_rematch = false, talking = false;
    PropLook look;                  // Nothing here depends on it. It goes along with what it is seen in.
    Loadout loadout;                // Used from the next time weapons are handed out.
    Actor actor;
    uint16_t object = 0;            // The object a living Prop is.
    Score score;
    // This round, as a Prop.
    int8_t last_whistle = -1;
    Tick popped_at = 0;
    uint8_t popped_by = kNobody;
    int16_t popped_form = -1;
    int decoys_shot = 0, shots_missed = 0;
    Tick last_hurt = 0;
};

// Something standing in the world. A loose object, a decoy and a living Prop are the same kind of
// thing, and Hunters must never be able to tell them apart by anything but looking.
struct Object {
    enum class Kind : uint8_t { kLoose, kDecoy, kProp };
    uint16_t id = 0;
    uint16_t form = 0;
    Pose pose;
    Kind kind = Kind::kLoose;
    uint8_t owner = kNobody;
    int16_t health = 0;             // Decoys only. A Prop's health belongs to its player.
    bool sways = false;             // An unlocked Prop is never quite still.
    bool hangs = false;             // In mid-air, where no loose object ever is.
};

// Where everyone sees an object. An unlocked Prop never stands quite still.
Pose as_seen(const Object& object, Tick now);

struct RoundState {
    Stage stage = Stage::kWaiting;
    Tick stage_began = 0;
    Tick stage_ends = 0;            // 0 means it waits for something else.
    Tick round_ends = 0;            // End of the hunt, frenzy included.
    int round = 0;                  // From 1.
    std::array<int, 2> wins = {0, 0};
    uint8_t hunting_side = 0;
    Tick whistle_at = 0;            // 0 for none.
    Tick whistle_from = 0;          // When the countdown to it began.
    Team winner = Team::kNone;      // Of the round.
    int8_t match_winner = -1;       // Side.
    uint8_t last_prop = kNobody, found_by = kNobody;
    int16_t last_form = -1;
    Tick ticks_to_spare = 0;
};

class Match {
public:
    Match(Map map, const Rules& rules, uint32_t seed);

    // Players. Numbers stay the same for as long as the player is in the match.
    int add_player(const std::string& name, bool bot = false);  // -1 if full.
    void remove_player(int player);
    void set_side(int player, int side);
    bool start_early = false;       // Begin without waiting for everyone to be ready.

    void step(const std::array<Input, kMaxPlayers>& inputs);

    Tick now() const { return now_; }
    const RoundState& round() const { return round_; }
    const Rules& rules() const { return rules_; }
    const Map& map() const { return map_; }
    const Solids& solids() const { return solids_; }
    const std::vector<Object>& objects() const { return objects_; }
    // For films: takes the loose objects off a straight path, `wide` metres to each side.
    void clear_path(float3 from, float3 to, float wide);
    const std::vector<Event>& events() const { return events_; }  // From the last step.
    std::array<Player, kMaxPlayers>& players() { return players_; }
    const std::array<Player, kMaxPlayers>& players() const { return players_; }
    const Object* object(uint16_t id) const;
    Team team_of(int side) const { return side == round_.hunting_side ? Team::kHunters : Team::kProps; }
    int living_props() const;
    int count_props() const;
    StepAround around(int player) const { return {solids_, rules_, round_.stage, players_[size_t(player)].object}; }

    // Tests and practice only.
    void end_stage_now() { round_.stage_ends = now_; }
    bool force_form(int player, int form);

private:
    void begin(Stage stage, float seconds);
    void begin_round();
    void end_round(Team winner);
    void advance_round();
    void scatter_objects();
    void spawn(int player);
    uint16_t new_id();
    Object& add_object(int form, const Pose& pose, Object::Kind kind, uint8_t owner);
    void remove_object(uint16_t id);
    void copy_bodies();
    void remember();
    int random_form(int not_this, int tier = 0);
    float random() { return float(random_bits() >> 8) / 16777216.f; }
    uint32_t random_bits();

    void handle(int player, const Input& input, Event event);
    void resolve_shot(int player, const Input& input, const Event& shot);
    void resolve_blow(int player, const Input& input, const Event& blow);
    void resolve_flash(int player, const Event& flash);
    // Finds what a ray hits, with living Props where the shooter saw them.
    struct Struck {
        bool any = false;
        RayHit hit;
        int prop = -1;              // Player number of a living Prop.
        uint16_t object = 0;
        HitKind kind = HitKind::kScenery;
    };
    Struck strike(float3 from, float3 direction, float range, float seen) const;
    HitKind damage_prop(int prop, int by, int damage, float3 from);
    HitKind damage_decoy(uint16_t object, int by, int damage, float3 from);
    void whistle();
    void laugh();
    void say(Event e) { events_.push_back(e); }

    Map map_;
    Rules rules_;
    Solids solids_;
    std::array<Player, kMaxPlayers> players_;
    std::vector<Object> objects_;
    std::vector<Event> events_;
    RoundState round_;
    Tick now_ = 1;
    uint32_t random_state_;
    uint32_t first_place_ = 0;      // Where the first of each side starts this round.
    std::vector<uint16_t> ids_;     // Shuffled every round, so a number says nothing.
    size_t next_id_ = 0;

    struct Past {
        Tick tick = 0;
        struct Prop {
            bool there = false;
            uint16_t object = 0;
            int16_t form = -1;
            Pose pose;
        };
        std::array<Prop, kMaxPlayers> props;
    };
    static constexpr int kPast = 32;
    std::array<Past, kPast> past_;
};

}  // namespace ph
