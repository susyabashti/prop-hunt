// The way from the menus into a match and back. It answers what the player asks for in the menus,
// runs the session, and fills in the two states the interface shows. Each platform gives it input and
// time, and puts the map it asks for on screen.
#pragma once
#include <functional>
#include <memory>
#include <optional>
#include <string>

#include "input/controls.h"
#include "play/session.h"
#include "ui/menu_state.h"
#include "ui/settings.h"

namespace ph {

// A lobby on our own servers. The rest is known once the lobby service has answered.
struct OnlineLobby {
    std::string code, link;                     // For friends. The link opens the game with the code.
    bool unreachable = false;                   // Nobody answered.
    bool official = false;                      // It pays. Otherwise it is for fun.
    bool mine = false;                          // This player opened it.
};
struct WayOnline {
    Session::Connect connect;
    std::shared_ptr<const OnlineLobby> lobby;
};

// What only the platform can do.
struct MatchServices {
    std::string content;                        // The folder with the maps.
    std::string player_name = "Player";
    std::function<uint64_t()> secret;           // Something nobody can guess.
    // Lets friends in, and gives them a code. Null when this machine cannot be reached.
    std::function<std::unique_ptr<ServerLink>(int most_players, std::string& code)> open;
    // How to connect to a code as it was typed. Empty when it is not a code.
    std::function<Session::Connect(const std::string& code)> reach;
    // The same on our own servers, for friends in any home. All three are empty in a game without a lobby service.
    std::function<WayOnline(MapId map, int team_size, bool official)> open_online;
    std::function<WayOnline(const std::string& code)> reach_online;  // `connect` is empty when it is not such a code.
    std::function<WayOnline(const std::vector<MapId>& maps, int team_size)> quick_online;
    std::function<void(const std::string& code, bool everyone)> let_everyone_in;  // Quick match may fill this player's lobby, or not any more.
};

class MatchFlow {
public:
    explicit MatchFlow(MatchServices services);

    void update(float seconds, const ControlState& controls, const Profile& profile);
    void answer(const Request& request, const Profile& profile);
    // A short message for the player, once.
    std::string take_note();

    std::vector<RoundDeeds> take_deeds() { return session_ ? session_->take_deeds() : std::vector<RoundDeeds>(); }  // What the player did in each round that ended.
    Honours honours;                            // The player's, for everybody to see.
    void call_player(const std::string& name);  // Their name has changed.
    // What a round pays is up to our servers, and only in an official match. In a game that knows no servers of ours, every match pays.
    bool pays() const { return !services_.open_online || (online_ && online_->official); }

    const MenuState& menu() const { return menu_; }
    MenuState& menu() { return menu_; }         // For what the platform knows, such as the display.
    const HudState& hud() const { return playing() ? session_->hud() : no_match_; }

    // The map the player is on or about to be on. The platform loads it and says so. Nobody has to play
    // before their map is there: until then the player counts as not ready, and the lobby stays open.
    MapId wanted_map(const Profile& profile) const;
    void map_on_show(std::optional<MapId> map) { on_show_ = map; }
    // Ends the match with a reason the player gets to see, such as a map that cannot be loaded.
    void fail(std::string why);
    // In a match, with its map on show. This is what to draw.
    const Session* session() const { return playing() ? session_.get() : nullptr; }
    Session* session() { return playing() ? session_.get() : nullptr; }

    // In the lobby too: whom you talk to.
    Session* company() { return session_ && session_->has_picture() ? session_.get() : nullptr; }

    // The keys follow this. After popping, a Prop's buttons work like a Hunter's: Fire moves on to the next teammate.
    bool controls_a_prop() const { return playing() && session_->hud().team == Team::kProps && session_->hud().alive; }

    Session* running() { return session_.get(); }  // In the lobby too. For tests.

private:
    bool playing() const;
    enum class For { kPractice, kQuick, kFriends, kFriendsForFun, kFriendsNearby };
    void begin(const Profile& profile, MapId map, For whom);
    void join(const Profile& profile, const std::string& code);
    void leave();
    void fill_lobby(const Profile& profile);

    MatchServices services_;
    std::unique_ptr<Session> session_;
    std::shared_ptr<const OnlineLobby> online_;  // Null for a match that is not on our servers.
    std::optional<MapId> opening_;               // Set while a lobby of ours is being opened, to the map for it.
    bool quick_ = false;                         // And it is for a quick match.
    std::optional<MapId> on_show_;
    MenuState menu_;
    HudState no_match_;
    std::string note_;
    Honours shown_;                              // As the others have it.
    bool ready_ = false, again_ = false;
};

// The buttons of the match for what the player did.
FrameInput frame_input(const ControlState& controls, bool as_prop);
// What the player carries, from the menus.
PlayerCard card_of(const Profile& profile, const std::string& name, const Honours& honours = {});

}  // namespace ph
