// What a Prop can change about itself: the smoke of a new disguise, what bursts out of its decoys, and its last laugh when a
// round ends and nobody has found it. All of it is for show, and no rule depends on it.
#pragma once
#include <array>
#include <cstdint>
#include <span>
#include <string_view>

namespace ph {

enum class PropPart : uint8_t { kSmoke, kBurst, kLaugh, kCount };
constexpr int kPropParts = int(PropPart::kCount);

struct PropPartKind {
    const char *id, *name;
    uint32_t colour = 0;                // Of smoke, as on screen, 0xRRGGBB.
};
// Everybody has the first of each. Places travel over the network and are 63 at most, so new ones go at the end.
std::span<const PropPartKind> prop_parts(PropPart part);
int find_prop_part(PropPart part, std::string_view id);  // 0 if there is none.

// The six whistles come first among the laughs, then what a Prop does without a sound.
constexpr int kLaughHop = 6, kLaughSpin = 7, kLaughWobble = 8;

struct PropLook {
    std::array<uint8_t, kPropParts> which = {};
    uint8_t operator[](PropPart p) const { return which[size_t(p)]; }
    uint8_t& operator[](PropPart p) { return which[size_t(p)]; }
    bool operator==(const PropLook&) const = default;
};

}  // namespace ph
