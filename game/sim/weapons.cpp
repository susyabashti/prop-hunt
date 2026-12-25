#include "sim/weapons.h"

#include <cstring>
#include <iterator>

namespace ph {
namespace {

// Health runs from 50 (tiny) to 200 (large), so a tiny Prop falls to one or two rifle shots and a
// large one takes most of a second of steady hits.
const Weapon kWeapons[] = {
    {.id = "mp5", .name = "MP5", .kind = "Compact SMG", .slot = WeaponSlot::kPrimary,
     .damage = 19, .far_damage = 12, .near = 12, .far = 30, .shots_per_minute = 780, .automatic = true, .magazine = 30,
     .reload = 1.9f, .reload_empty = 2.6f, .draw = 0.35f,
     .hip_spread = 1.3f, .aimed_spread = 0.45f, .moving_spread = 0.8f, .shot_spread = 0.12f, .max_shot_spread = 1.1f,
     .aim_time = 0.13f, .aimed_view = 0.86f, .kick_up = 0.42f, .kick_side = 0.22f, .settle = 11, .speed = 1.0f, .aimed_speed = 0.85f},
    {.id = "m4a1-s", .name = "M4A1-S", .kind = "Tactical carbine", .slot = WeaponSlot::kPrimary,
     .damage = 32, .far_damage = 27, .near = 25, .far = 50, .shots_per_minute = 600, .automatic = true, .magazine = 25,
     .reload = 2.3f, .reload_empty = 2.8f, .draw = 0.45f,
     .hip_spread = 1.8f, .aimed_spread = 0.12f, .moving_spread = 1.6f, .shot_spread = 0.16f, .max_shot_spread = 1.3f,
     .aim_time = 0.18f, .aimed_view = 0.72f, .kick_up = 0.62f, .kick_side = 0.26f, .settle = 10, .speed = 0.96f, .aimed_speed = 0.7f, .loudness = 0.55f},
    {.id = "ak-47", .name = "AK-47", .kind = "Tactical rifle", .slot = WeaponSlot::kPrimary,
     .damage = 38, .far_damage = 32, .near = 25, .far = 50, .shots_per_minute = 600, .automatic = true, .magazine = 30,
     .reload = 2.4f, .reload_empty = 2.9f, .draw = 0.5f,
     .hip_spread = 2.0f, .aimed_spread = 0.16f, .moving_spread = 1.9f, .shot_spread = 0.2f, .max_shot_spread = 1.7f,
     .aim_time = 0.2f, .aimed_view = 0.75f, .kick_up = 0.9f, .kick_side = 0.42f, .settle = 9, .speed = 0.94f, .aimed_speed = 0.68f, .loudness = 1.2f},
    {.id = "remington-870", .name = "Remington 870", .kind = "Pump shotgun", .slot = WeaponSlot::kPrimary,
     .damage = 14, .far_damage = 4, .near = 7, .far = 20, .range = 40, .pellets = 9, .shots_per_minute = 68, .magazine = 6,
     .reload = 0.48f, .reload_empty = 0.48f, .one_at_a_time = true, .reload_start = 0.35f, .draw = 0.5f,
     .hip_spread = 3.6f, .aimed_spread = 2.8f, .moving_spread = 0.4f, .air_spread = 1.5f,
     .aim_time = 0.18f, .aimed_view = 0.88f, .kick_up = 3.6f, .kick_side = 0.7f, .settle = 7, .speed = 0.95f, .aimed_speed = 0.75f, .loudness = 1.3f},
    {.id = "desert-eagle", .name = "Desert Eagle", .kind = "Sidearm", .slot = WeaponSlot::kSidearm,
     .damage = 52, .far_damage = 36, .near = 14, .far = 35, .shots_per_minute = 260, .magazine = 7,
     .reload = 1.7f, .reload_empty = 2.0f, .draw = 0.28f,
     .hip_spread = 0.9f, .aimed_spread = 0.2f, .moving_spread = 1.0f, .shot_spread = 0.9f, .max_shot_spread = 2.2f,
     .aim_time = 0.13f, .aimed_view = 0.84f, .kick_up = 2.4f, .kick_side = 0.5f, .settle = 8, .speed = 1.07f, .aimed_speed = 0.85f, .loudness = 1.1f},
    {.id = "karambit", .name = "Karambit", .kind = "Knife", .slot = WeaponSlot::kMelee,
     .damage = 42, .far_damage = 42, .shots_per_minute = 125, .automatic = true, .draw = 0.25f, .air_spread = 0,
     .speed = 1.14f, .loudness = 0.15f, .swing_reach = 1.7f, .swing_radius = 0.22f, .swing_hits_after = 0.1f},
    {.id = "mallet", .name = "Workshop mallet", .kind = "Inspection tool", .slot = WeaponSlot::kMelee,
     .damage = 70, .far_damage = 70, .shots_per_minute = 75, .automatic = true, .draw = 0.35f, .air_spread = 0,
     .speed = 1.12f, .loudness = 0.25f, .swing_reach = 1.8f, .swing_radius = 0.3f, .swing_hits_after = 0.2f},
};

uint32_t scramble(uint32_t v) {
    v ^= v >> 16;
    v *= 0x7feb352du;
    v ^= v >> 15;
    v *= 0x846ca68bu;
    return v ^ (v >> 16);
}

}  // namespace

std::span<const Weapon> weapon_table() { return kWeapons; }

int find_weapon(const char* id) {
    for (size_t i = 0; i < std::size(kWeapons); ++i)
        if (!std::strcmp(kWeapons[i].id, id)) return int(i);
    return -1;
}

float2 kick(const Weapon& w, int n) {
    // Straight up at first, then drifting right and left. Learnable, like the games it borrows from.
    static const float up[] = {1.0f, 1.15f, 1.2f, 1.1f, 0.95f, 0.8f, 0.65f, 0.5f, 0.45f, 0.4f};
    static const float side[] = {0, 0.25f, -0.2f, 0.5f, 0.9f, 1.0f, 0.6f, -0.2f, -0.9f, -1.1f, -0.9f, -0.3f, 0.5f, 1.0f, 0.8f, 0.1f};
    const int last_up = int(std::size(up)) - 1, tail = 8;
    const int s = n < int(std::size(side)) ? n : int(std::size(side)) - tail + (n - int(std::size(side))) % tail;
    return {w.kick_up * up[n < last_up ? n : last_up], w.kick_side * side[s]};
}

float2 scatter(float spread_degrees, uint32_t seed, int pellet) {
    const uint32_t a = scramble(seed * 0x9E3779B9u + uint32_t(pellet) * 0x85EBCA6Bu + 1), b = scramble(a + 0x6C62272Eu);
    const float radius = spread_degrees * sqrt(float(a >> 8) / 16777216.f), angle = 2 * kPi * float(b >> 8) / 16777216.f;
    return {radius * cos(angle), radius * sin(angle)};
}

float damage_at(const Weapon& w, float distance) {
    if (w.far <= w.near) return w.damage;
    return mix(w.damage, w.far_damage, saturate((distance - w.near) / (w.far - w.near)));
}

bool allowed(const Loadout& loadout) {
    for (int slot = 0; slot < kWeaponSlots; ++slot)
        if (loadout.weapon[slot] >= std::size(kWeapons) || int(kWeapons[loadout.weapon[slot]].slot) != slot) return false;
    return true;
}

}  // namespace ph
