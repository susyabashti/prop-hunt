// What we use that others made, and the licences that have to come with it.
#pragma once
#include <string>
#include <vector>

namespace ph {

struct Credit {
    std::string group;        // "Code", "Fonts", "Sounds" or "Hunters". The file keeps each together.
    std::string name, by;     // "Jolt Physics", "Jorrit Rouwe"
    std::string use;          // What the game does with it.
    std::string licence;      // Its short name.
    std::string url;
    std::string text;         // The whole licence. Empty for what is in the public domain.
};

// Reads content/licences/licences.json. Leaves `error` empty if everything was there.
std::vector<Credit> read_credits(const std::string& content, std::string& error);

}  // namespace ph
