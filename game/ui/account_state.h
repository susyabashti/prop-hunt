// What the menus show about the player's account on our servers, and what they ask for. See docs/architecture/accounts.md.
#pragma once
#include <string>
#include <vector>

namespace ph {

struct PlayedMatch {
    std::string map;                  // The name of its folder.
    long long ended = 0;              // In seconds since 1970.
    int seconds = 0;
    bool over = false, won = false;   // Not over: the player left before its end.
    int our_wins = 0, their_wins = 0, catches = 0, hidden = 0, xp = 0;  // `hidden` in seconds.
    std::vector<std::string> with;    // Names of others with an account.
};

struct PlayerNumbers {
    int matches = 0, won = 0, rounds = 0, hidings = 0, survived = 0, catches = 0, hidden = 0, longest_hidden = 0;
    std::string map, disguise;        // The one played most, and the one hidden as for the longest. Ids, or empty.
};

struct AccountState {
    enum class Link {
        kNone,                        // This game knows no servers of ours. Everything stays on this computer, as before.
        kNew,                         // There is no account yet. It takes a name, or a code from another computer.
        kHere,
        kAway,                        // Our servers do not answer. What is shown is from the last time that they did.
    };
    Link link = Link::kNone;
    bool ours() const { return link != Link::kNone; }
    bool unanswered = false;          // Our servers were asked in vain. Right after the start nobody knows yet.
    bool away() const { return link == Link::kAway && unanswered; }

    bool unknown_copy = false;        // Our servers turn this copy of the game away: it is too old, or was changed.

    std::string name;
    int number = 0;
    std::string full_name() const;    // "Ada #4821"
    long long made = 0;               // The day it was made, in seconds since 1970.
    int macs = 0;                     // How many computers it is connected to.
    bool has_rescue = false;
    std::vector<std::string> avoided;
    long long no_voice_until = 0, banned_until = 0;  // Seconds since 1970. 0 for never.
    std::string ban_reason;

    int online = 0, playing = 0;      // Everybody, with this player.
    bool strangers = false;           // Quick match finds other people.

    bool busy = false;                // Something that the player asked for is on its way.
    bool ordering = false;            // The same for what they own, such as a barrel that is being opened.
    bool paying = false;              // A round is over, and our servers have yet to say what it paid.
    std::string problem;              // Why it did not work, until they ask for something else.
    std::string mac_code;             // To type on another computer,
    float mac_code_seconds = 0;       // for so long.
    std::string rescue_code;          // Shown once.

    bool has_history = false;
    PlayerNumbers numbers;
    std::vector<PlayedMatch> matches;  // The newest first.
};

std::string date_words(long long seconds);  // "8 January 2027"

// Part of Request.
enum class AccountWish : int {
    kMake,           // `text` is a name.
    kUseCode,        // `text` is from another computer, or the rescue code.
    kRename,
    kMacCode,
    kRescueCode,
    kOnlyThisMac,    // All others have to be connected again.
    kHistory,
    kMeetAgain,      // `text` is the full name of somebody the player avoided.
    kDelete,
    kTryAgain,       // Our servers did not answer.
    kForgetCodes,    // The player has seen them.
};

}  // namespace ph
