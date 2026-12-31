#include "audio/match_sounds.h"

#include <algorithm>
#include <cstring>
#include <iterator>

#include "sim/prop_looks.h"
#include "sim/slide.h"

namespace ph {

// When each part of a weapon lands while it reloads or opens up, in seconds from the start, the same as in the weapon's
// animations (art/weapons).
struct Handling {
    const char* part;                // Of this weapon. The parts in kHands sound the same for every weapon.
    float at;
    float strength = 1;
};
struct Reloading {
    std::vector<Handling> loaded, empty;
    std::vector<Handling> next = {}; // Each shell after the first.
};
struct Sounding {
    const char* folder;
    Reloading reload[4];             // Calm, and the fast ones: Actor::reload_style. Few weapons have the last one.
    std::vector<Handling> show = {}; // While it opens up for a look inside.
    bool pump = false, hull = false, melee = false;
};

namespace {

constexpr std::string_view kHands[] = {"pouch", "grab", "shoulder", "slap", "hurry"};
constexpr float kHurried = 2;        // Decibels. In a fight everything is done harder.
constexpr int kInMenus = 99;         // Who the sounds in the menus belong to, see How::owner. Players have 1 to 33.

const Sounding& sounding(int weapon) {
    static const std::vector<Sounding> all = [] {
        std::vector<Sounding> v;
        const auto add = [](std::vector<Handling>& to, std::initializer_list<Handling> more) { to.insert(to.end(), more); };
        for (const Weapon& w : weapon_table()) {
            const std::string_view id = w.id;
            Sounding s{w.id};
            Reloading &calm = s.reload[0], &fast = s.reload[1], &rush = s.reload[2];
            // These two open up alike: the same rifle in other clothes.
            if (id == "m4a1-s" || id == "radian-model-1") {
                s.show = {{"hurry", 0.06f}, {"hurry", 1.42f}, {"grab", 1.79f}, {"slap", 1.79f, 0.6f}, {"bolt-back", 2.00f}, {"bolt-home", 2.75f}, {"grab", 3.04f}, {"slap", 3.04f, 0.6f}, {"slap", 3.24f}, {"hurry", 3.44f, 0.7f}, {"pin-out", 3.92f}, {"grab", 4.28f, 0.8f}, {"hurry", 4.50f}, {"hinge-open", 4.60f}, {"hurry", 5.46f, 0.8f}, {"hurry", 6.36f, 0.8f}, {"grab", 6.87f}, {"slap", 6.87f, 0.6f}, {"bolt-back", 7.10f}, {"bolt-home", 7.80f}, {"grab", 8.18f, 0.8f}, {"hurry", 8.24f}, {"hinge-shut", 8.38f}, {"slap", 8.38f, 0.8f}, {"pin-in", 8.80f}, {"grab", 9.11f}, {"grab", 9.38f}, {"slap", 9.38f, 0.6f}, {"hurry", 9.34f, 0.8f}, {"shoulder", 9.54f}};
            }
            if (id == "mp5") {
                calm.loaded = {{"magazine-release", 0.46f}, {"magazine-out", 0.595f}, {"pouch", 0.875f, 0.5f}, {"magazine-hook", 1.24f, 0.6f}, {"magazine-in", 1.37f}, {"magazine-tug", 1.50f}, {"grab", 1.95f}, {"shoulder", 2.005f, 0.5f}};
                // The handle is locked back before the magazine goes, and slapped down after.
                calm.empty = {{"bolt-back", 0.47f}, {"bolt-lock", 0.555f}, {"magazine-release", 1.025f}, {"magazine-out", 1.15f}, {"pouch", 1.43f, 0.5f}, {"magazine-hook", 1.785f, 0.6f}, {"magazine-in", 1.91f}, {"magazine-tug", 2.04f}, {"bolt-run", 2.495f}, {"grab", 2.93f}, {"shoulder", 2.995f, 0.5f}};
                // The new magazine strikes the paddle and the old one drops.
                fast.loaded = {{"hurry", 0.02f, 0.7f}, {"pouch", 0.29f, 0.5f}, {"magazine-knock", 0.485f}, {"magazine-hook", 0.74f, 0.6f}, {"magazine-in", 0.84f}, {"slap", 0.84f, 0.6f}, {"grab", 1.32f}, {"shoulder", 1.37f, 0.5f}};
                fast.empty = {{"hurry", 0.02f, 0.7f}, {"bolt-back", 0.29f}, {"bolt-lock", 0.35f}, {"pouch", 0.59f, 0.5f}, {"magazine-knock", 0.785f}, {"magazine-hook", 1.04f, 0.6f}, {"magazine-in", 1.14f}, {"slap", 1.14f, 0.6f},
                              {"bolt-run", 1.59f}, {"grab", 1.98f}, {"shoulder", 2.03f, 0.5f}};
                rush.loaded = {{"hurry", 0.025f, 0.7f}, {"magazine-release", 0.215f}, {"magazine-out", 0.295f}, {"hurry", 0.365f}, {"pouch", 0.59f, 0.5f}, {"magazine-hook", 0.865f, 0.6f}, {"magazine-in", 0.965f}, {"slap", 0.965f}, {"grab", 1.295f}, {"shoulder", 1.35f, 0.5f}};
                rush.empty = {{"hurry", 0.02f, 0.7f}, {"magazine-release", 0.205f}, {"magazine-out", 0.285f}, {"hurry", 0.35f}, {"pouch", 0.57f, 0.5f}, {"magazine-hook", 0.84f, 0.6f}, {"magazine-in", 0.935f}, {"slap", 0.935f}, {"bolt-back", 1.49f}, {"bolt-home", 1.60f}, {"grab", 1.96f}, {"shoulder", 2.015f, 0.5f}};
                s.show = {{"hurry", 0.06f}, {"grab", 0.34f}, {"magazine-release", 0.40f}, {"magazine-out", 0.48f}, {"pouch", 0.84f}, {"grab", 1.18f}, {"bolt-back", 1.30f}, {"bolt-home", 1.48f}, {"grab", 1.92f}, {"pin-out", 2.01f}, {"grab", 2.36f}, {"stock-off", 2.45f}, {"slap", 2.45f}, {"hurry", 2.96f}, {"grab", 3.37f}, {"bolt-back", 3.50f}, {"carrier-out", 3.70f}, {"grab", 3.84f}, {"spring-out", 3.98f}, {"hurry", 4.42f}, {"hurry", 4.84f}, {"carrier-in", 5.28f}, {"slap", 5.88f}, {"bolt-home", 5.98f}, {"hurry", 6.10f}, {"stock-on", 6.66f}, {"slap", 6.66f}, {"pin-in", 6.76f}, {"pouch", 7.10f}, {"magazine-hook", 7.56f}, {"magazine-in", 7.68f}, {"magazine-tug", 7.80f}, {"grab", 8.08f}, {"bolt-back", 8.18f}, {"bolt-lock", 8.28f}, {"bolt-slap", 8.64f}, {"slap", 8.64f}, {"bolt-home", 8.74f}, {"hurry", 9.16f}, {"shoulder", 9.36f}};
            } else if (id == "m4a1-s") {
                calm.loaded = {{"magazine-release", 0.305f}, {"magazine-out", 0.425f}, {"pouch", 0.63f, 0.5f}, {"magazine-hook", 1.02f, 0.6f}, {"magazine-in", 1.175f}, {"magazine-tug", 1.34f}, {"grab", 1.765f}, {"shoulder", 1.83f, 0.5f}};
                // The bolt stands open. The palm strikes the catch and it runs home.
                calm.empty = {{"magazine-release", 0.62f}, {"magazine-out", 0.73f}, {"pouch", 0.935f, 0.5f}, {"magazine-hook", 1.305f, 0.6f}, {"magazine-in", 1.45f}, {"magazine-tug", 1.605f}, {"bolt-run", 2.095f}, {"grab", 2.53f}, {"shoulder", 2.605f, 0.5f}};
                fast.loaded = {{"hurry", 0.075f}, {"magazine-release", 0.185f}, {"magazine-out", 0.27f}, {"pouch", 0.475f, 0.5f}, {"magazine-hook", 0.705f, 0.6f}, {"magazine-in", 0.79f}, {"slap", 0.79f}, {"grab", 1.18f}, {"shoulder", 1.24f, 0.5f}};
                fast.empty = {{"hurry", 0.07f}, {"magazine-release", 0.175f}, {"magazine-out", 0.255f}, {"pouch", 0.46f, 0.5f}, {"magazine-hook", 0.685f, 0.6f}, {"magazine-in", 0.765f}, {"slap", 0.765f}, {"bolt-run", 1.18f}, {"grab", 1.695f}, {"shoulder", 1.74f, 0.5f}};
                rush.loaded = {{"hurry", 0.025f, 0.7f}, {"magazine-release", 0.22f}, {"magazine-out", 0.315f}, {"hurry", 0.385f}, {"pouch", 0.60f, 0.5f}, {"magazine-hook", 0.82f, 0.6f}, {"magazine-in", 0.90f}, {"slap", 0.90f}, {"grab", 1.19f}, {"shoulder", 1.25f, 0.5f}};
                rush.empty = {{"hurry", 0.02f, 0.7f}, {"magazine-release", 0.21f}, {"magazine-out", 0.30f}, {"hurry", 0.37f}, {"pouch", 0.58f, 0.5f}, {"magazine-hook", 0.795f, 0.6f}, {"magazine-in", 0.875f}, {"slap", 0.875f}, {"bolt-run", 1.20f}, {"grab", 1.70f}, {"shoulder", 1.745f, 0.5f}};
            } else if (id == "radian-model-1") {
                calm.loaded = {{"magazine-release", 0.305f}, {"magazine-out", 0.425f}, {"pouch", 0.63f, 0.5f}, {"magazine-hook", 1.02f, 0.6f}, {"magazine-in", 1.175f}, {"magazine-tug", 1.34f}, {"grab", 1.765f}, {"shoulder", 1.83f, 0.5f}};
                // The bolt stands open. The palm strikes the catch and it runs home.
                calm.empty = {{"magazine-release", 0.62f}, {"magazine-out", 0.73f}, {"pouch", 0.935f, 0.5f}, {"magazine-hook", 1.305f, 0.6f}, {"magazine-in", 1.45f}, {"magazine-tug", 1.605f}, {"bolt-run", 2.095f}, {"grab", 2.53f}, {"shoulder", 2.605f, 0.5f}};
                fast.loaded = fast.empty = {{"hurry", 0.06f}, {"magazine-release", 0.15f}, {"magazine-out", 0.22f}, {"pouch", 0.555f, 0.5f}, {"magazine-hook", 0.83f, 0.6f}, {"magazine-in", 0.90f}, {"slap", 0.90f}};
                rush.loaded = rush.empty = {{"hurry", 0.02f, 0.7f}, {"magazine-release", 0.19f}, {"magazine-out", 0.27f}, {"hurry", 0.33f}, {"pouch", 0.625f, 0.5f}, {"magazine-hook", 0.90f, 0.6f}, {"magazine-in", 0.97f}, {"slap", 0.97f}};
                for (Reloading* quick : {&fast, &rush}) {
                    add(quick->loaded, {{"grab", 1.22f}, {"shoulder", 1.27f, 0.5f}});
                    add(quick->empty, {{"bolt-run", 1.26f}, {"grab", 1.72f}, {"shoulder", 1.76f, 0.5f}});
                }
            } else if (id == "ak-47") {
                calm.loaded = {{"magazine-release", 0.405f}, {"magazine-out", 0.525f}, {"pouch", 0.90f, 0.5f}, {"magazine-hook", 1.26f}, {"magazine-in", 1.475f}, {"grab", 1.905f}, {"shoulder", 1.965f, 0.5f}};
                calm.empty = {{"magazine-release", 0.385f}, {"magazine-out", 0.50f}, {"pouch", 0.86f, 0.5f}, {"magazine-hook", 1.215f}, {"magazine-in", 1.415f}, {"bolt-back", 2.13f}, {"bolt-home", 2.25f}, {"grab", 2.74f}, {"shoulder", 2.81f, 0.5f}};
                // The new magazine knocks the old one out.
                fast.loaded = fast.empty = {{"hurry", 0.04f, 0.7f}, {"pouch", 0.38f, 0.5f}, {"magazine-knock", 0.625f}, {"magazine-hook", 0.86f}, {"magazine-in", 1.01f}, {"slap", 1.01f, 0.6f}};
                add(fast.loaded, {{"grab", 1.32f}, {"shoulder", 1.37f, 0.5f}});
                add(fast.empty, {{"hurry", 1.12f}, {"bolt-back", 1.48f}, {"bolt-home", 1.59f}, {"grab", 1.92f}, {"shoulder", 1.98f, 0.5f}});
                rush.loaded = {{"hurry", 0.05f, 0.7f}, {"magazine-release", 0.265f}, {"magazine-out", 0.36f}, {"hurry", 0.42f}, {"pouch", 0.645f, 0.5f}, {"magazine-hook", 0.855f}, {"magazine-in", 1.00f}, {"slap", 1.00f, 0.6f}, {"grab", 1.285f}, {"shoulder", 1.345f, 0.5f}};
                rush.empty = {{"hurry", 0.045f, 0.7f}, {"magazine-release", 0.25f}, {"magazine-out", 0.34f}, {"hurry", 0.395f}, {"pouch", 0.62f, 0.5f}, {"magazine-hook", 0.825f}, {"magazine-in", 0.96f}, {"slap", 0.96f, 0.6f}, {"bolt-back", 1.41f}, {"bolt-home", 1.525f}, {"grab", 1.695f, 0.6f}, {"grab", 1.92f}, {"shoulder", 1.965f, 0.5f}};
                s.show = {{"hurry", 0.06f}, {"grab", 0.34f}, {"magazine-release", 0.40f}, {"magazine-out", 0.50f}, {"pouch", 0.84f}, {"hurry", 0.90f}, {"grab", 1.38f}, {"slap", 1.38f}, {"bolt-back", 1.48f}, {"bolt-home", 1.85f}, {"hurry", 1.98f}, {"hurry", 2.32f}, {"catch", 2.65f}, {"slap", 2.65f}, {"cover-off", 2.84f}, {"grab", 2.84f}, {"grab", 3.40f}, {"spring-out", 3.52f}, {"hurry", 4.00f}, {"grab", 4.20f}, {"slap", 4.20f}, {"carrier-out", 4.32f}, {"hurry", 4.64f}, {"hurry", 5.66f}, {"carrier-in", 5.92f}, {"bolt-home", 6.18f}, {"grab", 6.50f}, {"spring-in", 6.88f}, {"grab", 7.22f}, {"cover-on", 7.62f}, {"slap", 7.62f}, {"pouch", 7.82f}, {"hurry", 7.96f}, {"magazine-hook", 8.28f}, {"magazine-in", 8.41f}, {"slap", 8.41f}, {"grab", 8.94f}, {"bolt-back", 9.06f}, {"bolt-home", 9.24f}, {"grab", 9.60f}, {"hurry", 9.62f}, {"shoulder", 9.82f}};
            } else if (id == "remington-870") {
                // Shell after shell through the opening below. An empty one gets its first shell through the open side.
                const float start = w.reload_start;
                calm.next = {{"shell-port", 0.24f}, {"shell-in", 0.37f}};
                calm.loaded = {{"pouch", 0.33f, 0.5f}, {"shell-port", start + 0.24f}, {"shell-in", start + 0.37f}};
                calm.empty = {{"pump-back", 0.17f}, {"pouch", 0.46f, 0.5f}, {"shell-chamber", 0.82f}, {"pump-home", 1.08f}};
                const float soon = w.fast_reload_start;
                fast.next = {{"shell-port", 0.175f}, {"shell-in", 0.269f}};
                fast.loaded = {{"hurry", 0.02f, 0.7f}, {"pouch", 0.236f, 0.5f}, {"shell-port", soon + 0.175f}, {"shell-in", soon + 0.269f}};
                rush.next = fast.next, rush.loaded = fast.loaded;
                fast.empty = {{"pump-back", 0.12f}, {"hurry", 0.14f}, {"pouch", 0.27f, 0.5f}, {"shell-chamber", 0.565f}, {"pump-home", 0.84f}};
                rush.empty = {{"pump-back", 0.131f}, {"hurry", 0.15f}, {"pouch", 0.355f, 0.5f}, {"shell-chamber", 0.634f}, {"pump-home", 0.835f}};
                s.show = {{"hurry", 0.06f}, {"pump-back", 0.67f}, {"shell-port", 0.72f}, {"hurry", 1.16f}, {"grab", 1.64f}, {"cap-off", 1.68f}, {"pouch", 2.32f}, {"grab", 2.74f}, {"barrel-off", 2.88f}, {"hurry", 3.18f}, {"hurry", 3.64f}, {"hurry", 3.94f}, {"hurry", 4.30f}, {"latch", 4.66f}, {"grab", 4.70f}, {"action-off", 4.92f}, {"hurry", 5.44f}, {"hurry", 5.74f}, {"action-on", 6.70f}, {"pump-back", 6.96f}, {"grab", 7.26f}, {"barrel-on", 7.72f}, {"pouch", 7.88f}, {"cap-on", 8.18f}, {"pouch", 8.94f}, {"shell-chamber", 9.72f}, {"pump-home", 10.22f}, {"slap", 10.22f}, {"shoulder", 10.70f}};
                s.pump = s.hull = true;
            } else if (id == "glock-18") {
                calm.loaded = {{"magazine-release", 0.235f}, {"magazine-out", 0.345f}, {"pouch", 0.51f, 0.5f}, {"magazine-hook", 0.82f, 0.6f}, {"magazine-in", 0.95f}, {"grab", 1.385f}};
                // The slide stands open. The thumb presses the catch and it runs home.
                calm.empty = {{"magazine-release", 0.225f}, {"magazine-out", 0.325f}, {"pouch", 0.49f, 0.5f}, {"magazine-hook", 0.795f, 0.6f}, {"magazine-in", 0.915f}, {"grab", 1.465f}, {"slide-run", 1.67f}};
                // Up beside the face, and a flick of the wrist throws the magazine out. Then it is punched forward again.
                fast.loaded = {{"hurry", 0.02f}, {"magazine-release", 0.165f, 0.6f}, {"hurry", 0.17f, 1.3f}, {"magazine-out", 0.185f}, {"pouch", 0.35f, 0.5f}, {"magazine-hook", 0.465f, 0.5f}, {"magazine-slam", 0.54f}};
                fast.empty = fast.loaded;
                add(fast.loaded, {{"grab", 0.76f}, {"hurry", 0.80f}});
                add(fast.empty, {{"slide-run", 0.62f}, {"hurry", 0.78f}, {"grab", 0.90f}});
                // The soldier's: the heel of the hand drives it in, and an open slide is ripped back over the top.
                rush.loaded = {{"hurry", 0.03f}, {"magazine-release", 0.11f, 0.6f}, {"magazine-out", 0.17f}, {"pouch", 0.30f, 0.5f}, {"magazine-hook", 0.495f, 0.5f}, {"magazine-slam", 0.57f}, {"slap", 0.57f}};
                rush.empty = rush.loaded;
                add(rush.loaded, {{"grab", 0.80f}});
                add(rush.empty, {{"hurry", 0.70f}, {"slap", 0.87f, 0.7f}, {"slide-back", 0.96f, 0.8f}, {"slide-home", 1.015f}, {"grab", 1.26f}});
                // The competitor's: nothing swings, one thing right after the other.
                Reloading& race = s.reload[3];
                race.loaded = {{"magazine-release", 0.09f, 0.6f}, {"magazine-out", 0.14f}, {"hurry", 0.16f, 0.7f}, {"pouch", 0.29f, 0.5f}, {"magazine-hook", 0.405f, 0.5f}, {"magazine-slam", 0.48f}, {"grab", 0.70f}};
                race.empty = race.loaded;
                add(race.empty, {{"slide-run", 0.74f}});
                s.show = {{"hurry", 0.06f}, {"magazine-release", 0.29f}, {"magazine-out", 0.46f}, {"grab", 0.51f}, {"pouch", 0.84f, 0.5f}, {"grab", 1.06f}, {"slide-back", 1.18f}, {"lock-up", 1.37f},
                          {"hurry", 1.64f, 0.7f}, {"slide-run", 2.50f}, {"hurry", 2.66f, 0.7f}, {"dry", 2.90f}, {"grab", 3.14f, 0.8f}, {"lock-down", 3.32f}, {"grab", 3.62f}, {"slide-off", 3.80f},
                          {"hurry", 4.32f, 0.6f}, {"hurry", 4.62f, 0.7f}, {"hurry", 5.14f, 0.6f}, {"slide-on", 5.64f}, {"slide-back", 5.76f}, {"slide-home", 5.90f}, {"pouch", 6.10f, 0.5f}, {"magazine-hook", 6.56f, 0.8f},
                          {"magazine-in", 6.68f}, {"grab", 7.02f, 0.8f}, {"slide-back", 7.16f}, {"slide-home", 7.39f}, {"hurry", 7.64f, 0.8f}, {"shoulder", 7.84f}};
            } else if (id == "desert-eagle") {
                calm.loaded = {{"magazine-release", 0.235f}, {"magazine-out", 0.345f}, {"pouch", 0.51f, 0.5f}, {"magazine-hook", 0.82f, 0.6f}, {"magazine-in", 0.95f}, {"grab", 1.385f}};
                // The slide stands open. The thumb presses the catch and it runs home.
                calm.empty = {{"magazine-release", 0.225f}, {"magazine-out", 0.325f}, {"pouch", 0.49f, 0.5f}, {"magazine-hook", 0.795f, 0.6f}, {"magazine-in", 0.915f}, {"grab", 1.465f}, {"slide-run", 1.67f}};
                fast.loaded = rush.loaded = {{"hurry", 0.045f}, {"magazine-release", 0.09f}, {"magazine-out", 0.16f}, {"pouch", 0.345f, 0.4f}, {"magazine-hook", 0.52f, 0.5f}, {"magazine-in", 0.615f}, {"slap", 0.615f}, {"grab", 0.895f}};
                fast.empty = {{"hurry", 0.045f}, {"magazine-release", 0.09f}, {"magazine-out", 0.155f}, {"pouch", 0.335f, 0.4f}, {"magazine-hook", 0.51f, 0.5f}, {"magazine-in", 0.595f}, {"slap", 0.595f}, {"grab", 0.95f}, {"slide-run", 1.085f}};
                // The other fast one takes the open slide over the top, so it only comes back a little.
                rush.empty = {{"hurry", 0.045f}, {"magazine-release", 0.09f}, {"magazine-out", 0.155f}, {"pouch", 0.335f, 0.4f}, {"magazine-hook", 0.51f, 0.5f}, {"magazine-in", 0.595f}, {"slap", 0.595f}, {"slide-back", 1.035f, 0.5f}, {"slide-home", 1.08f}, {"grab", 1.425f}};
                s.show = {{"hurry", 0.06f}, {"magazine-release", 0.29f}, {"magazine-out", 0.46f}, {"grab", 0.51f}, {"pouch", 0.84f}, {"grab", 1.08f}, {"slide-back", 1.20f}, {"slide-home", 1.43f}, {"grab", 1.82f}, {"lock-turn", 1.98f}, {"grab", 2.44f}, {"barrel-off", 2.66f}, {"hurry", 3.08f}, {"hurry", 3.56f}, {"hurry", 3.84f}, {"grab", 4.14f}, {"slide-off", 4.30f}, {"hurry", 4.94f}, {"hurry", 5.26f}, {"slide-on", 6.09f}, {"grab", 6.40f}, {"barrel-on", 6.80f}, {"slap", 6.82f}, {"grab", 7.34f}, {"lock-turn", 7.48f}, {"slap", 7.56f}, {"pouch", 7.70f}, {"magazine-hook", 8.16f}, {"magazine-in", 8.28f}, {"grab", 8.62f}, {"slide-back", 8.76f}, {"slide-home", 8.91f}, {"hurry", 9.16f}, {"shoulder", 9.36f}};
            } else if (id == "mallet") {
                s.show = {{"hurry", 0.06f}, {"grab", 0.34f}, {"hurry", 0.76f}, {"grab", 0.94f}, {"hurry", 1.18f}, {"thwack", 1.44f, 0.7f}, {"thwack", 1.85f}, {"grab", 2.34f},
                          {"creak", 2.51f}, {"creak", 2.69f}, {"hurry", 2.98f}, {"spin", 3.60f}, {"catch", 4.18f}, {"swing", 4.58f}, {"grab", 4.80f, 0.7f},
                          {"swing", 5.07f}, {"grab", 5.29f, 0.7f}, {"shoulder", 6.00f, 0.3f}};
            } else if (id == "karambit") {
                s.show = {{"hurry", 0.06f}, {"grab", 0.34f}, {"hurry", 0.82f}, {"grab", 1.04f}, {"wipe", 1.30f}, {"hurry", 1.82f}, {"hurry", 2.10f}, {"spin", 2.40f}, {"catch", 2.87f},
                          {"spin", 3.38f}, {"spin", 3.80f}, {"catch", 4.29f}, {"swing", 4.74f, 0.5f}, {"catch", 5.02f}, {"swing", 5.48f}, {"grab", 5.56f, 0.7f},
                          {"swing", 5.94f}, {"grab", 6.02f, 0.7f}, {"hurry", 6.46f}, {"grab", 6.80f}, {"catch", 7.54f}, {"shoulder", 7.92f, 0.3f}};
            }
            s.melee = w.slot() == WeaponSlot::kMelee;
            v.push_back(std::move(s));
        }
        return v;
    }();
    return all[size_t(clamp(float(weapon), 0, float(all.size() - 1)))];
}

const char* material_name(Material m) {
    static const char* const names[] = {"stone", "wood", "metal", "ceramic", "glass", "fabric", "rubber", "plaster", "water", "snow", "ice", "flesh"};
    return names[size_t(m) % std::size(names)];
}

// Seven kinds of ground are enough for steps.
const char* ground_name(Material m) {
    switch (m) {
        case Material::kWood: return "wood";
        case Material::kMetal: return "metal";
        case Material::kFabric:
        case Material::kRubber: return "soft";
        case Material::kWater: return "water";
        case Material::kSnow: return "snow";
        case Material::kIce: return "ice";
        default: return "stone";
    }
}

const char* size_name(int tier) { return tier == 1 ? "large" : tier == 2 ? "medium" : "tiny"; }

float to_db(float share) { return 20 * std::log10(max(share, 0.001f)); }

// Calls play(id, how) for each thing that the hands do.
template <class Play>
void each_of(const Sounding& w, std::span<const Handling> moves, float louder, float pace, int owner, const Play& play) {
    for (const Handling& h : moves) {
        const bool any = std::ranges::find(kHands, h.part) != std::end(kHands);
        const float side = std::string_view(h.part).starts_with("magazine") ? -0.12f : 0.08f;
        play(any ? std::string("weapons/") + h.part : std::string("weapons/") + w.folder + "/" + h.part, How{.db = to_db(h.strength) + louder, .after = h.at * pace, .owner = owner, .side = side});
    }
}
// The same for the usual inspection.
template <class Play>
void turn_over(const Sounding& w, int owner, const Play& play) {
    if (w.melee) return play(std::string("weapons/") + w.folder + "/spin", How{.after = 0.25f, .owner = owner});
    for (const float after : {0.3f, 1.7f}) play("weapons/turn-over", How{.after = after, .owner = owner});
}

constexpr float kHushFor = 1.6f;     // Seconds after the last whistle begins.
constexpr float kHush = 0.56f;       // 5 dB. The spec asks for 4 to 6.
constexpr float kChaseReach = 25;    // Metres.
constexpr int kImpactsAFrame = 6;
constexpr int kKnocksAFrame = 2;

}  // namespace

const std::string& zone_sound(const MapFile& map, float3 at) {
    static const std::string outside = "plaza";
    for (const MapZone& z : map.zones)
        if (at.x >= z.lo.x && at.y >= z.lo.y && at.z >= z.lo.z && at.x <= z.hi.x && at.y <= z.hi.y && at.z <= z.hi.z) return z.sound;
    return outside;
}

float MatchSounds::random() {
    random_ ^= random_ << 13;
    random_ ^= random_ >> 17;
    random_ ^= random_ << 5;
    return float(random_ >> 8) / 16777216.f;
}

void MatchSounds::begin(const MapFile& map) {
    end();
    map_ = &map;
    for (const MapLamp& l : map.lamps)
        if (l.flicker) voices_.keep("places/lantern", l.at);
    for (const MapSound& s : map.sounds) voices_.keep("places/" + s.sound, s.at);
}

void MatchSounds::end() {
    voices_.silence(0.3f);
    mixer_.stop(bed_, 0.6f);
    mixer_.set_muffle(0);
    bed_ = 0;
    map_ = nullptr;
    room_ = nullptr;
    room_age_ = 10;
    beds_ = music_level_ = 1;
    hush_ = muffled_ = until_knock_ = 0;
    knocks_ = 0;
    landed_.clear();
    stage_ = Stage::kWaiting;
    last_whistle_in_ = -1;
    whistles_.clear();
    for (Shooter& s : shooters_) s = {};
    for (Slider& s : sliders_) s = {};
}

// Mine in my own head, someone else's where it happened.
void MatchSounds::own_or_at(const MatchMoment& now, const Event& e, const std::string& id, How how) {
    if (int(e.player) == now.me) voices_.play(id, how);
    else voices_.play_at(id, e.at, how);
}

void MatchSounds::shot(const MatchMoment& now, const Event& e) {
    const Sounding& w = sounding(e.detail);
    const std::string folder = std::string("weapons/") + w.folder;
    const bool mine = int(e.player) == now.me;
    const std::string& zone = zone_sound(now.map, e.at);
    const bool snow = zone == "glacier", inside = !snow && zone != "plaza" && zone != "harbor";
    // Over snow the roll is a recording of open country, with the cliffs in it. The room's own echoes would only repeat the bang.
    const std::string echo = folder + (inside ? "/tail-inside" : snow ? "/tail-snow" : "/tail-open");
    const float distance = length(e.at - now.eye);

    hands_stop(e.player);

    // A burst has one echo. Each shot takes it over from the one before.
    Shooter& s = shooters_[std::min<size_t>(e.player, std::size(shooters_) - 1)];
    if (s.since < 0.35f) voices_.stop(s.echo, 0.18f);
    s.since = 0;
    if (mine) {
        voices_.play(folder + "/fire", {.db = -3, .room = snow ? 0 : 0.3f});
        s.echo = voices_.play(echo, {.db = -5, .room = 0});
    } else {
        // Far away the crack is gone and the rumble is left. Snow takes it sooner.
        const float away = snow ? smoothstep(7, 30, distance) : smoothstep(12, 42, distance);
        voices_.play_at(folder + "/fire", e.at, {.db = to_db(1 - (snow ? 0.86f : 0.7f) * away), .room = snow ? 0 : 0.5f});
        s.echo = voices_.play_at(echo, e.at, {.db = -2, .room = snow ? 0 : 0.2f});
        if (away > 0.05f) voices_.play_at(folder + "/distant", e.at, {.db = (snow ? -4.f : -8.f) + to_db(away), .room = snow ? 0 : 0.2f});
        // One that passes close by is heard passing.
        const float along = dot(now.eye - e.at, e.direction);
        const float3 closest = e.at + e.direction * along;
        if (along > 3 && length(closest - now.eye) < 1.4f && voices_.blocked(e.at) < 0.4f) voices_.play_at("weapons/near-miss", closest, {});
    }

    const float3 right = normalize(cross(e.direction, {0, 1, 0}));
    float falls = 0.5f + 0.14f * random();
    if (w.pump) {
        const int owner = 1 + int(e.player);
        own_or_at(now, e, folder + "/pump-back", {.db = mine ? -2.f : 0.f, .after = 0.24f, .owner = owner});
        own_or_at(now, e, folder + "/pump-home", {.db = mine ? -2.f : 0.f, .after = 0.53f, .owner = owner});
        falls += 0.34f;
    }
    if (distance < 9) {
        const float3 lands = e.at + right * (0.9f + 0.5f * random()) - float3(0, kHunterEye - 0.05f, 0);
        const Material ground = ground_under(now.solids, lands);
        const char* on = ground == Material::kWater ? "soft" : ground == Material::kIce ? "stone" : ground_name(ground);
        voices_.play_at(std::string("weapons/cases/") + (w.hull ? "hull-" : "brass-") + on, lands, {.after = falls});
    }
}

void MatchSounds::reload(const MatchMoment& now, const Event& e) {
    if (e.what == What::kReloaded) return;
    const Sounding& w = sounding(e.detail);
    hands_stop(e.player);
    uint32_t style = min(e.seed, 3u);
    if (w.reload[style].loaded.empty()) style = 1;
    const Reloading& moves = w.reload[style];
    // In the frenzy hands are quicker.
    handle(now, e, w, e.amount == 2 ? moves.next : e.amount == 1 ? moves.empty : moves.loaded, style ? kHurried : 0, now.frenzy ? 1 / Rules{}.frenzy_reload : 1);
}

// Whatever they were doing with a weapon is not heard any further.
void MatchSounds::hands_stop(int player) {
    shows_[std::min<size_t>(size_t(player), std::size(shows_) - 1)] = 0;
    voices_.call_off(1 + player);
}

// What the hands do with a weapon, one thing after the other. pace: how much longer it all takes than usual.
void MatchSounds::handle(const MatchMoment& now, const Event& e, const Sounding& w, std::span<const Handling> moves, float louder, float pace) {
    Event hands = e;
    hands.at.y += 1.3f;
    each_of(w, moves, louder, pace, 1 + int(e.player), [&](const std::string& id, const How& how) { own_or_at(now, hands, id, how); });
}

void MatchSounds::inspect(const MatchMoment& now, const Event& e) {
    const Sounding& w = sounding(e.detail);
    const int owner = 1 + int(e.player);
    hands_stop(e.player);
    if (e.amount && !w.show.empty()) {
        shows_[std::min<size_t>(e.player, std::size(shows_) - 1)] = w.show.back().at;
        return handle(now, e, w, w.show, 0, 1);
    }
    turn_over(w, owner, [&](const std::string& id, const How& how) { own_or_at(now, e, id, how); });
}

void MatchSounds::in_menu(Handled what, int weapon) {
    if (what == Handled::kNothing) return;
    voices_.call_off(kInMenus);
    if (what == Handled::kPutAway) return;
    const Sounding& w = sounding(weapon);
    const auto play = [&](const std::string& id, const How& how) { voices_.play(id, how); };
    if (what == Handled::kDrawn) play(std::string("weapons/") + w.folder + "/draw", {.owner = kInMenus});
    else if (what == Handled::kShown && !w.show.empty()) each_of(w, w.show, 0, 1, kInMenus, play);
    else turn_over(w, kInMenus, play);
}

// Whoever takes a step has given up looking inside their weapon.
void MatchSounds::cut_short(const MatchMoment& now, float seconds) {
    for (float& left : shows_) left = max(left - seconds, 0.f);
    for (const OnFoot& h : now.hunters)
        if (h.player >= 0 && h.player < int(std::size(shows_)) && h.speed > 0.4f && shows_[h.player] > 0) hands_stop(h.player);
}

void MatchSounds::impact(const MatchMoment& now, const Event& e) {
    const bool mine = int(e.player) == now.me;
    if (impacts_++ < kImpactsAFrame) {
        const bool blow = sounding(e.detail).melee;
        // My own shot covers most of what it hits, so that comes forward a little.
        voices_.play_at(std::string("impacts/") + material_name(e.material) + (blow ? "/blow" : "/shot"), e.at, {.db = mine ? 2.f : 0.f});
    }
    if (mine) {
        if (int(e.hit) > best_hit_) best_hit_ = int(e.hit), best_at_ = e.at;
    } else if (e.hit == HitKind::kProp) {
        voices_.play_at("hits/living", e.at, {.db = -4});
    }
    if (e.hit == HitKind::kProp && length(e.at - now.eye) < kChaseReach) music_.chase();
    if (e.hit == HitKind::kPop && length(e.at - now.eye) < kChaseReach) music_.end_chase();
}

// Quiet taps with the sounds of blows: the lighter the thing, the higher and the softer.
void MatchSounds::knock(float3 at, Material material, float speed, float grams) {
    if (until_knock_ > 0 || knocks_ >= kKnocksAFrame) return;
    if (length(at - voices_.ears().at) > 14) return;
    ++knocks_;
    const float light = saturate(std::log2(3000 / max(grams, 5.f)) / 9);
    voices_.play_at(std::string("impacts/") + material_name(material) + "/blow", at, {.db = -9 - 9 * light - 10 * (1 - saturate(speed / 5)), .pitch = mix(1, 1.9f, light)});
}

void MatchSounds::magazine_lands(float3 at, float speed, float grams) {
    if (landed_.size() < size_t(kKnocksAFrame)) landed_.push_back({at, speed, grams});
}

void MatchSounds::step(const MatchMoment& now, const Event& e) {
    const std::string ground = ground_name(ground_under(now.solids, e.at));
    const bool hunter = e.detail == 0;
    const std::string body = std::string("props/") + size_name(e.detail) + "/";
    How how;
    if (const float deep = now.solids.water_above(e.at); deep > 0.03f && e.what != What::kSlide) {
        // In a pool everybody splashes. The larger they are, the lower it sounds.
        how.pitch = (hunter ? 0.92f : 1.32f - 0.14f * float(4 - min(int(e.detail), 3))) * (deep > 0.6f ? 0.9f : 1.f);
        if (e.what == What::kLand) {
            const float hard = saturate((float(e.amount) - 150) / 750);
            how.db = mix(hunter ? -8.f : -12.f, hunter ? 4.f : 1.f, hard);
            how.pitch *= mix(1.1f, 0.8f, hard);
            own_or_at(now, e, "steps/land-water", how);
            // From high up the water closes over them.
            if (hard > 0.5f) own_or_at(now, e, "steps/slide-water-up", {.db = how.db - 3, .pitch = 0.7f * how.pitch, .after = 0.12f});
        } else {
            how.db = e.what == What::kJump ? -2 : to_db(clamp(float(e.amount) / 100, 0.2f, 1)) - (hunter ? 1.f : 5.f);
            own_or_at(now, e, "steps/water", how);
        }
        return;
    }
    if (e.what == What::kFootstep) {
        how.db = to_db(clamp(float(e.amount) / 100, 0.2f, 1));
        own_or_at(now, e, hunter ? "steps/" + ground : body + ground, how);
    } else if (e.what == What::kSlide) {
        go_down(now, e, ground);
    } else if (e.what == What::kLand) {
        how.db = -9 * saturate((700 - float(e.amount)) / 500);
        own_or_at(now, e, hunter ? "steps/land-" + ground : body + (ground == "snow" ? "land-snow" : "land"), how);
    } else {
        how.db = hunter ? 0 : -2;
        how.pitch = hunter ? 1 : 1.12f;
        own_or_at(now, e, hunter ? "steps/jump" : body + ground, how);
    }
}

void MatchSounds::go_down(const MatchMoment& now, const Event& e, const std::string& ground) {
    Slider& s = sliders_[std::min<size_t>(e.player, std::size(sliders_) - 1)];
    s.start = int(e.player) == now.me ? voices_.play("steps/slide-" + ground) : voices_.play_at("steps/slide-" + ground, e.at);
}

// The scrape goes on for as long as the slide does, and gets quieter and lower with the speed.
void MatchSounds::slides(const MatchMoment& now, float seconds) {
    constexpr float kFull = 7.1f;        // Metres per second at the start of a slide, where it sounds as recorded.
    for (const OnFoot& h : now.hunters) {
        if (h.player < 0 || h.player >= int(std::size(sliders_))) continue;
        Slider& s = sliders_[size_t(h.player)];
        s.goes_on = h.sliding;
        if ((!h.sliding && s.since < 0) || !h.grounded) continue;
        const bool mine = h.player == now.me;
        const std::string id = std::string("steps/slide-") + ground_name(ground_under(now.solids, h.at));
        if (!h.sliding) {
            if (mine) voices_.play(id + "-up");
            else voices_.play_at(id + "-up", h.at);
        } else if (s.since >= Slide().hip) {
            const float share = clamp(h.speed / kFull, 0.3f, 1.25f);
            voices_.go_on(h.player, id + "-on", h.at, mine, {.db = to_db(share), .pitch = 0.72f + 0.28f * share});
        }
    }
    for (Slider& s : sliders_) {
        if (s.goes_on) s.since = max(s.since, 0) + seconds;
        else if (s.since >= 0) {         // Cut short by a jump, say. Then a hip still in the air must not be heard to land.
            voices_.stop(s.start, s.since < Slide().hip ? 0.03f : 0.15f);
            s = {};
        }
        s.goes_on = false;
    }
}

void MatchSounds::hear_event(const MatchMoment& now, const Event& e) {
    const bool mine = int(e.player) == now.me;
    const int owner = 1 + int(e.player);
    switch (e.what) {
        case What::kShot: return shot(now, e);
        case What::kImpact: return impact(now, e);
        case What::kReload:
        case What::kReloaded: return reload(now, e);
        case What::kFootstep:
        case What::kLand:
        case What::kSlide:
        case What::kJump: return step(now, e);
        case What::kSwing: return own_or_at(now, e, std::string("weapons/") + sounding(e.detail).folder + "/swing");
        case What::kDryFire: return own_or_at(now, e, std::string("weapons/") + sounding(e.detail).folder + "/dry");
        case What::kDraw:
            hands_stop(e.player);
            return own_or_at(now, e, std::string("weapons/") + sounding(e.detail).folder + "/draw");
        case What::kFireMode:
            hands_stop(e.player);
            return own_or_at(now, e, std::string("weapons/") + sounding(e.detail).folder + "/selector", {.after = 0.12f, .owner = owner});
        case What::kInspect: return inspect(now, e);
        case What::kWinded: return;  // Breathing follows the breath that is left, not this moment.
        case What::kLocked: return own_or_at(now, e, "moments/lock");
        case What::kUnlocked: return own_or_at(now, e, "moments/unlock");
        case What::kFormChange: return own_or_at(now, e, "moments/change");
        case What::kDecoyDropped: return own_or_at(now, e, "moments/decoy-placed");
        case What::kFlashUsed: return own_or_at(now, e, "moments/flash", {.db = soften_flashes ? -6.f : 0.f});
        case What::kNoRoom:
            if (mine) voices_.play("moments/no-room");
            return;
        case What::kWhistle: return whistles_.push_back(e);
        case What::kLaugh:
            if (e.detail >= 0 && e.detail < kLaughHop) return (void)voices_.play_at(std::string("whistles/") + prop_parts(PropPart::kLaugh)[size_t(e.detail)].id, e.at);
            // Without a whistle it can still be heard to move.
            return (void)voices_.play_at("moments/unlock", e.at);
        case What::kPropHurt:
            if (!mine) return;
            voices_.play("moments/hurt", {.side = 0.6f * sin(now.hud.prop.hurt_from)});
            return music_.chase();
        case What::kPropPopped:
        case What::kDecoyPopped: {
            voices_.play_at(e.what == What::kPropPopped ? "moments/prop-popped" : "moments/decoy-popped", e.at);
            if (e.detail < 0 || size_t(e.detail) >= form_table().size()) return;
            const Material made_of = form_table()[size_t(e.detail)].sound;
            if (made_of == Material::kStone || made_of >= Material::kPlaster) return;   // Nothing like that comes apart.
            return (void)voices_.play_at(std::string("impacts/") + material_name(made_of) + "/break", e.at, {.db = -2});
        }
        case What::kBlinded:
            if (mine) return (void)voices_.play("moments/ears-ringing", {.db = to_db(float(e.amount) / 100) - (soften_flashes ? 12.f : 0.f)});
            return (void)voices_.play_at("moments/hunter-blinded", e.at);
        case What::kBlow:
        case What::kStageBegan: return;
    }
}

// They all whistle at once. A short wait between them lets the ear tell them apart. Who goes first is
// up to chance, so the order says nothing about who is who.
void MatchSounds::whistles() {
    if (whistles_.empty()) return;
    static const char* const names[kWhistles] = {"fweet-fweet", "yoo-hoo", "fwip-hoo-fweeoo", "fweeoo-whit", "our-tune", "over-here"};
    const auto mixed = [](const Event& e) { return (e.seed * 2654435761u) ^ uint32_t(e.detail) * 40503u; };
    std::sort(whistles_.begin(), whistles_.end(), [&](const Event& a, const Event& b) { return mixed(a) < mixed(b); });
    float after = 0;
    for (const Event& e : whistles_) {
        const std::string id = std::string("whistles/") + names[size_t(e.detail) % size_t(kWhistles)];
        // 3 to 6% higher or lower, as the spec asks.
        const float off = 0.03f + 0.03f * float(e.seed >> 1 & 127) / 127;
        const How how{.pitch = e.seed & 1 ? 1 + off : 1 / (1 + off), .exact = true, .after = after};
        voices_.play_at(id, e.at, how);
        after += 0.3f;
    }
    whistles_.clear();
    hush_ = after + kHushFor;
}

void MatchSounds::clocks(const MatchMoment& now) {
    const HudState& hud = now.hud;
    // True once, when a countdown passes a whole second.
    const auto passes = [&](float before, float after, int second) { return before > float(second) && after <= float(second) && before - after < 0.9f; };
    const bool same = hud.stage == stage_;
    const bool waits = hud.stage == Stage::kWaiting || (hud.stage == Stage::kHiding && hud.team == Team::kHunters);
    if (same && waits)
        for (int s = 1; s <= 3; ++s)
            if (passes(last_seconds_, hud.seconds_left, s)) voices_.play("interface/countdown", {.take = 3 - s});
    if (same && hud.stage == Stage::kFrenzy)
        for (int s = 1; s <= 10; ++s)
            if (passes(last_seconds_, hud.seconds_left, s)) voices_.play("moments/last-ten", {.db = 2, .pitch = exp2(float(10 - s) * 0.5f / 12), .exact = true, .take = s});
    if (hud.team == Team::kProps && hud.alive)
        for (int s = 1; s <= 3; ++s)
            if (passes(last_whistle_in_, hud.prop.whistle_in, s)) voices_.play("moments/whistle-soon", {.db = 4, .take = 3 - s});
    last_seconds_ = hud.seconds_left;
    last_whistle_in_ = hud.prop.whistle_in;
}

void MatchSounds::place(const MatchMoment& now, float seconds) {
    room_age_ += seconds;
    const RoomSound& here = room_sound(zone_sound(now.map, now.eye));
    if (&here != room_ && (room_age_ > 0.5f || !room_)) {   // Standing in a doorway is not a flicker.
        room_ = &here;
        room_age_ = 0;
        mixer_.set_room(here);
        mixer_.stop(bed_, 1.2f);
        bed_ = 0;
        until_ambient_ = 2 + 4 * random();
    }
    if (!mixer_.playing(bed_)) bed_ = voices_.play(room_->bed);

    // Now and then something creaks, drips or calls, somewhere around.
    if (still || (until_ambient_ -= seconds) > 0) return;
    struct Around {
        const char* room;
        const char* id;
        float share, near, far, up, every;
    };
    static const Around things[] = {
        {"plaza", "places/bell", 0.3f, 30, 45, 12, 16}, {"plaza", "places/creak", 1, 8, 16, 2, 12},
        {"interior", "places/creak", 1, 3, 9, 2, 9}, {"stone", "places/drip", 1, 3, 10, 1, 3},
        {"attic", "places/creak", 0.65f, 4, 12, 2, 7}, {"attic", "places/spring-toy", 1, 5, 14, 0, 12},
        {"harbor", "places/gull", 0.5f, 18, 40, 12, 9}, {"harbor", "places/rigging", 0.8f, 8, 20, 5, 8}, {"harbor", "places/creak", 1, 5, 14, 0, 8},
        {"glacier", "places/ice-groan", 0.35f, 30, 55, 0, 16}, {"glacier", "places/gust", 1, 14, 34, 5, 13},
        {"ice-cave", "places/ice-groan", 0.25f, 14, 30, 2, 12}, {"ice-cave", "places/icicle", 0.55f, 5, 14, 3, 9}, {"ice-cave", "places/drip", 1, 3, 11, 1, 4},
        {"cabin", "places/gust", 0.45f, 8, 16, 3, 11}, {"cabin", "places/creak", 1, 3, 9, 2, 8}};
    float roll = random();
    for (const Around& a : things) {
        if (std::string_view(a.room) != room_->name) continue;
        if (roll > a.share) continue;
        const float turn = random() * 2 * kPi, away = mix(a.near, a.far, random());
        voices_.play_at(a.id, now.eye + float3(cos(turn) * away, a.up * random(), sin(turn) * away));
        until_ambient_ = a.every * (0.6f + 0.9f * random());
        return;
    }
    until_ambient_ = 5;
}

void MatchSounds::pick_music(const MatchMoment& now) {
    using S = Music::Scene;
    const HudState& hud = now.hud;
    S scene = S::kSilence;
    switch (hud.stage) {
        case Stage::kWaiting: scene = S::kMenu; break;
        case Stage::kHiding: scene = S::kHiding; break;
        case Stage::kHunt: scene = S::kHunt; break;
        case Stage::kFrenzy: scene = S::kFrenzy; break;
        case Stage::kRoundOver: scene = hud.round_end.won ? S::kRoundWon : S::kRoundLost; break;
        case Stage::kMatchOver: scene = hud.won_match ? S::kMatchWon : S::kMatchLost; break;
    }
    music_.update(scene, hud.stage_age);
}

void MatchSounds::update(const MatchMoment& now, float seconds) {
    if (now.hud.stage != stage_) {
        // A new round begins in silence, and nothing half done goes on.
        if (now.hud.stage == Stage::kHiding)
            for (int p = 0; p < 33; ++p) hands_stop(p);
        if (now.hud.stage != Stage::kFrenzy && now.hud.stage != Stage::kHunt) hush_ = 0;
    }
    for (Shooter& s : shooters_) s.since += seconds;
    best_hit_ = -1;
    impacts_ = 0;
    // A heap of apples is a rumble, and not a drum roll of 60 a second.
    until_knock_ = knocks_ > 0 ? 0.045f : max(0, until_knock_ - seconds);
    knocks_ = 0;
    for (const Landed& l : landed_) {
        const char* ground = ground_name(ground_under(now.solids, l.at));
        const bool soft = !std::strcmp(ground, "soft") || !std::strcmp(ground, "water");
        // One with rounds in it is heavier: louder and lower. The small bounces at the end are hardly there.
        const float full = saturate((l.grams - 150) / 350);
        voices_.play_at(!std::strcmp(ground, "snow") ? "weapons/magazine-lands-snow" : soft ? "weapons/magazine-lands-soft" : "weapons/magazine-lands-hard", l.at, {.db = -20 * (1 - saturate(l.speed / 4)) + 2 * full, .pitch = mix(1.06f, 0.9f, full)});
    }
    landed_.clear();
    pick_music(now);                 // First, so that a hit in the same frame can start the chase.
    for (const Event& e : now.events) hear_event(now, e);
    slides(now, seconds);
    cut_short(now, seconds);
    whistles();
    if (best_hit_ >= 0) {
        // The answer to my own shots: one for each frame, the best there was.
        const HitKind hit = HitKind(best_hit_);
        if (hit == HitKind::kProp) voices_.play_at("hits/living", best_at_, {.db = 1});
        else voices_.play(hit == HitKind::kPop ? "hits/pop" : hit == HitKind::kDecoy ? "hits/decoy" : "hits/scenery");
    }
    clocks(now);
    place(now, seconds);
    stage_ = now.hud.stage;

    // Beds and music step back for the whistles, quickly, and come back slowly.
    hush_ = max(0, hush_ - seconds);
    const float to = hush_ > 0 ? kHush : 1;
    music_level_ += (to - music_level_) * (1 - exp(-seconds / (to < music_level_ ? 0.04f : 0.35f)));
    const float bed_to = min(to, now.hud.stage == Stage::kFrenzy ? kHush : 1);
    beds_ += (bed_to - beds_) * (1 - exp(-seconds / (bed_to < beds_ ? 0.04f : 0.35f)));

    const float blind = now.hud.team == Team::kHunters ? saturate(now.hud.hunter.blinded) : 0;
    const bool under = now.solids.water_above(now.eye) > 0;
    const float muffle = max(pow(blind, 0.7f) * (soften_flashes ? 0.5f : 1), under ? 0.55f : 0.f);
    if (abs(muffle - muffled_) > 0.01f || (muffle == 0 && muffled_ != 0)) mixer_.set_muffle(muffled_ = muffle);
}

}  // namespace ph
