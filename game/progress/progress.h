// What a player has earned: XP, levels, barrels, and the skins that came out of them. Everything in here is for looks.
// The numbers are explained in docs/architecture/levels-and-barrels.md.
//
//   progress.add(deeds, today);                       // After every round, see sim/deeds.h.
//   if (progress.barrels) progress.open_barrel(...);  // Three skins to choose from.
//   progress.keep(1);                                 // The rest are gone.
//
// Nothing here knows what time it is or makes up a number by itself, so all of it can be tested, and a server of ours
// can do the same one day. Until then it is kept on the player's own computer.
#pragma once
#include <array>
#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "progress/honours.h"
#include "progress/posters.h"
#include "sim/deeds.h"
#include "sim/prop_looks.h"

namespace ph {

constexpr int kTopLevel = 40;
int xp_to_next(int level);           // From this level to the one after it. Each takes more than the one before.
bool barrel_at(int level);           // Whether reaching this level pays a barrel.
constexpr int kFirstStranger = 10, kLastStranger = 25, kStrangerEvery = 5;
constexpr bool stranger_at(int level) { return level >= kFirstStranger && level <= kLastStranger && level % kStrangerEvery == 0; }  // And whether a new Hunter comes with it.

// A small gift for the player's Prop comes at level 3 and every fifth one after it, other ones on every climb until all have
// been given.
struct PropGift {
    PropPart part = PropPart::kSmoke;
    int which = 0;                   // A place in prop_parts().
    bool operator==(const PropGift&) const = default;
};
std::optional<PropGift> prop_gift(int level, int climbs);

// What each thing pays, in XP. Matches with nobody but computer players pay half.
struct Pay {
    static constexpr int kRound = 50, kRoundWon = 25, kMatchWon = 150;
    static constexpr int kCatch = 75, kHelp = 40, kClean = 20;
    static constexpr int kHidden = 15, kSurvived = 100, kEscape = 50, kDecoy = 25;
    static constexpr int kHiddenSeconds = 30;          // For each of these.
    static constexpr int kMostInRound = 600;           // Winning the match comes on top.
};
// The first XP of a week count double. After a great many of them, a match pays a quarter. A week begins on Monday.
struct Week {
    static constexpr int kDouble = 5000, kLimit = 25000, kRest = 4;
};

enum class Rarity : uint8_t { kCommon, kFine, kRare, kLegendary, kCount };
const char* rarity_name(Rarity r);
// Of a finish or a pair of gloves, by its id. kCount for one that never comes out of a barrel.
Rarity rarity_of(std::string_view look);

// A Hunter who can turn up, and how rare that is.
struct Stranger {
    std::string id;
    Rarity rarity = Rarity::kCommon;
};

// One skin, of which no other is quite the same.
struct Item {
    std::string weapon;              // Its id. Empty for gloves.
    std::string look;                // The id of the finish or of the pair.
    float wear = 0;                  // Four digits after the point.
    int pattern = 0;                 // 0 to 999. Kept for later: today every skin is painted with the same one.
    int day = 0;                     // When it was earned, in days since 1970.
    bool operator==(const Item&) const = default;
};

// What the match being played, or the last one, has paid so far. The lines add up to `total`.
struct MatchPay {
    enum Line : uint8_t { kCatches, kHelped, kClean, kHidden, kSurvived, kEscapes, kDecoys, kRounds, kRoundsWon, kMatchWon, kPosters, kFirstMatch, kDouble, kRoundLimit, kLongWeek, kLines };
    std::array<int, kLines> count = {}, xp = {};       // `count` of kHidden is in seconds.
    int total = 0;
    int level_before = 1, xp_before = 0;
    std::vector<int> reached;                          // Levels.
    std::vector<Badge> badges;                         // New ones.
    std::vector<PropGift> gifts;
    std::vector<Poster> posters;                       // The wanted posters that it moved, as they were before it.
    std::map<std::string, int> mastery_before;         // The levels of weapons that were used, and of hiding.
    std::map<std::string, int> with;                   // Catches with each weapon.
    int hid = 0, unseen = 0;                           // Rounds of hiding, and those of them without a scratch.
    int rounds = 0;                                    // In which the player took part.
    bool over = false, won = false;
};

class Progress {
public:
    int level = 1, xp = 0;                             // `xp` counts from the level the player is at.
    int week = 0, week_xp = 0;                         // Which one, and what was earned in it before anything was doubled.
    int matches = 0;                                   // Played to the end.
    int barrels = 0;                                   // Waiting to be opened.
    int golden = 0;                                    // The same, with nothing but Rare and Legendary skins in them.
    int since_legendary = 0;                           // Barrels opened without one.
    struct Mastery {
        int xp = 0;
        int catches = 0;                               // For hiding it stays 0.
        int paid = 1;                                  // Up to this level it has brought what it brings.
        bool operator==(const Mastery&) const = default;
    };
    std::map<std::string, Mastery, std::less<>> mastery;  // By weapon id, and `kHidingSkill`.
    std::array<int, kBadges> badge_days = {};          // When each was earned, in days since 1970. 0 for one that is still to come.
    std::array<Badge, Honours::kWorn> worn = {Badge::kCount, Badge::kCount, Badge::kCount};  // Beside their name.
    int catches = 0, decoys = 0;                       // Of all time: Props caught, own decoys that were shot.
    std::map<int, int> years;                          // Badges of the year: how often it was earned in each.
    Posters posters;
    std::vector<Item> items;                           // In the order they were earned.
    std::vector<std::string> picks;                    // Barrels that a weapon level brought: a weapon's id for three skins for it, or `kHidingSkill`.
    std::vector<Item> offer;                           // The three of an opened barrel, until one is kept. They survive leaving the game.
    std::vector<std::string> hunters;                  // The ones that the player met, in that order. A few more are there for everybody, see play/hunters.h.
    std::map<std::string, int, std::less<>> hunter_days;  // When, in days since 1970. Not known for those from before this was kept.
    int strangers = 0;                                 // Waiting in a barrel. Nobody knows who it is before it is opened.
    std::string stranger;                              // Who it will be, once somebody stands in front of that barrel.
    MatchPay match;                                    // Not saved.
    bool everything = false;                           // Every skin and Hunter can be used. For trying them out, and never saved.

    // The next round belongs to another match.
    void begin_match();
    // What a round has paid. `today` is in days since 1970, by the player's own calendar.
    void add(const RoundDeeds& deeds, int today);
    int doubled_left(int today) const;                 // XP that will still count double this week.
    float part() const { return level >= kTopLevel ? 1 : float(xp) / float(xp_to_next(level)); }  // Of the way to the next level.

    // Takes a barrel and fills `offer`. One skin is for a weapon in `carried`, one is Fine or better, and none is one the
    // player already has in as good a condition. `chance` has to be hard to guess.
    void open_barrel(const std::vector<std::string>& carried, uint64_t chance);
    // Keeps one of the three. Returns its place in `items`, or -1.
    int keep(int which, int today);
    int waiting() const { return barrels + golden + strangers + int(picks.size()) + (offer.empty() ? 0 : 1); }

    // Decides who is in the next barrel with a Hunter in it, from those that the player has not met. The rarer they are,
    // the later they tend to come. When there are none left, there are skins in it instead, and `stranger` stays empty.
    void choose_stranger(const std::vector<Stranger>& all, uint64_t chance);
    // The barrel is open, and they are the player's. Returns who it was.
    std::string meet_stranger(int today = 0);
    bool met(std::string_view id) const;

    MasteryLevel mastery_of(std::string_view weapon) const;
    int mastery_xp(std::string_view weapon) const;     // All of them, with every level.
    static int mastery_for_catches(int weapon, int catches, bool alone);  // What a weapon gets for so many. Less is counted for a match `alone` with computer players.
    bool has(Badge b) const { return b < Badge::kCount && badge_days[size_t(b)] > 0; }
    int count_for(Badge b) const { return b == Badge::kBounty ? catches : b == Badge::kFox ? decoys : has(b); }
    // Puts it beside the player's name, or takes it away. With three there already, the oldest of them goes.
    void wear(Badge b);
    Honours honours() const;                           // For the others to see.

    // At the top the player takes the badge of the year and begins again at level 1. All else stays, and XP that were earned
    // at the top count for the next climb. Returns how many times it is in that year, or 0 when they are not at the top.
    int start_again(int today);
    int climbs() const;                                // How often they have done that.
    // What reaching a level brings to this player: a Hunter and the barrel of level 2 come only the first time.
    bool brings_barrel(int at) const { return barrel_at(at) && (at != 2 || !climbs()); }
    bool brings_stranger(int at) const { return stranger_at(at) && !climbs(); }
    std::optional<PropGift> brings_gift(int at) const { return prop_gift(at, climbs()); }
    // Everybody has the first of each part. The rest follows from the levels that were reached, so it is not saved.
    bool owns(PropPart part, int which) const;

    bool owns(std::string_view weapon, std::string_view look, float wear) const;  // This very one. An empty weapon is for gloves.

private:
    void gain(int more);
    void earn(Badge b, int today);
    void open_pick(const std::vector<std::string>& carried, uint64_t chance);
    void pay_mastery(const std::string& what, int today);
};

std::string to_text(const Progress& p);
// Reads what to_text wrote. Lines it does not know are skipped, and numbers are kept within limits.
void read_text(std::string_view text, Progress& p);

}  // namespace ph
