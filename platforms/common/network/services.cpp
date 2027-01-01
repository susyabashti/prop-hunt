#include "network/services.h"

#include "network/socket_link.h"

namespace ph {
namespace {
constexpr uint16_t kFirstPort = 40100;
constexpr int kPortsToTry = 10;  // More than one game may run on this machine.
}  // namespace

MatchServices online_services(std::string content, std::string player_name, LobbyService lobbies) {
    MatchServices s;
    s.content = std::move(content);
    s.player_name = std::move(player_name);
    s.secret = new_secret;
    s.open = [](int most_players, std::string& code) -> std::unique_ptr<ServerLink> {
        const auto here = own_address();
        if (!here) return nullptr;
        Invite invite;
        invite.address = *here;
        invite.secret = new_secret();
        for (int i = 0; i < kPortsToTry; ++i) {
            invite.port = uint16_t(kFirstPort + i);
            if (std::unique_ptr<SocketServer> link = SocketServer::open(invite, most_players)) {
                code = invite.code();
                return link;
            }
        }
        return nullptr;
    };
    s.reach = [](const std::string& code) -> Session::Connect {
        const std::optional<Invite> invite = read_invite(code);
        if (!invite) return nullptr;
        return [invite = *invite] { return SocketClient::open(invite); };
    };
    if (lobbies) {
        s.open_online = [lobbies](MapId map, int team_size, bool official) { return open_lobby(lobbies, map, team_size, official); };
        s.quick_online = [lobbies](const std::vector<MapId>& maps, int team_size) { return quick_match(lobbies, maps, team_size); };
        s.let_everyone_in = [lobbies](const std::string& code, bool everyone) { let_everyone_in(lobbies, code, everyone); };
        s.reach_online = [lobbies](const std::string& code) { return join_lobby(lobbies, code); };
    }
    return s;
}

}  // namespace ph
