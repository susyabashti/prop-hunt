// The player's things as the inventory lists them: skins, gloves, Hunters they met, and what they got for their Prop.
// What everybody has from the start is not in it.
#pragma once
#include <string>
#include <string_view>
#include <vector>

#include "play/hunters.h"
#include "progress/progress.h"
#include "sim/weapons.h"
#include "ui/rarity.h"

namespace ph {

enum class Sort : uint8_t { kNewest, kRarity, kType, kName, kCount };
// What the tabs are for. The first are the categories of the weapons, in the same order.
constexpr int kGloveType = int(WeaponCategory::kCount), kHunterType = kGloveType + 1, kPropType = kGloveType + 2, kAllTypes = 0;

struct Belonging {
    int type = kAllTypes;
    NameColour paint = NameColour::kPlain;
    std::string name, of;            // "Kraken’s Toll" and "AK-47", or what sort of thing it is.
    int day = 0;                     // When it was earned, in days since 1970. 0 if nobody wrote it down.
    int order = 0;                   // The later it came, the higher.
    // What it is: a skin for `weapon`, a pair of gloves, a Hunter or something for the Prop.
    int weapon = -1, look = -1;      // Into weapon_table(), and finish_table() or glove_table().
    float wear = 0;                  // Of the least worn one. Never shown: the owner does not want it on a screen for now.
    int count = 1;                   // How many of them there are.
    int hunter = -1;                 // Into the Hunters it was made from.
    PropGift gift;
    std::string search;              // All that it can be found by, in small letters.
    std::string whole() const { return look >= 0 || hunter >= 0 ? of + " | " + name : name; }  // "AK-47 | Kraken’s Toll", "Hunter | The Lookout".
};
// With `progress.everything` that is every skin there is, on the weapon that it was made for.
std::vector<Belonging> belongings_of(const Progress& progress, const std::vector<HunterKind>& hunters);

struct Wanted {
    int type = kAllTypes;
    uint8_t paints = 0;              // One bit for each NameColour. None at all means any.
    Sort sort = Sort::kNewest;
    std::string words;               // A word of it has to begin with each of these.
    bool operator==(const Wanted&) const = default;
    bool has(NameColour p) const { return paints >> int(p) & 1; }
    bool narrowed() const { return paints || !words.empty(); }
};
// Places in `all`, in the order to show them.
std::vector<int> pick_out(const std::vector<Belonging>& all, const Wanted& wanted);

// In small letters and without - and ’, so that ak47 finds the AK-47 and krakens the Kraken’s Toll.
std::string for_search(std::string_view text);

}  // namespace ph
