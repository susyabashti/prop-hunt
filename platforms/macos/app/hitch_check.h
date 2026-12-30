// Starts the game, goes from the menus into a match and back at 120 pictures a second, without a window, and counts the
// pictures that come late. The timing of a whole match leaves out its first two seconds, so this looks at those too.
#pragma once
#include <string>
#include <vector>

namespace ph {

// --size 3456x2234 says how large the picture is, and --map which map. Returns an exit code, which does not depend on the
// numbers: they are for comparing two builds. For the first launch ever, run a copy of the app with another
// CFBundleIdentifier, for which macOS has no shaders stored yet.
int check_hitches(const std::vector<std::string>& arguments);

}  // namespace ph
