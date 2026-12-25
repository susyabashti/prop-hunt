// Command-line modes that play a round of a match without a window.
#pragma once
#include <string>
#include <vector>

namespace ph {

// Returns true if the arguments asked for one of these. `code` is then the exit code.
//   --match-pictures FOLDER   one picture of each moment worth seeing
//   --match-benchmark         how long frames take while a match is played
//   --side hunter|prop        which side to play. Hunter unless given.
//   --map, --content, --size  as for the other modes
bool run_match(const std::vector<std::string>& arguments, int& code);

}  // namespace ph
