// One player's body and everything that belongs to it. step_actor() is the part of the rules that a
// player's own machine runs ahead of the server, so it only uses what that player knows.
#pragma once
#include <vector>

#include "sim/forms.h"
#include "sim/match_words.h"
#include "sim/rules.h"
#include "sim/slide.h"
#include "sim/stance.h"
#include "sim/weapons.h"

namespace ph {

using Tick = uint32_t;

enum Button : uint16_t {
    kJump = 1 << 0,
    kSprint = 1 << 1,
    kFire = 1 << 2,
    kAim = 1 << 3,
    kReload = 1 << 4,
    kInspect = 1 << 5,
    kLock = 1 << 6,
    kCopy = 1 << 7,
    kChange = 1 << 8,
    kDecoy = 1 << 9,
    kFlash = 1 << 10,
    kTurnLeft = 1 << 11,
    kTurnRight = 1 << 12,
    kSlide = 1 << 13,                // Out of a run. Otherwise it crouches.
    kTakenOver = 1 << 14,            // Not a key. The view that comes with it holds what the player pulled back. See take_over().
    kFireMode = 1 << 15,             // Single shots or full auto.
};

// What a player asked for during one step. Stored exactly as it is sent, so both ends agree.
struct Input {
    uint16_t buttons = 0;
    int8_t right = 0, forward = 0;   // -127 to 127.
    uint16_t yaw = 0;                // A full turn is 65536.
    int16_t pitch = 0;               // 32767 is straight up.
    uint8_t choice = 0;              // Hunters: weapon slot 1 to 3. Props: starting form 1 to 4. 0 for none.
    uint32_t seen = 0;               // The moment on screen, in 1/256 steps of the server's clock.

    void set_move(float2 v);
    void set_look(float yaw_radians, float pitch_radians);
    float2 move() const { return {float(right) / 127.f, float(forward) / 127.f}; }
    float yaw_radians() const { return float(yaw) * (2 * kPi / 65536.f); }
    float pitch_radians() const { return float(pitch) * (kPi / 2 / 32767.f); }
    bool operator==(const Input&) const = default;
};

struct Actor {
    Team team = Team::kNone;
    bool alive = false;
    Motion motion;
    float yaw = 0, pitch = 0;        // Where the player looks.
    uint16_t held = 0;               // Buttons down last step, to notice new presses.
    float stride = 0;                // Metres since the last footstep.
    float breath = 1;                // Left for running: 1 rested to 0 out of breath.
    bool winded = false;             // Ran until nothing was left, and has not got enough of it back yet.

    // Hunters.
    Loadout loadout;
    uint8_t slot = 0;
    int16_t loaded[kWeaponSlots] = {};
    float fire_wait = 0;             // Seconds until the next shot.
    uint8_t full_auto = 0;           // One bit for each slot whose selector stands there.
    float mode_left = 0;             // Seconds until the thumb is done with it.
    float reload_left = 0, draw_left = 0;
    uint8_t reload_style = 0;        // Of the last reload: 0 calm, 1 to 3 fast. Those only look different. See Weapon::fast_reloads.
    uint8_t fast_reloads = 9;        // Which of those it was the last four times, two bits each, the newest lowest.
    float fight = 0;                 // How much of one they are in: 1 once they hit somebody, 0 when all is quiet.
    float swing_left = 0;            // Seconds until a swing lands. 0 when not swinging.
    float inspect_for = 0;           // Seconds left of looking the weapon over.
    bool showing = false;            // The long way, in which the weapon opens up.
    float aim = 0;                   // 0 hip to 1 aimed.
    float2 kicked;                   // How far recoil has moved the view, in degrees: up, right.
    float2 kicking;                  // What is still to come of the last shots. A kick takes a few steps.
    float2 countered;                // How much of `kicked` the player has pulled back. That much does not settle.
    float shot_heat = 0;             // Extra spread from firing, in degrees.
    uint16_t burst = 0;              // Shots since the gun last came to rest. Counts down again once it is let go.
    float since_shot = 10;           // Seconds.
    uint16_t shots = 0;              // This life. Seeds the scatter.
    float blind = 0, slowed = 0;     // Seconds left.
    float blind_from = 1;            // What blind started at, to fade it.
    float slide_for = 0;             // Seconds since the slide began. 0 when not sliding.
    float low = 0;                   // The eye: 0 standing to 1 down in a slide.
    float slide_asked = 0;           // Seconds left for a slide that was asked for to begin.
    float slide_wait = 0;            // Seconds on the ground until the next one.
    bool crouched = false;
    float crouch = 0;                // The eye: 0 standing to 1 crouched.
    float crouch_held = 0;           // Seconds the key has been down.

    // Props.
    int16_t form = -1;
    Quat turn;
    bool locked = false;
    bool lock_waiting = false;       // Asked to lock where it cannot. Happens on landing.
    bool hung = false;               // Has locked in mid-air since it last stood on something. It can only do so once.
    Pose rest;                       // Where a locked Prop settles.
    bool chosen = false;             // Has picked a starting form.
    int8_t changes = 0, decoys = 0, flashes = 0;
    int16_t offered[4] = {-1, -1, -1, -1};
    int16_t next_random = -1;        // Rolled ahead by the server, so a change can be shown at once.
    float pause = 0;                 // Seconds until the next form change, decoy or flash.
    float no_room = 0;               // Seconds left to show that a change did not fit.
    int16_t health = 0;

    Pose pose() const { return {motion.position, turn}; }
    const Weapon& weapon() const { return weapon_table()[loadout.weapon[slot]]; }
};

constexpr int kWhistles = 6;       // One small set, shared by every Prop on every map.

// Things that happen. The same list feeds sounds, effects, scores and the network.
enum class What : uint8_t {
    // Hunters.
    kShot,          // detail: weapon. seed: scatter. at, direction.
    kSwing,         // detail: weapon.
    kDryFire,
    kReload,        // detail: weapon. amount: 1 if it was empty, 2 for every shell after the first. seed: Actor::reload_style.
    kReloaded,
    kDraw,          // detail: weapon.
    kInspect,       // detail: weapon. amount: 1 if it opens up, see Weapon::show.
    kFireMode,      // The selector goes over. detail: weapon. amount: 1 for full auto, 0 for single shots.
    kBlow,          // A swing lands. Only inside the match.
    // Anyone.
    kJump,
    kLand,          // amount: speed in cm/s.
    kFootstep,      // detail: size tier, or 0 for a Hunter.
    kSlide,         // A Hunter goes down. amount: speed in cm/s.
    kWinded,        // Ran until out of breath.
    // Props.
    kLocked,
    kUnlocked,
    kNoRoom,
    kFormChange,    // detail: the new form.
    kDecoyDropped,  // detail: form.
    kFlashUsed,
    kWhistle,       // detail: which of the kWhistles. seed: pitch.
    // Results, decided by the server.
    kImpact,        // hit: what was struck. at, direction: the surface. amount: damage, shooter only.
    kPropHurt,      // amount: damage. direction: towards the shooter.
    kPropPopped,    // detail: form. other: who did it. direction: towards the shooter.
    kDecoyPopped,   // The same. amount: what bursts out of it, see PropPart::kBurst.
    kBlinded,       // amount: 0 to 100.
    kLaugh,         // A Prop that nobody found, after the round. detail: which, see PropPart::kLaugh.
    kStageBegan,    // detail: Stage.
};

constexpr uint8_t kNobody = 255;

struct Event {
    What what = What::kShot;
    uint8_t player = kNobody;   // Who did it, or who it happened to.
    uint8_t other = kNobody;
    HitKind hit = HitKind::kScenery;
    Material material = Material::kStone;
    int16_t detail = 0;
    int16_t amount = 0;
    uint32_t seed = 0;
    uint16_t object = 0;        // The object it happened to, or 0.
    float3 at, direction;
};

// Shapes used by a match: every form by its index, then these two.
std::vector<SolidShape> match_shapes();
ShapeId hunter_shape();
ShapeId low_hunter_shape();  // Crouched or sliding.
ShapeId probe_shape();          // A small ball that keeps cameras out of walls.
constexpr float kHunterEye = 1.62f;  // Standing. hunter_eye() knows about slides.

struct StepAround {
    const Solids& solids;
    const Rules& rules;
    Stage stage = Stage::kHunt;
    uint32_t self = 0;          // The object this Prop is, so it does not bump into itself.
};

void step_actor(Actor& actor, const Input& input, const StepAround& around, std::vector<Event>& events);

// Where the player's eye is and which way it looks, recoil included.
struct Eye {
    float3 at, direction;
    float yaw = 0, pitch = 0;
};
Eye hunter_eye(const Actor& actor);
Eye prop_eye(const Actor& actor, const Solids& solids);
// How far a camera can go from here before it meets a part of the map. `way` has length 1.
float clear_way(const Solids& solids, float3 from, float3 way, float far);
float3 look_towards(float yaw, float pitch);
// Whoever pulls a climbing weapon back down looks further down than the picture shows. Once the shooting is over, this moves
// that difference from the recoil into the player's own view, and nothing changes on screen. Call it before every step
// with where the player looks, and add what it returns to the buttons of that step. It goes on saying so at rest, because
// the message that says it first may get lost.
uint16_t take_over(const Actor& actor, float& yaw, float& pitch);

// The form under a Prop's aim point that it may copy, or -1.
int form_in_sight(const Actor& actor, const StepAround& around);

constexpr float kModeTime = 0.3f;    // Seconds from pressing the key until the weapon can fire again.
bool fires_on(const Actor& actor);   // For as long as the trigger is down.
float shots_per_minute(const Actor& actor);
// How far along the reload is, from 0 to 1. When loading shell by shell, how far along this shell is.
float reload_done(const Actor& actor);
// Whether they would reload fast now.
bool in_a_fight(const Actor& actor);
// Which fast reload would come next: any of two, but not three times the same, or any of three, but not twice.
int next_fast_reload(const Actor& actor);
float spread_now(const Actor& actor);
float steadiness(const Actor& actor);  // Kicks are multiplied by this.
// The direction of one pellet of a shot.
float3 pellet_direction(float3 direction, float spread_degrees, uint32_t seed, int pellet);

void give_weapons(Actor& actor, const Loadout& loadout);
bool take_form(Actor& actor, int form, const StepAround& around);

}  // namespace ph
