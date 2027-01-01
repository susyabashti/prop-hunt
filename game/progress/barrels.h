// The barrels there are, and how likely each rarity is. All of it comes from content/rewards/barrels.json, which is built into
// the program, so a new barrel needs an entry there, things that are in it in skins.json, and its picture from art/barrels.
// How one is opened is in progress/opening.cpp.
//
// The `id` of a barrel is what save files and servers know it by. It never changes, never goes away and never comes back for
// another one. The name may change. A barrel that is not to be won any more stays in the list, with "open": false.
#pragma once
#include <cstdint>
#include <span>
#include <string>
#include <string_view>

#include "progress/skins.h"

namespace ph {

struct BarrelKind {
    std::string id, name;
    std::string line, about;         // What is in it in a few words, and a sentence about its name.
    uint32_t colour = 0;             // 0xrrggbb, behind it.
    bool mixed = false;              // It holds one skin for each weapon that the player carries, out of all the others.
    bool open = true;                // It can be chosen. Otherwise it is only there for those who have something out of it.
};
std::span<const BarrelKind> barrel_kinds();            // In the order to show them. New ones go at the end.
int find_barrel(std::string_view id);                  // -1 when there is none.

float chance_of(Rarity r);                             // For each thing on offer, 0 to 1. Together they are 1.
int legendary_by();                                    // So many barrels without a Legendary skin, and the last of them has one.

}  // namespace ph
