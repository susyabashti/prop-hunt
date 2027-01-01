#include "progress/skins.h"

#include <algorithm>
#include <iterator>

namespace ph {
namespace {

using enum Rarity;
// Every weapon needs at least three from barrels, because its level 10 brings three to choose from.
constexpr SkinKind kSkins[] = {
    {"plaza-tile", "mp5", kCommon},
    {"halftone-dusk", "mp5", kCommon},
    {"ruby", "mp5", kRare},
    {"nautilus", "mp5", kEpic},
    {"shard", "m4a1-s", kCommon},
    {"clockmaker", "m4a1-s", kUncommon},
    {"sundown-fade", "m4a1-s", kUncommon},
    {"sea-opal", "m4a1-s", kEpic},
    {"amethyst", "m4a1-s", kLegendary},
    {"emerald", "ak-47", kUncommon},
    {"scarab", "ak-47", kEpic},
    {"krakens-toll", "ak-47", kLegendary},
    {"high-country", "radian-model-1", kCommon},
    {"thunderhead", "radian-model-1", kUncommon},
    {"glacier", "radian-model-1", kRare},
    {"lumberjack", "remington-870", kCommon},
    {"forager", "remington-870", kUncommon},
    {"lantern-dragon", "remington-870", kLegendary},
    {"harbor-copper", "desert-eagle", kCommon},
    {"sapphire", "desert-eagle", kUncommon},
    {"bonehead", "desert-eagle", kRare},
    {"lemon-grove", "glock-18", kCommon},
    {"gelato", "glock-18", kUncommon},
    {"pomegranate", "glock-18", kEpic},
    {"quench-blue", "karambit", kCommon},
    {"ripple-steel", "karambit", kUncommon},
    {"forge-glow", "karambit", kRare},
    {"high-striker", "mallet", kCommon},
    {"marquetry", "mallet", kCommon},
    {"abalone", "mallet", kRare},
    // These come with weapon levels and show what somebody has done.
    {"maestro", "", kEpic},
    {"night-watch", "", kRare},
    {"alley-tag", "", kUncommon},
};
constexpr std::string_view kPairs[] = {"kraken-gloves", "sapphire-gloves", "scarab-gloves", "quench-gloves", "maestro-gloves", "shard-gloves"};

const SkinKind* find(std::string_view look) {
    const auto at = std::find_if(std::begin(kSkins), std::end(kSkins), [&](const SkinKind& s) { return s.look == look; });
    return at == std::end(kSkins) ? nullptr : at;
}
constexpr Rarity kPairRarity[] = {kLegendary, kLegendary, kLegendary, kEpic, kLegendary, kEpic};
bool is_pair(std::string_view look) { return std::find(std::begin(kPairs), std::end(kPairs), look) != std::end(kPairs); }

}  // namespace

std::span<const SkinKind> skin_kinds() { return kSkins; }
std::span<const std::string_view> glove_kinds() { return kPairs; }

const char* rarity_name(Rarity r) {
    static constexpr const char* kNames[] = {"Common", "Uncommon", "Rare", "Epic", "Legendary"};
    return r < kCount ? kNames[size_t(r)] : "";
}
Rarity rarity_of(std::string_view look) {
    for (size_t i = 0; i < std::size(kPairs); ++i)
        if (kPairs[i] == look) return kPairRarity[i];
    const SkinKind* s = find(look);
    return s ? s->rarity : kCount;
}
bool fits(std::string_view weapon, std::string_view look) {
    if (weapon.empty()) return is_pair(look);
    const SkinKind* s = find(look);
    return s && (s->weapon.empty() || s->weapon == weapon);
}

}  // namespace ph
