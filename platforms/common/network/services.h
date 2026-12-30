// Lets friends into a match from this machine, and joins theirs. The same on every platform.
#pragma once
#include "network/lobby_service.h"

namespace ph {

// With a lobby service, friends meet on our servers. Without one, or while it does not answer, they meet on this machine.
MatchServices online_services(std::string content, std::string player_name, LobbyService lobbies = {});

}  // namespace ph
