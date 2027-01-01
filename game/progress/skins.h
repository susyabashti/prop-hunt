// Which skins there are, which weapon each is for, and how rare it is. Their names and words are in ui/catalogue.cpp, and how
// they look is in content/weapons/looks.json.
#pragma once
#include <cstdint>
#include <span>
#include <string_view>

namespace ph {

enum class Rarity : uint8_t { kCommon, kUncommon, kRare, kEpic, kLegendary, kCount };
const char* rarity_name(Rarity r);

struct SkinKind {
    std::string_view look;           // The id of the finish.
    std::string_view weapon;         // The only weapon it is for. Empty for those that weapon levels bring: every weapon has them.
    Rarity rarity = Rarity::kCount;  // kCount for one that never comes out of a barrel.
    std::string_view barrel;
};
std::span<const SkinKind> skin_kinds();
std::span<const std::string_view> glove_kinds();      // The ids of the pairs. All of them are Legendary.

// Of a finish or a pair of gloves, by its id. kCount for one that never comes out of a barrel, or that nobody knows.
Rarity rarity_of(std::string_view look);
Rarity rarity_of(std::string_view weapon, std::string_view look);
bool fits(std::string_view weapon, std::string_view look);  // An empty weapon is for gloves.

}  // namespace ph
