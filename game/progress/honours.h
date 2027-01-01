// The badges that go with a name, and the levels of the weapons. See docs/architecture/levels-and-barrels.md.
#pragma once
#include <string>
#include <string_view>
#include <vector>

#include "sim/honours.h"

namespace ph {

struct BadgeKind {
    std::string id, name;
    std::string how;                                   // "Catch three Props in ten seconds"
    int times = 1;                                     // It has to be done this often.
};
const BadgeKind& badge_kind(Badge b);                  // Those of barrels too, "barrel-deep".
std::vector<Badge> all_badges();                       // That can be earned, in the order to show them.
Badge find_badge(std::string_view id);                 // kCount if there is none.

// --- The badge of the year ---

// It is drawn anew for every year. Whoever plays in a year without one of its own gets the last that there is.
constexpr int kFirstYear = 2027, kLastYear = 2027;
constexpr int kMostTimes = 5;                          // More than that look the same.
int year_of(int day);                                  // Of a day since 1970.
int badge_year(int day);

// --- Weapon levels ---

// Every weapon has levels, and hiding does as well. Each is paid with the XP that was earned by it.
constexpr int kTopMastery = 20;
constexpr std::string_view kHidingSkill = "hiding";         // Stands in the place of a weapon's id.
int mastery_to_next(int level);
struct MasteryLevel {
    int level = 1, xp = 0;                             // `xp` counts from this level.
    float part() const { return level >= kTopMastery ? 1 : float(xp) / float(mastery_to_next(level)); }
};
MasteryLevel mastery_at(int xp);
constexpr int kHidingBurst = 5, kHidingSmoke = 15;  // The levels of hiding that bring gold coins and gold dust for the Prop.
constexpr bool skin_at(bool hiding, int level) { return level == 10 || level == 20 || (level == 15 && !hiding); }  // A skin for that weapon, and for hiding a barrel with one for each weapon.
// What a level brings, in words: "a skin for it". Empty if it brings nothing but its badge.
const char* mastery_gift(bool hiding, int level);

}  // namespace ph
