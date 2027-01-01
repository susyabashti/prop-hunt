#include "progress/skins.h"

#include <algorithm>
#include <iterator>

namespace ph {
namespace {

using enum Rarity;
constexpr SkinKind kSkins[] = {
    {"harbor-copper", "desert-eagle", kCommon, "deep"},
    {"shard", "m4a1-s", kCommon, "deep"},
    {"ripple-steel", "karambit", kUncommon, "deep"},
    {"sapphire", "desert-eagle", kUncommon, "deep"},
    {"abalone", "mallet", kRare, "deep"},
    {"glacier", "radian-model-1", kRare, "deep"},
    {"lookout", "hunter", kRare, "deep"},
    {"nautilus", "mp5", kEpic, "deep"},
    {"sea-opal", "m4a1-s", kEpic, "deep"},
    {"shard-gloves", "", kEpic, "deep"},
    {"krakens-toll", "ak-47", kLegendary, "deep"},
    {"kraken-gloves", "", kLegendary, "deep"},
    {"sapphire-gloves", "", kLegendary, "deep"},
    {"plaza-tile", "mp5", kCommon, "market"},
    {"lemon-grove", "glock-18", kCommon, "market"},
    {"high-striker", "mallet", kCommon, "market"},
    {"gelato", "glock-18", kUncommon, "market"},
    {"alley-tag", "m4a1-s", kUncommon, "market"},
    {"emerald", "ak-47", kUncommon, "market"},
    {"strongman", "hunter", kUncommon, "market"},
    {"ruby", "mp5", kRare, "market"},
    {"pomegranate", "glock-18", kEpic, "market"},
    {"lantern-dragon", "remington-870", kLegendary, "market"},
    {"quench-blue", "karambit", kCommon, "night"},
    {"marquetry", "mallet", kCommon, "night"},
    {"halftone-dusk", "mp5", kCommon, "night"},
    {"clockmaker", "m4a1-s", kUncommon, "night"},
    {"night-watch", "ak-47", kRare, "night"},
    {"forge-glow", "karambit", kRare, "night"},
    {"maestro", "remington-870", kEpic, "night"},
    {"quench-gloves", "", kEpic, "night"},
    {"detective", "hunter", kEpic, "night"},
    {"maestro-gloves", "", kLegendary, "night"},
    {"high-country", "radian-model-1", kCommon, "gold"},
    {"lumberjack", "remington-870", kCommon, "gold"},
    {"forager", "remington-870", kUncommon, "gold"},
    {"sundown-fade", "m4a1-s", kUncommon, "gold"},
    {"thunderhead", "radian-model-1", kUncommon, "gold"},
    {"bonehead", "desert-eagle", kRare, "gold"},
    {"scarab", "ak-47", kEpic, "gold"},
    {"amethyst", "m4a1-s", kLegendary, "gold"},
    {"scarab-gloves", "", kLegendary, "gold"},
    {"gatecrasher", "hunter", kLegendary, "gold"},
};
constexpr std::string_view kPairs[] = {"kraken-gloves", "sapphire-gloves", "scarab-gloves", "quench-gloves", "maestro-gloves", "shard-gloves"};
const SkinKind* find(std::string_view weapon, std::string_view look) {
    const auto at = std::find_if(std::begin(kSkins), std::end(kSkins), [&](const SkinKind& s) { return s.look == look && s.weapon == weapon; });
    return at == std::end(kSkins) ? nullptr : at;
}

}  // namespace

std::span<const SkinKind> skin_kinds() { return kSkins; }
std::span<const std::string_view> glove_kinds() { return kPairs; }

const char* rarity_name(Rarity r) {
    static constexpr const char* kNames[] = {"Common", "Uncommon", "Rare", "Epic", "Legendary"};
    return r < kCount ? kNames[size_t(r)] : "";
}
Rarity rarity_of(std::string_view weapon, std::string_view look) {
    const SkinKind* s = find(weapon, look);
    return s ? s->rarity : kCount;
}
Rarity rarity_of(std::string_view look) {
    for (const SkinKind& s : kSkins)
        if (s.look == look) return s.rarity;
    return kCount;
}
bool fits(std::string_view weapon, std::string_view look) { return find(weapon, look); }

}  // namespace ph
