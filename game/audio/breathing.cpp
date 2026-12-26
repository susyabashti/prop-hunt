#include "audio/breathing.h"

#include <algorithm>

namespace ph {
namespace {

constexpr float kFrom = 0.6f;            // With more breath left than this, nobody hears you.
constexpr float kHeard = 0.06f;          // The least effort that makes a sound.
constexpr float kCalms = 1.6f;           // Seconds. The breath is back before the chest is quiet.
constexpr float kSlow = 0.92f, kQuick = 0.50f;  // Seconds from one breath to the next, in and out counted apart.
constexpr float kQuiet = -13;            // Decibels, for the first breaths that are heard.
constexpr float kFromOthers = 5;         // Louder than your own, which you hear all the time.

}  // namespace

void Breathing::update(const std::vector<Runner>& runners, float seconds) {
    for (Chest& c : chests_) c.here = false;
    for (const Runner& r : runners) {
        auto c = std::ranges::find(chests_, r.player, &Chest::player);
        if (c == chests_.end()) c = chests_.insert(c, {.player = r.player});
        c->here = true;
        const float needs = r.winded ? 1 : saturate((kFrom - r.breath) / kFrom);
        c->effort = needs > c->effort ? needs : mix(needs, c->effort, exp(-seconds / kCalms));
        c->next -= seconds;
        if (c->next > 0) continue;
        if (c->effort < kHeard) {
            c->next = 0, c->out = false;  // The first one goes in.
            continue;
        }
        c->next = max(c->next, -seconds) + mix(kSlow, kQuick, c->effort);
        const How how = {.db = kQuiet * (1 - c->effort) + (r.own ? 0 : kFromOthers), .pitch = mix(0.97f, 1.04f, c->effort)};
        const std::string_view id = r.woman ? (c->out ? "breath/woman-out" : "breath/woman-in") : c->out ? "breath/man-out" : "breath/man-in";
        if (r.own) voices_.play(id, how);
        else voices_.play_at(id, r.head, how);
        c->out = !c->out;
    }
    std::erase_if(chests_, [](const Chest& c) { return !c.here; });
}

bool has_womans_voice(std::string_view hunter) { return hunter == "nonna" || hunter == "tinker"; }

}  // namespace ph
