// One player's choice for the look of a weapon or of their gloves.
#pragma once
#include <string>

namespace ph {

// Ids can come from another player's machine, so they are only ever looked up, never made into a file name.
struct SkinChoice {
    std::string id;    // Empty for a plain weapon, or for the gloves the Hunter owns.
    float wear = 0;    // 0 factory new to 1 battle-scarred.
    int pattern = 0;   // 0 to 999. Some finishes come out differently for each.
    bool operator==(const SkinChoice&) const = default;
};

}  // namespace ph
