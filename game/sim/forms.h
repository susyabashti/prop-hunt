// Every shape a Prop can take. The numbers come from the models, through tools/make_prop_table.py.
#pragma once
#include <span>
#include <vector>

#include "sim/solids.h"

namespace ph {

enum class MapId : uint8_t { kVillage, kWorkshop, kHarbor, kKitchen, kGulch, kBaths, kLayover, kLido };
constexpr int kMapCount = 8;

struct Form {
    const char* id;
    const char* name;
    MapId map;
    int tier;       // 1 large, 2 medium, 3 tiny.
    int health;
    SolidShape::Kind kind;
    float3 size;    // Width, height, depth in metres.
    Material sound;

    SolidShape shape() const { return {kind, size}; }
};

// A form is known everywhere by its index in this table.
std::span<const Form> form_table();
int find_form(const char* id);  // -1 if there is none.
std::vector<int> forms_of(MapId map);

const char* tier_name(int tier);        // Large, Medium, Tiny.
const char* tier_speed_name(int tier);  // Slow, Steady, Fast.
const char* map_name(MapId map);

}  // namespace ph
