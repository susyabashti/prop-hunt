// Draws the greybox plaza with each of the graphics settings and checks that they do what they say.
#pragma once
#include <string>
#include <vector>

namespace ph {

// With --screenshots FOLDER it also keeps what it drew. Returns an exit code.
int check_settings(const std::vector<std::string>& arguments);

}  // namespace ph
