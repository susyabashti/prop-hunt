// What a player may put on: the skins that they earned, the first Hunters, and those that they met.
#pragma once
#include <array>
#include <string>
#include <string_view>
#include <vector>

#include "net/outfit.h"
#include "play/hunters.h"
#include "progress/progress.h"
#include "ui/settings.h"

namespace ph {

struct OwnedSkin {
    int look = -1;                    // Into finish_table() or glove_table(). -1 is the plain weapon, or the Hunter's own pair.
    float wear = 0;
    bool operator==(const OwnedSkin&) const = default;
};
// Everything the player can put on this weapon, or on their hands: the plain one first, then the rarest.
std::vector<OwnedSkin> skins_for(const Progress& progress, int weapon);
std::vector<OwnedSkin> gloves_for(const Progress& progress);

// What the counter on each weapon shows, or -1.
std::array<int, kMostWeapons> counters(const Progress& progress);

bool can_be(const Progress& progress, const HunterKind& hunter);

// Takes off whatever the player does not have. True if there was something.
bool take_off_unowned(Profile& profile, const Progress& progress, const std::vector<HunterKind>& hunters);

// "AK-47" or "Gloves", and "Plaza Tile".
std::string item_name(const Item& item);
std::string look_name(const Item& item);
std::string gift_words(const PropGift& gift);  // "out of your decoys"
std::string wear_text(float wear);        // "Field-Tested, wear 0.213"

}  // namespace ph
