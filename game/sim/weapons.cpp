#include "sim/weapons.h"

#include <algorithm>
#include <cstring>
#include <iterator>

namespace ph {
namespace {

// How each weapon climbs, shot by shot: up, then to the right. Two things set the size. The free recoil of the real weapon,
// from the mass of bullet, powder and weapon: 2 J for the MP5, 4 J for the M4A1-S, 6.5 J for the AK-47, 31 J for the
// Desert Eagle and 39 J for the shotgun. And how far shooters let such weapons climb over a whole magazine: about 11 degrees
// for an AK-47 and half of that for the carbine, nearly all of it in the first ten shots. By then the arms push back as
// hard as the weapon does, and it wanders to the sides instead.
const float2 kMp5Pattern[] = {
    {0.30f, 0.00f}, {0.34f, 0.07f}, {0.40f, 0.11f}, {0.44f, -0.09f}, {0.44f, -0.18f}, {0.42f, -0.11f}, {0.38f, 0.13f}, {0.34f, 0.26f},
    {0.30f, 0.33f}, {0.26f, 0.31f}, {0.20f, 0.22f}, {0.16f, 0.04f}, {0.12f, -0.18f}, {0.10f, -0.33f}, {0.08f, -0.40f}, {0.06f, -0.37f},
    {0.05f, -0.31f}, {0.04f, -0.18f}, {0.04f, 0.04f}, {0.03f, 0.22f}, {0.02f, 0.31f}, {0.02f, 0.33f}, {0.00f, 0.26f}, {0.02f, 0.11f},
    {0.02f, -0.07f}, {0.00f, -0.18f}, {0.02f, -0.22f}, {-0.02f, -0.18f}, {0.00f, -0.04f}, {0.00f, 0.09f},
};
const float2 kM4Pattern[] = {
    {0.40f, 0.00f}, {0.50f, 0.06f}, {0.62f, -0.07f}, {0.70f, -0.11f}, {0.72f, -0.17f}, {0.66f, -0.28f}, {0.58f, -0.35f}, {0.52f, -0.35f},
    {0.48f, -0.25f}, {0.42f, -0.07f}, {0.18f, 0.14f}, {0.12f, 0.35f}, {0.08f, 0.49f}, {0.06f, 0.56f}, {0.05f, 0.49f}, {0.04f, 0.35f},
    {0.04f, 0.14f}, {0.02f, -0.07f}, {0.02f, -0.28f}, {0.02f, -0.35f}, {0.00f, -0.28f}, {0.00f, -0.14f}, {0.02f, 0.07f}, {0.00f, 0.21f},
    {0.00f, 0.21f},
};
// A rifle without a suppressor: it kicks harder than the M4A1-S, and has a step for every round of the magazine.
const float2 kRadianPattern[] = {
    {0.55f, 0.05f}, {0.64f, -0.08f}, {0.76f, 0.10f}, {0.84f, 0.16f}, {0.86f, -0.12f}, {0.80f, 0.22f}, {0.74f, 0.30f}, {0.66f, -0.20f},
    {0.60f, 0.38f}, {0.50f, 0.42f}, {0.34f, 0.30f}, {0.24f, 0.06f}, {0.18f, -0.22f}, {0.14f, -0.44f}, {0.12f, -0.60f}, {0.10f, -0.66f},
    {0.08f, -0.58f}, {0.08f, -0.40f}, {0.06f, -0.16f}, {0.05f, 0.12f}, {0.04f, 0.36f}, {0.04f, 0.52f}, {0.03f, 0.56f}, {0.03f, 0.44f},
    {0.02f, 0.22f}, {0.02f, -0.04f}, {0.02f, -0.28f}, {0.00f, -0.40f}, {0.02f, -0.36f}, {0.00f, -0.18f},
};
const float2 kAk47Pattern[] = {
    {0.75f, 0.05f}, {0.95f, -0.10f}, {1.15f, 0.10f}, {1.25f, 0.15f}, {1.20f, -0.05f}, {1.05f, 0.25f}, {0.95f, 0.40f}, {0.80f, 0.50f},
    {0.65f, 0.50f}, {0.50f, 0.40f}, {0.35f, 0.25f}, {0.30f, 0.00f}, {0.20f, -0.35f}, {0.15f, -0.65f}, {0.10f, -0.85f}, {0.05f, -0.95f},
    {0.05f, -0.90f}, {0.10f, -0.75f}, {0.10f, -0.50f}, {0.15f, -0.20f}, {0.10f, 0.15f}, {0.05f, 0.45f}, {0.00f, 0.70f}, {-0.05f, 0.80f},
    {0.00f, 0.75f}, {0.10f, 0.60f}, {0.10f, 0.35f}, {0.05f, 0.10f}, {-0.05f, -0.15f}, {0.00f, -0.20f},
};
// These two come back to rest between shots, or nearly so. Held in the right hand they twist to the right more than to the left.
const float2 kGlockPattern[] = {
    {1.20f, 0.10f}, {1.25f, -0.15f}, {1.30f, 0.30f}, {1.25f, 0.20f}, {1.15f, -0.25f}, {1.05f, -0.40f}, {0.95f, 0.05f}, {0.90f, 0.45f},
    {0.85f, 0.35f}, {0.80f, -0.10f}, {0.75f, -0.50f}, {0.70f, -0.30f}, {0.70f, 0.20f}, {0.65f, 0.45f}, {0.65f, 0.10f}, {0.60f, -0.35f},
    {0.60f, -0.20f}, {0.60f, 0.25f}, {0.60f, 0.15f},
};
const float2 kShotgunPattern[] = {{6.0f, 0.60f}, {5.7f, 0.25f}, {6.3f, 0.95f}, {6.0f, -0.10f}, {5.8f, 0.70f}, {6.2f, 0.35f}};
const float2 kDesertEaglePattern[] = {{5.2f, 0.40f}, {5.5f, -0.20f}, {4.9f, 0.70f}, {5.7f, 0.10f}, {5.2f, -0.50f}, {4.7f, 0.60f}, {5.4f, -0.10f}};

// Health runs from 50 (tiny) to 200 (large), so a tiny Prop falls to one or two rifle shots and a
// large one takes most of a second of steady hits.
constexpr Weapon kWeapons[] = {
    {.id = "mp5", .name = "MP5", .kind = "Compact SMG", .category = WeaponCategory::kSmg,
     .damage = 19, .far_damage = 12, .near = 12, .far = 30, .shots_per_minute = 780, .automatic = true, .magazine = 30,
     .reload = 2.15f, .reload_empty = 3.1f, .fast_reload = 1.5f, .fast_reload_empty = 2.2f, .draw = 0.35f, .show = 9.86f,
     .hip_spread = 1.3f, .aimed_spread = 0.45f, .moving_spread = 0.8f, .shot_spread = 0.12f, .max_shot_spread = 1.1f,
     .aim_time = 0.13f, .aimed_view = 0.86f, .kick_up = 0.38f, .pattern = kMp5Pattern, .settle = 9, .speed = 1.0f, .aimed_speed = 0.85f},
    {.id = "m4a1-s", .name = "M4A1-S", .kind = "Tactical carbine", .category = WeaponCategory::kRifle,
     .damage = 32, .far_damage = 27, .near = 25, .far = 50, .shots_per_minute = 600, .automatic = true, .magazine = 25,
     .reload = 2.0f, .reload_empty = 2.7f, .fast_reload = 1.4f, .fast_reload_empty = 1.9f, .draw = 0.45f, .show = 10.24f,
     .hip_spread = 1.8f, .aimed_spread = 0.12f, .moving_spread = 1.6f, .shot_spread = 0.16f, .max_shot_spread = 1.3f,
     .aim_time = 0.18f, .aimed_view = 0.72f, .kick_up = 0.56f, .pattern = kM4Pattern, .settle = 7.5f, .speed = 0.96f, .aimed_speed = 0.7f, .loudness = 0.55f},
    {.id = "ak-47", .name = "AK-47", .kind = "Tactical rifle", .category = WeaponCategory::kRifle,
     .damage = 38, .far_damage = 32, .near = 25, .far = 50, .shots_per_minute = 600, .automatic = true, .magazine = 30,
     .reload = 2.12f, .reload_empty = 2.9f, .fast_reload = 1.5f, .fast_reload_empty = 2.1f, .draw = 0.5f, .show = 10.32f,
     .hip_spread = 2.0f, .aimed_spread = 0.16f, .moving_spread = 1.9f, .shot_spread = 0.2f, .max_shot_spread = 1.7f,
     .aim_time = 0.2f, .aimed_view = 0.75f, .kick_up = 0.93f, .pattern = kAk47Pattern, .settle = 6.5f, .speed = 0.94f, .aimed_speed = 0.68f, .loudness = 1.2f},
    {.id = "remington-870", .name = "Remington 870", .kind = "Pump shotgun", .category = WeaponCategory::kShotgun,
     .damage = 14, .far_damage = 4, .near = 7, .far = 20, .range = 40, .pellets = 9, .shots_per_minute = 68, .magazine = 6,
     .reload = 0.55f, .reload_empty = 1.1f, .one_at_a_time = true, .reload_start = 0.35f, .fast_reload = 0.4f, .fast_reload_empty = 0.85f, .fast_reload_start = 0.25f, .draw = 0.5f, .show = 11.20f,
     .hip_spread = 3.6f, .aimed_spread = 2.8f, .moving_spread = 0.4f, .air_spread = 1.5f,
     .aim_time = 0.18f, .aimed_view = 0.88f, .kick_up = 6, .pattern = kShotgunPattern, .settle = 5, .speed = 0.95f, .aimed_speed = 0.75f, .loudness = 1.3f},
    {.id = "desert-eagle", .name = "Desert Eagle", .kind = "Sidearm", .category = WeaponCategory::kPistol,
     .damage = 52, .far_damage = 36, .near = 14, .far = 35, .shots_per_minute = 260, .magazine = 7,
     .reload = 1.6f, .reload_empty = 2.25f, .fast_reload = 1.1f, .fast_reload_empty = 1.6f, .draw = 0.28f, .show = 9.86f,
     .hip_spread = 0.9f, .aimed_spread = 0.2f, .moving_spread = 1.0f, .shot_spread = 0.9f, .max_shot_spread = 2.2f,
     .aim_time = 0.13f, .aimed_view = 0.84f, .kick_up = 5.2f, .pattern = kDesertEaglePattern, .settle = 5, .speed = 1.07f, .aimed_speed = 0.85f, .loudness = 1.1f},
    {.id = "karambit", .name = "Karambit", .kind = "Knife", .category = WeaponCategory::kMelee,
     .damage = 42, .far_damage = 42, .shots_per_minute = 125, .automatic = true, .draw = 0.25f, .show = 8.18f, .air_spread = 0,
     .speed = 1.14f, .loudness = 0.15f, .swing_reach = 1.7f, .swing_radius = 0.22f, .swing_hits_after = 0.1f},
    {.id = "mallet", .name = "Workshop mallet", .kind = "Inspection tool", .category = WeaponCategory::kMelee,
     .damage = 70, .far_damage = 70, .shots_per_minute = 75, .automatic = true, .draw = 0.35f, .show = 6.20f, .air_spread = 0,
     .speed = 1.12f, .loudness = 0.25f, .swing_reach = 1.8f, .swing_radius = 0.3f, .swing_hits_after = 0.2f},
    {.id = "glock-18", .name = "Glock-18", .kind = "Sidearm", .category = WeaponCategory::kPistol,
     .damage = 22, .far_damage = 14, .near = 12, .far = 28, .shots_per_minute = 400, .full_auto = 1200, .magazine = 19,
     .reload = 1.6f, .reload_empty = 2.25f, .fast_reload = 1.0f, .fast_reload_empty = 1.3f, .fast_reloads = 3, .draw = 0.28f, .show = 8.34f,
     .hip_spread = 1.0f, .aimed_spread = 0.3f, .moving_spread = 0.8f, .shot_spread = 0.3f, .max_shot_spread = 1.8f,
     .aim_time = 0.12f, .aimed_view = 0.86f, .kick_up = 1.2f, .pattern = kGlockPattern, .settle = 7, .speed = 1.09f, .aimed_speed = 0.88f, .loudness = 0.85f},
    // Added last, so that the numbers of the others stay. The same action as the M4A1-S with a 14.5 inch barrel
    // and no suppressor: louder and livelier, and the more precise one on single shots. A key turns its lever to full auto.
    {.id = "radian-model-1", .name = "Radian Model 1", .kind = "Tactical rifle", .category = WeaponCategory::kRifle,
     .damage = 32, .far_damage = 29, .near = 25, .far = 50, .shots_per_minute = 450, .full_auto = 700, .magazine = 30,
     .reload = 2.0f, .reload_empty = 2.7f, .fast_reload = 1.4f, .fast_reload_empty = 1.9f, .draw = 0.45f, .show = 10.24f,
     .hip_spread = 1.8f, .aimed_spread = 0.08f, .moving_spread = 1.6f, .shot_spread = 0.4f, .max_shot_spread = 3.2f,
     .aim_time = 0.18f, .aimed_view = 0.72f, .kick_up = 0.72f, .pattern = kRadianPattern, .settle = 7.5f, .speed = 0.95f, .aimed_speed = 0.69f, .loudness = 1.05f},
};

constexpr bool all_sorted() {
    for (const Weapon& w : kWeapons)
        if (w.category == WeaponCategory::kNone || w.category >= WeaponCategory::kCount) return false;
    return true;
}
static_assert(all_sorted(), "A weapon has no .category. The Loadout lists every weapon under one.");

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
    const int shots = int(w.pattern.size());
    if (!shots) return {};
    // Past the end of a magazine it goes on as it did at the end. A weapon that fires once for each press goes round.
    const int tail = w.automatic ? std::min(shots, 8) : shots;
    return w.pattern[size_t(n < shots ? n : shots - tail + (n - shots) % tail)];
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
        if (loadout.weapon[slot] >= std::size(kWeapons) || int(kWeapons[loadout.weapon[slot]].slot()) != slot) return false;
    return true;
}

}  // namespace ph
