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

// Reads a part of the match, "hiding", "hunt" or "frenzy", from option `which`. False if it is none of them.
bool phase_option(const std::vector<std::string>& arguments, const std::string& which, Phase& phase);

// A steady walk through the plaza and into the tavern, the same on every run.
CameraPose tour(float progress);

}  // namespace ph
