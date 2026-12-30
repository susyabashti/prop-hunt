#include "progress/honours.h"

#include <algorithm>
#include <chrono>

namespace ph {
namespace {

constexpr BadgeKind kKinds[] = {
    {"quick-draw", "Quick draw", "Catch three Props in ten seconds"},
    {"posse", "One-person posse", "Catch every Prop of a round yourself"},
    {"bullseye", "Bullseye", "Catch three Props in a round without a missed shot"},
    {"close-shave", "Close shave", "Catch three Props in a match with the karambit"},
    {"old-school", "Old school", "Catch three Props in a match with the mallet"},
    {"last-second", "Last second", "Catch the last Prop with five seconds to go"},
    {"bounty", "Bounty hunter", "Catch 1,000 Props", 1000},
    {"ghost", "Never there", "Survive every hiding round of a match without a scratch"},
    {"last-standing", "Last one standing", "Win a round as the only Prop left"},
    {"nerves", "Nerves of steel", "Survive a round without changing form or moving"},
    {"close-call", "Close call", "Survive a round with 5 health or less"},
    {"fox", "Sly fox", "Have 500 of your decoys shot", 500},
};
static_assert(std::size(kKinds) == size_t(kBadges));
constexpr BadgeKind kNone{"", "", ""};

}  // namespace

const BadgeKind& badge_kind(Badge b) { return b < Badge::kCount ? kKinds[size_t(b)] : kNone; }
Badge find_badge(std::string_view id) { return Badge(std::find_if(std::begin(kKinds), std::end(kKinds), [&](const BadgeKind& k) { return k.id == id; }) - std::begin(kKinds)); }

int year_of(int day) { return int(std::chrono::year_month_day(std::chrono::sys_days(std::chrono::days(day))).year()); }
int badge_year(int day) { return std::clamp(year_of(day), kFirstYear, kLastYear); }

int mastery_to_next(int level) {
    const int n = std::max(level, 1) - 1;
    return (300 + 60 * n + 16 * n * n + 5) / 10 * 10;
}
MasteryLevel mastery_at(int xp) {
    MasteryLevel m{1, std::max(xp, 0)};
    while (m.level < kTopMastery && m.xp >= mastery_to_next(m.level)) m.xp -= mastery_to_next(m.level++);
    return m;
}
const char* mastery_gift(bool hiding, int level) {
    if (hiding && (level == kHidingBurst || level == kHidingSmoke)) return level == kHidingBurst ? "gold coins out of your decoys" : "gold dust for a new disguise";
    if (hiding) return level == 10 ? "Alley Tag for one of your weapons" : level == 20 ? "Alley Tag for every weapon" : "";
    return level == kCounter ? "a counter on it for every catch" : level == 10 ? "your pick of three skins for it" : level == 15 ? "Maestro, Factory New" : level == 20 ? "Night Watch, Factory New" : "";
}

}  // namespace ph
