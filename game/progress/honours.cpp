#include "progress/honours.h"

#include <algorithm>
#include <chrono>
#include <vector>

#include "progress/barrels.h"

namespace ph {
namespace {

const BadgeKind kKinds[] = {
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
const BadgeKind kNone{"", "", ""};

// One for each barrel, in their order.
const std::vector<BadgeKind>& barrel_badges() {
    static const std::vector<BadgeKind> all = [] {
        std::vector<BadgeKind> out;
        for (const BarrelKind& b : barrel_kinds()) out.push_back({"barrel-" + b.id, b.name, "Find everything that is in " + b.name});
        return out;
    }();
    return all;
}

}  // namespace

const BadgeKind& badge_kind(Badge b) {
    if (b < Badge::kCount) return kKinds[size_t(b)];
    const int barrel = barrel_of(b);
    return barrel >= 0 && barrel < int(barrel_badges().size()) ? barrel_badges()[size_t(barrel)] : kNone;
}
Badge find_badge(std::string_view id) {
    for (int b = 0; b < kBadges; ++b)
        if (kKinds[b].id == id) return Badge(b);
    for (size_t b = 0; b < barrel_badges().size(); ++b)
        if (barrel_badges()[b].id == id) return barrel_badge(int(b));
    return Badge::kCount;
}

std::vector<Badge> all_badges() {
    std::vector<Badge> all;
    for (int b = 0; b < kBadges; ++b) all.push_back(Badge(b));
    for (size_t b = 0; b < barrel_kinds().size(); ++b)
        if (!barrel_kinds()[b].mixed) all.push_back(barrel_badge(int(b)));
    return all;
}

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
    if (!skin_at(hiding, level)) return "";
    return hiding ? "a barrel with a skin for each of your weapons" : "a skin for it";
}

}  // namespace ph
