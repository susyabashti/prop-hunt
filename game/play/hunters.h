// The Hunters a player can be. They all play the same. A new one needs its model in content/characters and an entry in
// hunters.json there, and no change to the code: the screen for choosing one takes everything from here.
#pragma once
#include <string>
#include <vector>

#include "progress/progress.h"

namespace ph {

struct HunterKind {
    std::string id, name;
    std::string model;                  // A file.
    std::string moves{};                // A file with how they move in a match. It may not be there yet.
    std::string show{};                 // A file with how they stand and greet when they are chosen. It may not be there.
    Rarity rarity = Rarity::kCount;     // How seldom a player meets them. kCount for those that everybody has from the start.
    std::string barrel{};               // The one they can turn up in, by id. Empty for those that everybody has.
    bool for_all() const { return rarity == Rarity::kCount; }
    // What the menus say about them. Any of these may be empty.
    std::string line{}, about{}, says{}, gloves{};  // "Weathered lawman", a sentence, something they say, and the name of their gloves.
};

// In the order to show them. Empty on failure, and `error` says why.
std::vector<HunterKind> load_hunter_kinds(const std::string& content, std::string& error);

// Those that are not there from the start. Progress decides who of them a player meets, and when.
std::vector<Stranger> strangers_of(const std::vector<HunterKind>& kinds);

// The place in `kinds` of the Hunter that `player` is. A bot, or someone with a Hunter that is not on this machine, is
// given one by their number, so that everyone sees the same and a team has some of each. `kinds` may not be empty.
size_t hunter_of(const std::vector<HunterKind>& kinds, const std::string& id, int player);

}  // namespace ph
