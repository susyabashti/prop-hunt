// Asks the lobby service for a way into a match. The service is in services/lobby. Each platform brings its own way to
// send a request over HTTPS.
#pragma once
#include <functional>
#include <string>
#include <vector>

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
    std::function<std::string()> key;  // Of the player's account. The service lets nobody in without one. See account.h.
    std::string copy = {};  // Which copy of the game this is. See platforms/macos/online/own_files.h.
    explicit operator bool() const { return !url.empty() && post; }
};

// A code from the lobby service: six letters, however they were typed. Empty if it is not one.
std::string short_code(const std::string& typed);

WayOnline open_lobby(const LobbyService& service, MapId map, int team_size, bool official);
WayOnline join_lobby(const LobbyService& service, const std::string& typed);
// With whoever else is looking for a match on one of these maps.
WayOnline quick_match(const LobbyService& service, const std::vector<MapId>& maps, int team_size);
// Whether others who look for a match may come into a lobby that this player opened.
void let_everyone_in(const LobbyService& service, const std::string& code, bool everyone);

// What went wrong, for the player. Empty if nothing did.
std::string words_for(const HttpAnswer& answer);
std::string who_asks(const LobbyService& service);  // How each request begins, without the last bracket.
std::string json_text(const std::string& text);  // With its quotes, as JSON wants it.

}  // namespace ph
