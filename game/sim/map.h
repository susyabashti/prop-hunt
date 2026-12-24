// What the rules need to know about a map. Nothing here is about looks.
#pragma once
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
    std::vector<int> blinds;   // Boxes nobody can see through, by index. What is behind one is not sent to Hunters.
    std::vector<int> undrawn;  // Solids the greybox scene does not already show, by index.
    std::vector<LooseSpot> spots;
    std::vector<Spawn> hunter_spawns, prop_spawns;
    float3 lo, hi;             // Everything happens inside this box.
};

Map make_plaza();
Map make_map(MapId id);

}  // namespace ph
