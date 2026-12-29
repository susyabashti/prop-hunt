// What each weapon does. How it looks and sounds lives elsewhere.
#pragma once
#include <span>

#include "core/math.h"

namespace ph {

enum class WeaponSlot : uint8_t { kPrimary, kSidearm, kMelee };
constexpr int kWeaponSlots = 3;
// What sort of weapon it is. The menus list weapons under these, in this order, and the slot follows from it.
enum class WeaponCategory : uint8_t { kNone, kSmg, kRifle, kShotgun, kSniper, kMachineGun, kPistol, kRevolver, kKnife, kTool, kCount };
constexpr WeaponSlot slot_of(WeaponCategory c) {
    return c >= WeaponCategory::kKnife ? WeaponSlot::kMelee : c >= WeaponCategory::kPistol ? WeaponSlot::kSidearm : WeaponSlot::kPrimary;
}
constexpr float kShowWithin = 0.45f;  // Pressing inspect again within so many seconds begins the show inspection.

struct Weapon {
    const char* id;
    const char* name;
    const char* kind;               // Below its name in a match.
    WeaponCategory category = WeaponCategory::kNone;  // Every weapon needs one, or weapons.cpp does not compile.
    constexpr WeaponSlot slot() const { return slot_of(category); }

    float damage = 0;               // Per pellet, up close.
    float far_damage = 0;           // At `far` and beyond.
    float near = 0, far = 0;        // Metres. Damage falls between the two.
    float range = 60;
    int pellets = 1;

    float shots_per_minute = 0;
    bool automatic = false;
    // Shots per minute with the selector on full auto. 0 for a weapon without one. It comes with single shots, and then
    // `shots_per_minute` is as fast as the trigger can be pulled. `automatic` stays false. See fires_on().
    float full_auto = 0;
    int magazine = 0;
    float reload = 0;               // Seconds. For one shell when `one_at_a_time`.
    float reload_empty = 0;         // The same with a magazine, because the weapon is cocked every time.
    // Loads shell by shell and can stop early to shoot. When empty, the first shell goes straight into the open
    // chamber and the pump closes on it: that takes `reload_empty`. The others go into the tube below.
    bool one_at_a_time = false;
    float reload_start = 0;         // Then added once, for bringing up the first shell for the tube.
    // The same three for somebody in a fight. See Actor::fight.
    float fast_reload = 0, fast_reload_empty = 0, fast_reload_start = 0;
    int fast_reloads = 2;           // How many of them it has. They only look and sound different. See Actor::reload_style.
    float draw = 0.4f;              // Seconds before it can be used after switching to it.
    float show = 0;                 // Seconds of the inspection in which it opens up. 0 if it has none. See kShowWithin.

    float hip_spread = 0;           // Half angle in degrees, standing still.
    float aimed_spread = 0;
    float moving_spread = 0;        // Added at full speed, from the hip.
    float air_spread = 4;
    float shot_spread = 0;          // Added by each shot, up to max_shot_spread.
    float max_shot_spread = 0;
    float aim_time = 0.16f;         // Seconds from hip to fully aimed.
    float aimed_view = 0.8f;        // Field of view is multiplied by this when aimed.

    float kick_up = 0;              // How far a usual shot throws the view up, in degrees.
    std::span<const float2> pattern = {};  // What each one does exactly. See kick().
    float settle = 9;               // How fast the view comes back down once it stops firing. Higher is quicker.

    float speed = 1;                // Multiplies running speed while held.
    float aimed_speed = 0.7f;
    float loudness = 1;             // How far others hear it, compared with a normal gun.

    float swing_reach = 0;          // Melee only.
    float swing_radius = 0;
    float swing_hits_after = 0;     // Seconds from pressing to the blow landing.
};

std::span<const Weapon> weapon_table();
int find_weapon(const char* id);    // -1 if there is none.

// Kick of one shot in degrees: up, then to the right. For an automatic weapon `n` counts the shots of this burst, and for
// any other the shots of this life, or every shot would throw it the same way.
float2 kick(const Weapon& weapon, int n);

// Where each pellet goes, as an offset in degrees. The same on every machine for the same seed.
float2 scatter(float spread_degrees, uint32_t seed, int pellet);

float damage_at(const Weapon& weapon, float distance);

struct Loadout {
    uint8_t weapon[kWeaponSlots] = {0, 4, 5};
    bool operator==(const Loadout&) const = default;
};
bool allowed(const Loadout& loadout);

// What the clips are called, by Actor::reload_style: a calm one, and up to three for a fight.
constexpr const char* kReloadClips[] = {"reload", "reload-fast", "reload-rush", "reload-race"};
constexpr int kReloadStyles = 4;

}  // namespace ph
