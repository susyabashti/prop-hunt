// What the player's hands just did with their weapon in the menus, for the sounds of it.
#pragma once
#include <cstdint>

namespace ph {

enum class Handled : uint8_t { kNothing, kPutAway, kDrawn, kInspected, kShown };

}  // namespace ph
