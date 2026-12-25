// How a player looks to everyone: which Hunter they are, their gloves, and what is on their weapons.
// It changes nothing about how they play, so the rules never see it.
#pragma once
#include <array>
#include <string>

namespace ph {

constexpr int kMostWeapons = 16;

struct SkinChoice {
    std::string id;                     // Empty for none: bare metal, or the Hunter's own gloves.
    float wear = 0;                     // 0 factory new to 1 battle-scarred.
    int pattern = 0;                    // Which part of the design landed on it, 0 to 999.
    bool operator==(const SkinChoice&) const = default;
};

// Everything goes by its id, so a new Hunter or finish never changes what an old one means. An id may have come from
// someone else's machine: look it up in a list, and never make a file name of it.
struct Outfit {
    std::string hunter;
    SkinChoice gloves;
    std::array<SkinChoice, kMostWeapons> weapons;  // Like weapon_table(), so a weapon picked up later looks right too.
    bool operator==(const Outfit&) const = default;
};

}  // namespace ph
