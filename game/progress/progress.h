// What a player has earned: XP, levels, barrels, and the skins that came out of them. Everything in here is for looks.
// The numbers are explained in docs/architecture/levels-and-barrels.md.
//
//   progress.add(deeds, today);                       // After every round, see sim/deeds.h.
//   if (progress.can_open("deep")) progress.open_barrel("deep", carried, chance);  // Three things to choose from.
//   progress.keep(1, today);                          // The rest are gone.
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
#include "progress/skins.h"
#include "sim/deeds.h"
#include "sim/prop_looks.h"

namespace ph {

constexpr int kTopLevel = 40;
int xp_to_next(int level);           // From this level to the one after it. Each takes more than the one before.
bool barrel_at(int level);           // Whether reaching this level pays a barrel.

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

// What a barrel that waits may be opened as. Only how many wait of each is saved, and the player chooses when they open one.
constexpr std::string_view kFromLevel = "level";       // Any barrel.
constexpr std::string_view kFromPosters = "series";    // Any but the mixed ones.
constexpr std::string_view kFromHiding = "mixed";      // Only those.

// One skin, of which no other is quite the same.
struct Item {
    std::string weapon;              // Its id. Empty for gloves. Never `kHunterFound` once it is kept: see Progress::hunters.
    std::string look;                // The id of the finish or of the pair.
    float wear = 0;                  // Four digits after the point.
    int pattern = 0;                 // 0 to 999. Kept for later: today every skin is painted with the same one.
    int day = 0;                     // When it was earned, in days since 1970.
    std::string from{};              // The id of the barrel it came out of. Empty for a weapon level, and from before there were different ones.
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
    std::map<std::string, int, std::less<>> barrels;   // Waiting to be opened, by what they may be opened as.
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
    std::vector<std::string> surprises;                // Ids of weapons that reached a level with a skin for them. It waits as well.
    std::vector<Item> offer;                           // The three of an opened barrel, or the one surprise, until one is kept. They survive leaving the game.
    std::map<std::string, int, std::less<>> finished;  // Barrels of which the player has had everything, and since which day. More may have come into them since.
    std::vector<std::string> hunters;                  // The ones that the player met, in that order. A few more are there for everybody, see play/hunters.h.
    std::map<std::string, int, std::less<>> hunter_days;  // When, in days since 1970. Not known for those from before this was kept.
    MatchPay match;                                    // Not saved.
    bool everything = false;                           // Every skin and Hunter can be used. For trying them out, and never saved.

    // The next round belongs to another match.
    void begin_match();
    // What a round has paid. `today` is in days since 1970, by the player's own calendar.
    void add(const RoundDeeds& deeds, int today);
    int doubled_left(int today) const;                 // XP that will still count double this week.
    float part() const { return level >= kTopLevel ? 1 : float(xp) / float(xp_to_next(level)); }  // Of the way to the next level.

    // --- opening.cpp ---
    bool can_open(std::string_view barrel) const;      // One waits that may be opened as this.
    // How likely each rarity is for each thing on offer in there, for these three weapons. That is chance_of(), changed by how
    // many of each rarity are in there: nothing is on offer twice, and what runs out makes room for what is next to it.
    std::array<float, size_t(Rarity::kCount)> chances(std::string_view barrel, const std::vector<std::string>& carried) const;
    // Takes a barrel and fills `offer`. A mixed one has a skin for each weapon in `carried`, and any other three things that are
    // in it. What the player lacks comes before what they have. `chance` has to be hard to guess. False if none waits.
    bool open_barrel(std::string_view barrel, const std::vector<std::string>& carried, uint64_t chance);
    bool open_surprise(uint64_t chance);               // The first of `surprises`. There is only one skin in it.
    // Keeps one of those on offer, and returns it. Nothing if there is no such one.
    std::optional<Item> keep(int which, int today);
    int barrels_waiting() const;
    int waiting() const { return barrels_waiting() + int(surprises.size()) + !offer.empty(); }
    struct Collected {
        int has = 0, of = 0;
        bool all() const { return of > 0 && has == of; }
    };
    Collected collected(std::string_view barrel) const;  // How much of what is in it the player has, in any condition.
    bool has(std::string_view weapon, std::string_view look) const;  // In any condition. A Hunter too.
    bool met(std::string_view id) const;

    MasteryLevel mastery_of(std::string_view weapon) const;
    int mastery_xp(std::string_view weapon) const;     // All of them, with every level.
    static int mastery_for_catches(int weapon, int catches, bool alone);  // What a weapon gets for so many. Less is counted for a match `alone` with computer players.
    bool has(Badge b) const { return day_of(b) > 0; }
    int day_of(Badge b) const;                         // When it was earned. 0 for one that is still to come.
    int count_for(Badge b) const { return b == Badge::kBounty ? catches : b == Badge::kFox ? decoys : has(b); }
    // Puts it beside the player's name, or takes it away. With three there already, the oldest of them goes.
    void wear(Badge b);
    Honours honours() const;                           // For the others to see.

    // At the top the player takes the badge of the year and begins again at level 1. All else stays, and XP that were earned
    // at the top count for the next climb. Returns how many times it is in that year, or 0 when they are not at the top.
    int start_again(int today);
    int climbs() const;                                // How often they have done that.
    // What reaching a level brings to this player: the barrel of level 2 comes only the first time.
    bool brings_barrel(int at) const { return barrel_at(at) && (at != 2 || !climbs()); }
    std::optional<PropGift> brings_gift(int at) const { return prop_gift(at, climbs()); }
    // Everybody has the first of each part. The rest follows from the levels that were reached, so it is not saved.
    bool owns(PropPart part, int which) const;

    bool owns(std::string_view weapon, std::string_view look, float wear) const;  // This very one. An empty weapon is for gloves.

private:
    void gain(int more);
    void earn(Badge b, int today);
    void put_on(Badge b);                              // Beside the name, while there is room.
    void pay_mastery(const std::string& what);
};

std::string to_text(const Progress& p);
// Reads what to_text wrote, now or years ago. Lines it does not know are skipped, and numbers are kept within limits. A skin that this version does
// not know stays, because a newer one may. Until format 2 any skin could be on any weapon: one on the wrong weapon moves to its
// own, or turns into a barrel if the player has as good a one there.
void read_text(std::string_view text, Progress& p);

}  // namespace ph
