// What stands beside a player's name: their level badge, the badge of the year and the badges that they earned. It is all
// for looks, and the player's own game says it, so nothing may depend on it.
#pragma once
#include <array>
#include <cstdint>

namespace ph {

// Twelve badges, all of them hard. How each is earned is in progress/progress.cpp. New ones go at the end.
enum class Badge : uint8_t {
    kQuickDraw, kPosse, kBullseye, kCloseShave, kOldSchool, kLastSecond, kBounty,  // For Hunters.
    kGhost, kLastStanding, kNerves, kCloseCall, kFox,                              // For Props.
    kCount,
};
constexpr int kBadges = int(Badge::kCount);

// Whoever has found everything that is in a barrel has its badge as well. These are not in the list above, because barrels come
// out of a file: they follow from here on, in the order of progress/barrels.h.
constexpr int kFirstBarrelBadge = 32;
constexpr Badge barrel_badge(int barrel) { return Badge(kFirstBarrelBadge + barrel); }
constexpr int barrel_of(Badge b) { return int(b) < kFirstBarrelBadge ? -1 : int(b) - kFirstBarrelBadge; }
constexpr bool is_badge(Badge b) { return b < Badge::kCount || int(b) >= kFirstBarrelBadge; }  // And not an empty place.

struct Honours {
    static constexpr int kWorn = 3;
    uint8_t level = 0;                                 // 0 for computer players, who have nothing in here.
    uint8_t year = 0;                                  // Of the newest badge of the year, without the 2000. 0 without one.
    uint8_t times = 0;                                 // How often they earned it in that year. 5 is the most that is shown.
    std::array<Badge, kWorn> worn = {Badge::kCount, Badge::kCount, Badge::kCount};  // kCount for an empty place.
    bool operator==(const Honours&) const = default;
};

}  // namespace ph
