// Command-line modes that draw without a window: screenshots and benchmarks.
#pragma once
#include <string>
#include <vector>

#include "render/view.h"

namespace ph {

// Returns true if the arguments asked for an offscreen mode. `code` is then the exit code.
bool run_offscreen(const std::vector<std::string>& arguments, int& code);

std::string option(const std::vector<std::string>& arguments, const std::string& name, const std::string& fallback);
bool has_option(const std::vector<std::string>& arguments, const std::string& name);

// A steady walk through the plaza and into the tavern, the same on every run.
CameraPose tour(float progress);

}  // namespace ph
