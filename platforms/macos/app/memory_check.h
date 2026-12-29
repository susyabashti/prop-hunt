// Goes from the menus into a match and back, without a window, and checks how much memory the game takes on the way.
#pragma once
#include <string>
#include <vector>

namespace ph {

// --size 3456x2234 says how large the picture is, and --map which map. The graphics settings are those of draw_options()
// and --frames-between. Returns an exit code.
int check_memory(const std::vector<std::string>& arguments);

}  // namespace ph
