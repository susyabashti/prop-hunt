#include "progress/posters.h"

#include <algorithm>

#include "sim/weapons.h"

namespace ph {
namespace {

// The small ones take one to three matches, the big ones four to six, as computer players play them. Hunting and hiding take turns, so that the three that wait are never all of a
// kind. The first kSmallPosters are small.
constexpr PosterKind kPosters[] = {
    {"pistol", "Catch 3 Props with a pistol", 3},
    {"hide", "Stay hidden for 5 minutes", 5, false, 60},
    {"catch", "Catch 5 Props", 5},
    {"decoys", "Get 2 of your decoys shot", 2},
    {"frenzy", "Catch a Prop in the Final Frenzy", 1},
    {"escape", "Get away twice after being hit", 2},
    {"help", "Help with 2 catches", 2},
    {"tiny", "Survive a round as something tiny", 1},
    {"melee", "Catch a Prop with a melee weapon", 1},
    {"match", "Win a match", 1},
    {"big-rounds", "Win 12 rounds", 12, true},
    {"big-catch", "Catch 12 Props", 12, true},
    {"big-hide", "Stay hidden for 30 minutes", 30, true, 60},
    {"big-matches", "Win 3 matches", 3, true},
    {"big-survive", "Survive 3 rounds", 3, true},
};
constexpr int kBigPosters = int(std::size(kPosters)) - kSmallPosters;
constexpr int kDaysApart = 3, kOtherSort = 5;          // Steps through the small ones, neither of which soon comes back to the same.

// What a round adds to one.
int worth(std::string_view id, const RoundDeeds& d) {
    int catches = 0, pistol = 0, melee = 0, helped = 0;
    for (const WeaponDeeds& w : d.weapons) {
        const WeaponSlot slot = weapon_table()[w.weapon].slot();
        catches += w.catches, helped += w.helped;
        pistol += slot == WeaponSlot::kSidearm ? w.catches : 0, melee += slot == WeaponSlot::kMelee ? w.catches : 0;
    }
    if (id.starts_with("big-")) id.remove_prefix(4);
    return id == "pistol"    ? pistol
           : id == "hide"    ? d.seconds_hidden
           : id == "catch"   ? catches
           : id == "decoys"  ? d.decoys_shot
           : id == "frenzy"  ? d.late_catches
           : id == "escape"  ? d.escapes
           : id == "help"    ? helped
           : id == "tiny"    ? d.survived && d.tiny
           : id == "melee"   ? melee
           : id == "match" || id == "matches" ? d.match_over && d.match_won
           : id == "rounds"  ? d.won
           : id == "survive" ? d.survived
                             : 0;
}

}  // namespace

std::span<const PosterKind> poster_table() { return kPosters; }
int find_poster(std::string_view id) {
    for (size_t i = 0; i < std::size(kPosters); ++i)
        if (kPosters[i].id == id) return int(i);
    return -1;
}

int Poster::reached() const { return kind < 0 ? 0 : std::min(at / kPosters[kind].unit, kPosters[kind].of); }
bool Poster::done() const { return kind >= 0 && reached() >= kPosters[kind].of; }

int Posters::free_kind(int from) const {
    for (int i = 0; i < kSmallPosters; ++i) {
        const int kind = (from + i) % kSmallPosters;
        if (std::none_of(small.begin(), small.end(), [&](const Poster& p) { return p.kind == kind; })) return kind;
    }
    return 0;
}

bool Posters::hang(int today) {
    const auto before = std::pair(small, big);
    // A clock that was set back brings nothing. Whoever begins gets one of each.
    if (today > day) {
        std::erase_if(small, [](const Poster& p) { return p.done(); });
        for (int d = day ? std::max(day + 1, today - kMost + 1) : today; d <= today && int(small.size()) < kMost; ++d) small.push_back({.kind = free_kind(d % kSmallPosters * kDaysApart)});
        day = today;
    }
    if (const int now = week_of(today); now > week && (big.kind < 0 || big.done())) week = now, big = {.kind = kSmallPosters + now % kBigPosters};
    return before != std::pair(small, big);
}

bool Posters::can_swap(int which, int today) const { return today > swapped && which >= 0 && which < int(small.size()) && !small[size_t(which)].done(); }
void Posters::swap(int which, int today) {
    if (!can_swap(which, today)) return;
    small[size_t(which)] = {.kind = free_kind(small[size_t(which)].kind + kOtherSort)};
    swapped = today;
}

std::vector<Poster> Posters::count(const RoundDeeds& deeds) {
    std::vector<Poster> moved;
    const auto one = [&](Poster& p) {
        if (p.kind < 0 || p.done()) return;
        const Poster before = p;
        p.at += worth(kPosters[p.kind].id, deeds);
        if (p.reached() > before.reached()) moved.push_back(before);
    };
    for (Poster& p : small) one(p);
    one(big);
    return moved;
}

}  // namespace ph
