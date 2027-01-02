// Every skin there is: which weapon it is for, what it is called, how rare it is and which barrel it comes out of. They are
// listed in content/rewards/skins.json, and only there. How each is painted is in content/weapons/looks.json.
//
// A skin is a weapon AND a look. The same look can be on two weapons: those are two skins, each with its own rarity and barrel.
// Both ids are saved with the players, so they never change. See docs/architecture/levels-and-barrels.md.
#pragma once
#include <cstdint>
#include <span>
#include <string>
#include <string_view>
#include <vector>

#include "core/json.h"

namespace ph {

enum class Rarity : uint8_t { kCommon, kUncommon, kRare, kEpic, kLegendary, kCount };
const char* rarity_name(Rarity r);       // "" for kCount.

bool good_id(std::string_view id);       // Small letters, digits and dashes, 32 at most.

// A weapon in one look.
struct Finish {
    const char* id;                      // Of the look.
    const char* weapon;                  // The one it is for, by id.
    const char* name;
    const char* sort;                    // "hand-painted mural"
    const char* about;
    const char* barrel;                  // By id. Empty for one that can no longer be won: whoever has it keeps it.
    Rarity rarity;
};
std::span<const Finish> finish_table();  // Places in it are never saved or sent, only ids are.
int find_finish(std::string_view weapon, std::string_view id);  // -1 when there is none.

// Painted and treated gloves. They go with every weapon and every Hunter.
struct Glove {
    const char* id;
    const char* name;
    const char* cut;                     // "Field glove"
    const char* sort;                    // "custom paint job"
    const char* about;
    const char* barrel;
    Rarity rarity;
};
std::span<const Glove> glove_table();
int find_glove(std::string_view id);     // -1 when there is none. Also what Profile calls the Hunter's own pair.

// The Hunters who are not there from the start. All else about them is in content/characters/hunters.json, under the same id.
struct HunterFind {
    const char* id;
    const char* barrel;
    Rarity rarity;
};
std::span<const HunterFind> hunter_finds();
const HunterFind* find_hunter(std::string_view id);  // Nothing for one that everybody has, or that we do not know.

// All of these together, as what a barrel may hold.
constexpr std::string_view kHunterFound = "hunter";  // Stands in the place of a weapon's id for a Hunter.
struct Prize {
    std::string_view weapon, look;       // Empty and the id of a pair for gloves.
    std::string_view barrel;
    Rarity rarity;
};
std::span<const Prize> prizes();
std::vector<Prize> skins_in(std::string_view barrel);

// An empty weapon stands for gloves, and `kHunterFound` for a Hunter. kCount for what this version of the game does not know.
Rarity rarity_of(std::string_view weapon, std::string_view look);
inline bool fits(std::string_view weapon, std::string_view look) { return rarity_of(weapon, look) != Rarity::kCount; }

// What the tables are made of. False, with what is wrong in `error`, if the list has a mistake.
struct SkinList {
    Json text;                           // Holds all the words.
    std::vector<Finish> finishes;
    std::vector<Glove> gloves;
    std::vector<HunterFind> hunters;
    std::vector<Prize> prizes;
    SkinList() = default;
    SkinList(SkinList&&) = default;      // The words stay where they are. In a copy they would not.
};
bool read_skins(std::string_view json, SkinList& out, std::string& error);

}  // namespace ph
