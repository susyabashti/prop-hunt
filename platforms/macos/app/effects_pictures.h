// Command-line modes that show the effects by themselves, without a window.
#pragma once
#include <string>
#include <vector>

namespace ph {

// Returns true if the arguments asked for one of these. `code` is then the exit code.
//   --effects-pictures FOLDER  a few moments of every effect, to compare with the page where they were approved
//   --effects-benchmark        what they cost in the busiest moment. Fails if that is more than their budget
//   --phase, --content, --size  as for the other modes
bool run_effects(const std::vector<std::string>& arguments, int& code);

}  // namespace ph
