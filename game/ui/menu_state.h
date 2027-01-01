// What the menus show about the player's party and the lobby, filled in by the game once per frame.
// The match itself is in play/hud_state.h.
#pragma once
#include <string>
#include <vector>

#include "play/hud_state.h"
#include "sim/forms.h"
#include "ui/account_state.h"

namespace ph {

struct MenuPlayer {
    std::string name;
    std::string note;             // A line below the name, such as "MP5, karambit" or "Party of 2".
    int colour = 0;
    bool you = false, ready = false, talking = false;
    bool bot = false;             // Played by the computer.
    int number = -1;              // Their place in the match, for Request::What::kMute.
    bool can_mute = false, muted = false;
    bool can_report = false;
    int level = 0;                // 0 while it is not known.
};

struct MenuState {
    std::vector<MenuPlayer> party;    // You first.
    int party_limit = 6;

    bool finding = false;             // Looking for a match.
    float finding_seconds = 0;

    bool joining = false;             // With `finding`: a friend's match, by its code.
    bool opening = false;             // With `finding`: a lobby for friends, on `map`.

    bool in_lobby = false;
    MapId map = MapId::kVillage;
    int team_size = 6;
    int rounds_to_win = 4;
    float starts_in = -1;             // Seconds. Below 0 while waiting for players.
    float starts_from = 20;           // The full length of the countdown.
    Team your_team = Team::kHunters;
    std::vector<MenuPlayer> hunters, props;  // The side each hunts or hides on first.

    std::string invite_code;          // For friends to join this match. Empty when they cannot.
    std::string invite_link;          // The same as a link, for a match on our servers. Then the code is a short one.
    bool online = false;              // The game knows our servers, so friends can join from any home.
    bool official = false;            // This match pays XP. It runs on our servers.
    bool can_let_everyone_in = false, everyone_may_come = false;  // For kLetEveryoneIn.
    AccountState account;
    std::string problem;              // Why a match ended or never began. Shown until the next one starts.

    int displays_hz = 120;            // How often this display refreshes.
    bool display_is_bright = true;    // It can show more than white, for HDR.
    bool can_make_frames = true;      // This computer can make frames in between.
    int frames_a_second = 0;          // How fast the game is drawing. 0 while not known.
    int today = 0;                    // In days since 1970, by the player's own calendar.
    bool changed_files = false;       // Somebody changed the game's own files, so nobody plays with it.
    std::string computer = "Mac";     // "Tuned for your Mac"
};

// What the player asked for. The game reads these after each frame and answers through the two states.
struct Request {
    enum class What : uint8_t {
        kFindMatch,       // On the maps and team size in the profile. `value` is 1 for one that is just for fun, on this computer.
        kHostMatch,       // The same, for friends only. `value` is 1 for just for fun, and 2 for that without our servers.
        kStopFinding,
        kReady,           // `value` is 1 for ready and 0 for not.
        kSwapTeam,
        kLetEveryoneIn,   // Quick match may fill this lobby when `value` is 1. Only for whoever opened it.
        kMute,            // Stop hearing player number `value`, or hear them again.
        kReport,          // `value` is the player's number * 16 + a Remark.
        kLeaveMatch,
        kPlayAgain,       // `value` is 1 for yes.
        kLoadoutChanged,  // `value` is 1 for another weapon, 2 for a finish put on, 3 for gloves, 0 for either taken off and 4 for another Hunter.
        kInvite,          // Fill in `invite_code`. From the main menu, host a match for friends first.
        kCopyInvite,      // Put `text`, a code or a link, on the clipboard.
        kPaste,           // Hand the text on the clipboard to Interface::enter_text().
        kJoinMatch,       // `text` is the code a friend gave, as typed.
        kSettingsChanged,
        kProgressChanged, // A barrel was opened, or something in it was kept. Only without an account.
        kOrder,           // The same with an account, whose service does it: `text` is such as "keep 1".
        kAccount,         // `value` is an AccountWish, and `text` what belongs to it.
        kTestWhistle,
        kQuit,
    };
    What what;
    int value = 0;
    std::string text = {};
};

}  // namespace ph
