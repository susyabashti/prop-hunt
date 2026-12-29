// Checks that the place behind the menus follows what the player chooses, whatever comes in between.
#pragma once
#include <string>
#include <vector>

namespace ph {

// Returns an exit code.
int check_menus(const std::vector<std::string>& arguments);

}  // namespace ph
