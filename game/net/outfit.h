// How a player looks to everyone: which Hunter they are, their gloves, and what is on their weapons.
// It changes nothing about how they play, so the rules never see it.
#pragma once
#include <array>
#include <string>

#include "assets/skin.h"

namespace ph {

constexpr int kMostWeapons = 16;

// Everything goes by its id, so a new Hunter or finish never changes what an old one means.
struct Outfit {
    std::string hunter;                 // Only ever looked up, never made into a file name.
    SkinChoice gloves;
    std::array<SkinChoice, kMostWeapons> weapons;  // Like weapon_table(), so a weapon picked up later looks right too.
    bool operator==(const Outfit&) const = default;
};

}  // namespace ph
