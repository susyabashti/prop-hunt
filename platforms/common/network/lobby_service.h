// Asks the lobby service for a way into a match. The service is in services/lobby. Each platform brings its own way to
// send a request over HTTPS.
#pragma once
#include <functional>
#include <string>

#include "ui/match_flow.h"

namespace ph {

struct HttpAnswer {
    int status = 0;     // 0 when nobody answered.
    std::string body;
};
// Sends JSON and calls `done` once, on any thread. It gives up by itself after 45 seconds at most.
using HttpPost = std::function<void(const std::string& url, const std::string& json, std::function<void(HttpAnswer)> done)>;

struct LobbyService {
    std::string url;    // Such as https://play.example.com. Empty when there is none.
    HttpPost post;
    explicit operator bool() const { return !url.empty() && post; }
};

// A code from the lobby service: six letters, however they were typed. Empty if it is not one.
std::string short_code(const std::string& typed);

WayOnline open_lobby(const LobbyService& service, MapId map, int team_size);
WayOnline join_lobby(const LobbyService& service, const std::string& typed);

}  // namespace ph
