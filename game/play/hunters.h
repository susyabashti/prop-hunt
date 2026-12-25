// The Hunters a player can be. They all play the same. A new one needs its model in content/characters and an entry in
// hunters.json there, and no change to the code.
#pragma once
#include <string>
#include <vector>

namespace ph {

struct HunterKind {
    std::string id, name;
    std::string model, moves;           // Files. The one with the movements may not be there yet.
};

// In the order to show them. Empty on failure, and `error` says why.
std::vector<HunterKind> load_hunter_kinds(const std::string& content, std::string& error);

// The place in `kinds` of the Hunter that `player` is. A bot, or someone with a Hunter that is not on this machine, is
// given one by their number, so that everyone sees the same and a team has some of each. `kinds` may not be empty.
size_t hunter_of(const std::vector<HunterKind>& kinds, const std::string& id, int player);

}  // namespace ph
