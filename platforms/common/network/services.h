// Lets friends into a match from this machine, and joins theirs. The same on every platform.
#pragma once
#include "ui/match_flow.h"

namespace ph {

MatchServices online_services(std::string content, std::string player_name);

}  // namespace ph
