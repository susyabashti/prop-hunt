// How a player looks to everyone: which Hunter they are, their gloves, what is on their weapons, and what their Prop does.
// It changes nothing about how they play, so the rules never see it.
#pragma once
#include <array>
#include <string>

#include "assets/skin.h"
#include "sim/prop_looks.h"
#include "sim/weapons.h"

namespace ph {

constexpr int kMostWeapons = 16;

// Everything goes by its id, so a new Hunter or finish never changes what an old one means.
struct Outfit {
    std::string hunter;                 // Only ever looked up, never made into a file name.
    SkinChoice gloves;
    std::array<SkinChoice, kMostWeapons> weapons;  // Like weapon_table(), so a weapon picked up later looks right too.
    PropLook prop;
    bool operator==(const Outfit&) const = default;
};

// Everything a player brings to a match. The others are told about the weapons too, so that their finishes are painted
// before anyone sees them. That says nothing about where a Hunter is.
struct Kit {
    Outfit outfit;
    Loadout loadout;
    bool operator==(const Kit&) const = default;
};

}  // namespace ph
