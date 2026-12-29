// What the rules need to know about a map. Nothing here is about looks.
#pragma once
#include <memory>
#include <string>
#include <vector>

#include "sim/forms.h"

namespace ph {

struct Spawn {
    float3 at;
    float yaw = 0;
};

// Somewhere a loose object may stand. Each round fills most of them, chosen at random, so nobody can
// learn by heart which barrel belongs there. That includes a cheat that compares the world with the map.
struct LooseSpot {
    float3 at;             // Objects are let down from here onto whatever is below.
    uint8_t tiers = 0b111; // Bit 0 allows large, bit 1 medium, bit 2 tiny.
    float yaw = 0;         // Degrees. Objects vary around it.
};

struct Map {
    MapId id = MapId::kVillage;
    std::string name;
    std::vector<StaticSolid> solids;
    std::vector<int> undrawn;  // Solids the greybox scene does not already show, by index.
    std::vector<Water> waters;
    std::vector<LooseSpot> spots;
    std::vector<Spawn> hunter_spawns, prop_spawns;
    float3 lo, hi;             // Everything happens inside this box.
    float hunt_seconds = 0;    // For a map that needs more time than others. 0 leaves it to the rules.
    std::shared_ptr<const void> original;  // What load_map() read. While somebody has it, all who load this map share its hulls.
};

// Solids that hide whatever is behind them, by index: big boxes that cannot be seen through.
std::vector<int> find_blinds(const Map& map);

Map make_plaza();  // A stand-in.

}  // namespace ph
